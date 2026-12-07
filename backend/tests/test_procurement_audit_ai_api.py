"""Phase 3 integration tests: procurement workflow, audit/exports, and Gemini fallback."""

import csv
import io

from fastapi.testclient import TestClient

from app.ai.gemini_service import GroundedGeminiService, clear_ai_cache
from app.core.config import get_settings


def test_procurement_order_creation_and_inbound_effect(api_client: TestClient) -> None:
    plan_before = api_client.get(
        "/api/v1/analytics/procurement?urgency=URGENT&only_actionable=true"
    ).json()
    assert len(plan_before) >= 1
    target = plan_before[0]

    # Recommended order does not exist as a purchase yet
    assert api_client.get("/api/v1/procurement/orders").json() == []

    inv_before = sum(
        b["quantity_on_hand"]
        for b in api_client.get(
            f"/api/v1/inventory?facility_id={target['facility_id']}&medicine_id={target['medicine_id']}"
        ).json()
    )

    create_res = api_client.post(
        "/api/v1/procurement/orders",
        json={
            "facility_id": target["facility_id"],
            "medicine_id": target["medicine_id"],
            "ordered_qty": target["recommended_order_qty"],
            "status": "SUBMITTED",
            "created_by": "Procurement Officer Rao",
        },
    )
    assert create_res.status_code == 201
    order = create_res.json()
    assert order["order_code"].startswith("SIM-PO-")
    assert order["ordered_qty"] == target["recommended_order_qty"]
    assert order["currency"] == "INR"
    assert order["is_simulated"] is True

    # Creating a PO does NOT immediately increase physical on-hand inventory
    inv_after = sum(
        b["quantity_on_hand"]
        for b in api_client.get(
            f"/api/v1/inventory?facility_id={target['facility_id']}&medicine_id={target['medicine_id']}"
        ).json()
    )
    assert inv_after == inv_before

    # Inbound PO quantity is reflected in subsequent procurement calculations
    updated_item = api_client.get(
        f"/api/v1/analytics/procurement?facility_id={target['facility_id']}&medicine_id={target['medicine_id']}"
    ).json()[0]
    assert updated_item["inbound_po_qty"] == target["recommended_order_qty"]
    assert updated_item["needs_procurement"] is False

    # Audit log recorded the procurement order
    audit_res = api_client.get("/api/v1/audit?action_type=PROCUREMENT_CREATED")
    assert audit_res.status_code == 200
    assert any(a["entity_id"] == order["order_code"] for a in audit_res.json())


def test_audit_and_csv_json_report_exports(api_client: TestClient) -> None:
    for rtype in ["overview", "stockouts", "expiry", "redistribution", "procurement", "audit"]:
        json_res = api_client.get(f"/api/v1/reports/export?report_type={rtype}&format=json")
        assert json_res.status_code == 200
        payload = json_res.json()
        assert payload["is_simulated"] is True
        assert payload["currency"] == "INR"
        assert payload["record_count"] >= 1

        csv_res = api_client.get(f"/api/v1/reports/export?report_type={rtype}&format=csv")
        assert csv_res.status_code == 200
        assert "text/csv" in csv_res.headers["content-type"]
        rows = list(csv.reader(io.StringIO(csv_res.text)))
        assert len(rows) >= 2  # Header + at least 1 data row


def test_ai_explain_and_ask_fallback_when_unconfigured_or_503(
    api_client: TestClient, monkeypatch
) -> None:
    clear_ai_cache()

    # 1. GEMINI_API_KEY not configured -> clean deterministic fallback
    explain_res = api_client.post("/api/v1/ai/explain", json={"focus": "stockout"})
    assert explain_res.status_code == 200
    explain = explain_res.json()
    assert explain["provider"] == "deterministic_fallback"
    assert explain["fallback_used"] is True
    assert explain["gemini_status"] == "not_configured"
    assert explain["is_simulated"] is True
    assert "at_risk_stockouts" in explain["grounded_metrics"]
    assert len(explain["key_findings"]) >= 1
    assert len(explain["recommended_actions"]) >= 1

    # 2. Simulate Gemini configured, but Gemini API throws a 503 ServiceUnavailable error
    clear_ai_cache()
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-test-key-never-exposed")
    get_settings.cache_clear()

    def _raise_503(self, **_kwargs):
        raise RuntimeError("503 UNAVAILABLE: model overloaded")

    monkeypatch.setattr(GroundedGeminiService, "_call_gemini", _raise_503)

    ask_res = api_client.post(
        "/api/v1/ai/ask",
        json={"question": "Which facility needs Ceftriaxone most urgently?"},
    )
    assert ask_res.status_code == 200
    ask_payload = ask_res.json()
    assert ask_payload["provider"] == "deterministic_fallback"
    assert ask_payload["fallback_used"] is True
    assert ask_payload["gemini_status"] == "unavailable_fallback_used"
    assert "dummy-test-key-never-exposed" not in str(ask_payload)

    # 3. Simulate healthy Gemini response returning grounded JSON
    clear_ai_cache()

    def _mock_gemini(self, **_kwargs):
        return {
            "summary": "Simulated network analysis grounded in deterministic metrics.",
            "key_findings": ["Palghar Rural PHC is at CRITICAL risk for Ceftriaxone."],
            "recommended_actions": ["Approve simulated transfer SIM-TRF-0001."],
        }

    monkeypatch.setattr(GroundedGeminiService, "_call_gemini", _mock_gemini)
    live_res = api_client.post("/api/v1/ai/explain", json={"focus": "network"})
    assert live_res.status_code == 200
    live = live_res.json()
    assert live["provider"] == "gemini"
    assert live["fallback_used"] is False
    assert live["gemini_status"] == "available"
    assert live["is_simulated"] is True

    get_settings.cache_clear()
    clear_ai_cache()
