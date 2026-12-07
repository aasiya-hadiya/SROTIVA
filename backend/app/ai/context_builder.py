"""Builds compact, strictly verified supply-chain context from deterministic analytics."""

import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session

from app.services.analytics_service import AnalyticsService


def build_grounded_context(
    db: Session,
    *,
    focus: str = "network",
    facility_id: int | None = None,
    medicine_id: int | None = None,
) -> tuple[dict[str, Any], str]:
    """Assemble deterministic metrics payload and its SHA-256 cache fingerprint."""
    analytics = AnalyticsService(db)
    overview = analytics.get_dashboard_overview()

    stockouts = analytics.get_stockouts(facility_id=facility_id, medicine_id=medicine_id)
    expiry_items = analytics.get_expiry_assessments(facility_id=facility_id, medicine_id=medicine_id)
    redistributions = analytics.get_redistributions(medicine_id=medicine_id)
    if facility_id is not None:
        redistributions = [
            r
            for r in redistributions
            if r.source_facility_id == facility_id or r.destination_facility_id == facility_id
        ]
    procurement = analytics.get_procurement_plan(
        facility_id=facility_id, medicine_id=medicine_id, only_actionable=True
    )

    at_risk_stockouts = [
        {
            "facility_code": s.facility_code,
            "facility_name": s.facility_name,
            "medicine_sku": s.medicine_sku,
            "medicine_name": s.medicine_name,
            "unit": s.unit,
            "usable_stock": s.usable_stock,
            "reserved_stock": s.reserved_stock,
            "expired_stock": s.expired_stock,
            "avg_daily_consumption": s.avg_daily_consumption,
            "demand_trend_pct": s.demand_trend_pct,
            "lead_time_days": s.lead_time_days,
            "days_remaining": s.days_remaining,
            "estimated_stockout_date": (
                s.estimated_stockout_date.isoformat() if s.estimated_stockout_date else None
            ),
            "risk_level": s.risk_level,
            "risk_reason": s.risk_reason,
        }
        for s in stockouts
        if s.risk_level in {"CRITICAL", "HIGH", "MODERATE"}
    ][:8]

    at_risk_expiry = [
        {
            "batch_number": e.batch_number,
            "facility_code": e.facility_code,
            "facility_name": e.facility_name,
            "medicine_sku": e.medicine_sku,
            "medicine_name": e.medicine_name,
            "available_qty": e.available_qty,
            "days_to_expiry": e.days_to_expiry,
            "expiry_date": e.expiry_date.isoformat(),
            "expiry_status": e.expiry_status,
            "projected_wastage_units": e.projected_wastage_units,
            "projected_wastage_value_inr": str(e.projected_wastage_value),
            "recommended_action": e.recommended_action,
        }
        for e in expiry_items
        if e.projected_wastage_units > 0 or e.expiry_status in {"EXPIRED", "CRITICAL"}
    ][:8]

    top_transfers = [
        {
            "source_facility_code": r.source_facility_code,
            "source_facility_name": r.source_facility_name,
            "destination_facility_code": r.destination_facility_code,
            "destination_facility_name": r.destination_facility_name,
            "medicine_sku": r.medicine_sku,
            "medicine_name": r.medicine_name,
            "unit": r.unit,
            "source_batch_number": r.source_batch_number,
            "source_batch_days_to_expiry": r.source_batch_days_to_expiry,
            "feasible_qty": r.feasible_qty,
            "donor_safety_stock": r.donor_safety_stock,
            "donor_remaining_after": r.donor_remaining_after,
            "recipient_days_remaining_before": r.recipient_days_remaining_before,
            "estimated_transit_hours": r.estimated_transit_hours,
            "priority_score": r.priority_score,
        }
        for r in redistributions[:6]
    ]

    top_procurement = [
        {
            "facility_code": p.facility_code,
            "facility_name": p.facility_name,
            "medicine_sku": p.medicine_sku,
            "medicine_name": p.medicine_name,
            "unit": p.unit,
            "usable_stock": p.usable_stock,
            "inbound_po_qty": p.inbound_po_qty,
            "approved_inbound_transfer_qty": p.approved_inbound_transfer_qty,
            "effective_stock": p.effective_stock,
            "reorder_point": p.reorder_point,
            "safety_stock": p.safety_stock,
            "lead_time_days": p.lead_time_days,
            "recommended_order_qty": p.recommended_order_qty,
            "urgency": p.urgency,
            "estimated_delivery_date": p.estimated_delivery_date.isoformat(),
            "estimated_total_cost_inr": str(p.estimated_total_cost),
        }
        for p in procurement[:6]
    ]

    context: dict[str, Any] = {
        "is_simulated": True,
        "currency": overview.currency,
        "focus": focus,
        "scope": {"facility_id": facility_id, "medicine_id": medicine_id},
        "network_summary": {
            "total_facilities": overview.total_facilities,
            "total_medicines": overview.total_medicines,
            "total_usable_units": overview.total_usable_units,
            "total_reserved_units": overview.total_reserved_units,
            "stockout_risk_counts": overview.stockout_risk_counts,
            "expiry_status_counts": overview.expiry_status_counts,
            "projected_wastage_units": overview.projected_wastage_units,
            "projected_wastage_value_inr": str(overview.projected_wastage_value),
            "feasible_redistribution_count": overview.feasible_redistribution_count,
            "urgent_procurement_count": overview.urgent_procurement_count,
            "standard_procurement_count": overview.standard_procurement_count,
            "estimated_procurement_budget_inr": str(overview.estimated_procurement_budget),
            "forecast_model_name": overview.forecast_model_name,
            "is_trained_ml_model": overview.is_trained_ml_model,
        },
        "at_risk_stockouts": at_risk_stockouts,
        "at_risk_expiry_batches": at_risk_expiry,
        "recommended_redistributions": top_transfers,
        "recommended_procurements": top_procurement,
    }

    digest = hashlib.sha256(
        json.dumps(context, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return context, digest
