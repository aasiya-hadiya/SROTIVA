"""Grounded Gemini AI service with deterministic fallback and response caching."""

from collections import OrderedDict
import json
import logging
from typing import Any

from google import genai
from google.genai import types
from sqlalchemy.orm import Session

from app.ai.context_builder import build_grounded_context
from app.ai.prompts import GROUNDED_SYSTEM_PROMPT
from app.core.config import Settings, get_settings
from app.models.schemas import AiInsightResponse
from app.services.analytics_service import SIMULATION_NOTICE

logger = logging.getLogger(__name__)

_MAX_CACHE_ENTRIES = 64
_INSIGHT_CACHE: OrderedDict[str, AiInsightResponse] = OrderedDict()


def clear_ai_cache() -> None:
    """Reset in-memory AI insight cache (useful for tests)."""
    _INSIGHT_CACHE.clear()


def _build_deterministic_fallback(
    *,
    focus: str,
    context: dict[str, Any],
    question: str | None,
    model_name: str,
    gemini_status: str,
) -> AiInsightResponse:
    """Produce a structured, strictly grounded explanation without LLM availability."""
    summary_data = context["network_summary"]
    stockouts = context["at_risk_stockouts"]
    expiries = context["at_risk_expiry_batches"]
    transfers = context["recommended_redistributions"]
    procurements = context["recommended_procurements"]

    findings: list[str] = []
    actions: list[str] = []

    if stockouts:
        top = stockouts[0]
        days_str = (
            f"{top['days_remaining']} days remaining"
            if top["days_remaining"] is not None
            else "no active depletion"
        )
        findings.append(
            f"Highest stockout risk: {top['facility_name']} ({top['facility_code']}) for "
            f"{top['medicine_name']} ({top['medicine_sku']}) at {top['risk_level']} risk with "
            f"{top['usable_stock']} usable {top['unit']} ({days_str}, ADC {top['avg_daily_consumption']}/day, "
            f"lead time {top['lead_time_days']}d)."
        )
        if len(stockouts) > 1:
            second = stockouts[1]
            findings.append(
                f"Additional stockout alert: {second['facility_name']} holds {second['usable_stock']} "
                f"usable {second['unit']} of {second['medicine_name']} ({second['risk_level']} risk, "
                f"estimated stockout {second['estimated_stockout_date']})."
            )
    else:
        findings.append("No facilities in the current scope are at CRITICAL, HIGH, or MODERATE stockout risk.")

    if expiries:
        exp = expiries[0]
        findings.append(
            f"Primary expiry exposure: batch {exp['batch_number']} of {exp['medicine_name']} at "
            f"{exp['facility_name']} expires in {exp['days_to_expiry']} day(s) with "
            f"{exp['projected_wastage_units']} units at wastage risk (INR {exp['projected_wastage_value_inr']})."
        )
    else:
        findings.append("No batches in the current scope show immediate FEFO wastage risk.")

    if transfers:
        tr = transfers[0]
        findings.append(
            f"Top feasible redistribution (score {tr['priority_score']}): move {tr['feasible_qty']} {tr['unit']} "
            f"of {tr['medicine_name']} from {tr['source_facility_name']} (keeps safety stock "
            f"{tr['donor_safety_stock']}; {tr['donor_remaining_after']} left) to {tr['destination_facility_name']} "
            f"({tr['estimated_transit_hours']}h simulated transit)."
        )
        actions.append(
            f"Review and approve a simulated transfer proposal for {tr['feasible_qty']} {tr['unit']} of "
            f"{tr['medicine_name']} from {tr['source_facility_code']} to {tr['destination_facility_code']}."
        )

    if procurements:
        po = procurements[0]
        findings.append(
            f"Top procurement requirement ({po['urgency']}): {po['facility_name']} needs "
            f"{po['recommended_order_qty']} {po['unit']} of {po['medicine_name']} (effective stock "
            f"{po['effective_stock']} <= ROP {po['reorder_point']}; est. INR {po['estimated_total_cost_inr']}, "
            f"ETA {po['estimated_delivery_date']})."
        )
        actions.append(
            f"Initiate a {po['urgency']} simulated procurement order of {po['recommended_order_qty']} "
            f"{po['unit']} of {po['medicine_name']} for {po['facility_code']}."
        )

    if any(e["expiry_status"] == "EXPIRED" for e in expiries):
        expired_batch = next(e for e in expiries if e["expiry_status"] == "EXPIRED")
        actions.append(
            f"Quarantine and dispose of expired batch {expired_batch['batch_number']} "
            f"at {expired_batch['facility_code']}."
        )

    if not actions:
        actions.append("Continue monitoring daily consumption rates and upcoming batch expiry windows.")

    risk_counts = summary_data["stockout_risk_counts"]
    q_prefix = f"Regarding your question ('{question.strip()}'): " if question else ""
    summary_text = (
        f"{q_prefix}[Simulated Data — Deterministic Summary] Across {summary_data['total_facilities']} "
        f"facilities and {summary_data['total_medicines']} essential medicines, SROTIVA detects "
        f"{risk_counts['CRITICAL']} CRITICAL and {risk_counts['HIGH']} HIGH stockout risks, "
        f"{summary_data['projected_wastage_units']} units at expiry wastage risk "
        f"(INR {summary_data['projected_wastage_value_inr']}), {summary_data['feasible_redistribution_count']} "
        f"feasible redistribution matches, and {summary_data['urgent_procurement_count']} urgent "
        f"procurement items (baseline {summary_data['forecast_model_name']})."
    )

    return AiInsightResponse(
        focus=focus,
        provider="deterministic_fallback",
        model_name=model_name,
        fallback_used=True,
        gemini_status=gemini_status,
        summary=summary_text,
        key_findings=findings,
        recommended_actions=actions,
        grounded_metrics=context,
        is_simulated=True,
        simulation_notice=SIMULATION_NOTICE,
    )


