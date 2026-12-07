"""Module 4: Deterministic Intelligent Procurement Planning Engine."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
import math

import pandas as pd

from app.analytics.common import (
    group_batches_by_pair,
    group_consumption_series,
    index_policies,
    resolve_policy_params,
    resolve_reference_date,
    summarize_inbound_procurement,
    summarize_inbound_transfers,
)
from app.analytics.forecasting import DemandForecaster, MovingAverageForecaster
from app.models.entities import (
    ConsumptionRecord,
    Facility,
    FacilityMedicinePolicy,
    InventoryBatch,
    Medicine,
    ProcurementOrder,
    TransferProposal,
)

SERVICE_LEVEL_Z_95 = 1.65

URGENCY_ORDER: dict[str, int] = {
    "URGENT": 0,
    "STANDARD": 1,
    "NOT_NEEDED": 2,
}


@dataclass(frozen=True)
class ProcurementPlanItem:
    """Deterministic reorder point, safety stock, and order quantity recommendation."""

    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_sku: str
    medicine_name: str
    unit: str
    usable_stock: int
    inbound_po_qty: int
    approved_inbound_transfer_qty: int
    effective_stock: int
    avg_daily_consumption: float
    daily_demand_std: float
    lead_time_days: int
    lead_time_demand: float
    safety_stock: int
    reorder_point: int
    target_coverage_days: int
    needs_procurement: bool
    recommended_order_qty: int
    urgency: str
    estimated_delivery_date: date
    unit_cost: Decimal
    estimated_total_cost: Decimal
    currency: str
    rationale: str
    is_simulated: bool = True


def analyze_procurement_for_pair(
    *,
    facility: Facility,
    medicine: Medicine,
    batches: list[InventoryBatch],
    consumption_series: pd.Series,
    policy: FacilityMedicinePolicy | None = None,
    inbound_po_qty: int = 0,
    approved_inbound_transfer_qty: int = 0,
    reference_date: date | None = None,
    forecaster: DemandForecaster | None = None,
) -> ProcurementPlanItem:
    """Calculate reorder point, safety stock, urgency, and purchase quantity for one pair."""
    ref_date = resolve_reference_date(reference_date)
    active_forecaster = forecaster or MovingAverageForecaster(window_days=30)
    lead_time_days, safety_stock_days, target_coverage_days = resolve_policy_params(
        facility, medicine, policy
    )

    usable_stock = sum(b.available_qty for b in batches if b.expiry_date > ref_date)
    effective_stock = usable_stock + inbound_po_qty + approved_inbound_transfer_qty

    forecast = active_forecaster.forecast(consumption_series, horizon_days=lead_time_days)
    adc = forecast.predicted_daily_demand
    std = forecast.daily_demand_std

    lead_time_demand = round(adc * lead_time_days, 2)
    statistical_ss = math.ceil(SERVICE_LEVEL_Z_95 * std * math.sqrt(lead_time_days))
    policy_ss = math.ceil(adc * safety_stock_days)
    safety_stock = max(policy_ss, statistical_ss)
    reorder_point = math.ceil(lead_time_demand + safety_stock)

    needs_procurement = (adc > 0.0) and (effective_stock <= reorder_point)
    if needs_procurement:
        raw_qty = math.ceil(adc * target_coverage_days + reorder_point - effective_stock)
        recommended_qty = max(medicine.min_order_qty, raw_qty)
        if effective_stock <= lead_time_demand:
            urgency = "URGENT"
        else:
            urgency = "STANDARD"
    else:
        recommended_qty = 0
        urgency = "NOT_NEEDED"

    est_delivery = ref_date + timedelta(days=lead_time_days)
    total_cost = (Decimal(recommended_qty) * medicine.unit_cost).quantize(Decimal("0.01"))

    if adc <= 0.0:
        rationale = "Zero active daily consumption; no replenishment order required."
    elif needs_procurement:
        rationale = (
            f"Effective stock ({effective_stock} = {usable_stock} usable + {inbound_po_qty} PO + "
            f"{approved_inbound_transfer_qty} approved inbound) is at/below ROP ({reorder_point}). "
            f"Lead-time demand is {lead_time_demand:.1f} {medicine.unit} over {lead_time_days}d "
            f"with {safety_stock} safety stock."
        )
    else:
        rationale = (
            f"Effective stock ({effective_stock}) exceeds reorder point ({reorder_point}); "
            f"no order needed."
        )

    return ProcurementPlanItem(
        facility_id=facility.id,
        facility_code=facility.code,
        facility_name=facility.name,
        medicine_id=medicine.id,
        medicine_sku=medicine.sku,
        medicine_name=medicine.name,
        unit=medicine.unit,
        usable_stock=usable_stock,
        inbound_po_qty=inbound_po_qty,
        approved_inbound_transfer_qty=approved_inbound_transfer_qty,
        effective_stock=effective_stock,
        avg_daily_consumption=round(adc, 2),
        daily_demand_std=round(std, 2),
        lead_time_days=lead_time_days,
        lead_time_demand=lead_time_demand,
        safety_stock=safety_stock,
        reorder_point=reorder_point,
        target_coverage_days=target_coverage_days,
        needs_procurement=needs_procurement,
        recommended_order_qty=recommended_qty,
        urgency=urgency,
        estimated_delivery_date=est_delivery,
        unit_cost=medicine.unit_cost,
        estimated_total_cost=total_cost,
        currency=medicine.currency,
        rationale=rationale,
        is_simulated=True,
    )


def generate_procurement_plan(
    *,
    facilities: list[Facility],
    medicines: list[Medicine],
    batches: list[InventoryBatch],
    consumption_records: list[ConsumptionRecord],
    policies: list[FacilityMedicinePolicy],
    existing_orders: list[ProcurementOrder] | None = None,
    existing_transfers: list[TransferProposal] | None = None,
    reference_date: date | None = None,
    forecaster: DemandForecaster | None = None,
    only_actionable: bool = False,
) -> list[ProcurementPlanItem]:
    """Compute procurement recommendations across all active facility-medicine pairs."""
    ref_date = resolve_reference_date(reference_date)
    fac_map = {f.id: f for f in facilities}
    med_map = {m.id: m for m in medicines}
    batch_map = group_batches_by_pair(batches)
    series_map = group_consumption_series(consumption_records)
    policy_map = index_policies(policies)
    inbound_po_map = summarize_inbound_procurement(existing_orders or [])
    inbound_tr_map = summarize_inbound_transfers(existing_transfers or [])

    active_pairs = sorted(set(batch_map.keys()) | set(series_map.keys()) | set(policy_map.keys()))
    plan: list[ProcurementPlanItem] = []

    for fac_id, med_id in active_pairs:
        fac = fac_map.get(fac_id)
        med = med_map.get(med_id)
        if fac is None or med is None:
            continue
        item = analyze_procurement_for_pair(
            facility=fac,
            medicine=med,
            batches=batch_map.get((fac_id, med_id), []),
            consumption_series=series_map.get((fac_id, med_id), pd.Series(dtype=float)),
            policy=policy_map.get((fac_id, med_id)),
            inbound_po_qty=inbound_po_map.get((fac_id, med_id), 0),
            approved_inbound_transfer_qty=inbound_tr_map.get((fac_id, med_id), 0),
            reference_date=ref_date,
            forecaster=forecaster,
        )
        if only_actionable and not item.needs_procurement:
            continue
        plan.append(item)

    plan.sort(
        key=lambda p: (
            URGENCY_ORDER.get(p.urgency, 99),
            p.effective_stock - p.reorder_point,
            p.facility_code,
            p.medicine_sku,
        )
    )
    return plan