class GroundedGeminiService:
    """Backend-only Gemini client grounded strictly in deterministic calculations."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _call_gemini(
        self,
        *,
        focus: str,
        context: dict[str, Any],
        question: str | None,
    ) -> dict[str, Any]:
        """Invoke configured Gemini model via google-genai SDK."""
        client = genai.Client(api_key=self.settings.gemini_api_key)
        task_instruction = (
            f"Answer this user decision question concisely using ONLY GROUNDED_METRICS: {question}"
            if question
            else f"Provide a clear executive supply-chain decision explanation focused on '{focus}'."
        )
        user_prompt = (
            f"{task_instruction}\n\n"
            f"GROUNDED_METRICS:\n{json.dumps(context, indent=2)}"
        )
        response = client.models.generate_content(
            model=self.settings.gemini_model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=GROUNDED_SYSTEM_PROMPT,
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )
        text = (response.text or "").strip()
        if not text:
            raise ValueError("Empty response from Gemini API.")
        parsed = json.loads(text)
        if not isinstance(parsed, dict) or "summary" not in parsed:
            raise ValueError("Gemini response missing required JSON keys.")
        return parsed

    def generate_insight(
        self,
        db: Session,
        *,
        focus: str = "network",
        facility_id: int | None = None,
        medicine_id: int | None = None,
        question: str | None = None,
    ) -> AiInsightResponse:
        """Return grounded AI insight, falling back gracefully if Gemini is unavailable."""
        context, digest = build_grounded_context(
            db, focus=focus, facility_id=facility_id, medicine_id=medicine_id
        )
        cache_key = f"{digest}:{focus}:{question or ''}:{self.settings.gemini_model}:{self.settings.gemini_configured}"
        if cache_key in _INSIGHT_CACHE:
            _INSIGHT_CACHE.move_to_end(cache_key)
            return _INSIGHT_CACHE[cache_key]

        if not self.settings.gemini_configured:
            result = _build_deterministic_fallback(
                focus=focus,
                context=context,
                question=question,
                model_name=self.settings.gemini_model,
                gemini_status="not_configured",
            )
        else:
            try:
                parsed = self._call_gemini(focus=focus, context=context, question=question)
                findings = [str(item) for item in parsed.get("key_findings", [])][:8]
                actions = [str(item) for item in parsed.get("recommended_actions", [])][:8]
                result = AiInsightResponse(
                    focus=focus,
                    provider="gemini",
                    model_name=self.settings.gemini_model,
                    fallback_used=False,
                    gemini_status="available",
                    summary=str(parsed["summary"]),
                    key_findings=findings,
                    recommended_actions=actions,
                    grounded_metrics=context,
                    is_simulated=True,
                    simulation_notice=SIMULATION_NOTICE,
                )
            except Exception as exc:
                # Never expose API keys or crash with 503 when Gemini returns 503/unavailable.
                logger.warning(
                    "Gemini API unavailable (%s); serving deterministic fallback.",
                    type(exc).__name__,
                )
                result = _build_deterministic_fallback(
                    focus=focus,
                    context=context,
                    question=question,
                    model_name=self.settings.gemini_model,
                    gemini_status="unavailable_fallback_used",
                )

        _INSIGHT_CACHE[cache_key] = result
        if len(_INSIGHT_CACHE) > _MAX_CACHE_ENTRIES:
            _INSIGHT_CACHE.popitem(last=False)
        return result
