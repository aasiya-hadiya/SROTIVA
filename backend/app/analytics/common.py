"""Shared deterministic grouping and lookup helpers for analytics engines."""

from collections import defaultdict
from datetime import date

import pandas as pd

from app.models.entities import (
    ConsumptionRecord,
    Facility,
    FacilityMedicinePolicy,
    InventoryBatch,
    Medicine,
    ProcurementOrder,
    ProcurementStatus,
    TransferProposal,
    TransferStatus,
)

RISK_ORDER: dict[str, int] = {
    "CRITICAL": 0,
    "HIGH": 1,
    "MODERATE": 2,
    "LOW": 3,
}


def group_batches_by_pair(
    batches: list[InventoryBatch],
) -> dict[tuple[int, int], list[InventoryBatch]]:
    """Group inventory batches by (facility_id, medicine_id), sorted deterministically by expiry."""
    grouped: dict[tuple[int, int], list[InventoryBatch]] = defaultdict(list)
    for batch in batches:
        grouped[(batch.facility_id, batch.medicine_id)].append(batch)
    for pair_batches in grouped.values():
        pair_batches.sort(key=lambda b: (b.expiry_date, b.id))
    return dict(grouped)


def group_consumption_series(
    records: list[ConsumptionRecord],
) -> dict[tuple[int, int], pd.Series]:
    """Convert historical consumption records into chronologically sorted Pandas Series."""
    grouped: dict[tuple[int, int], list[ConsumptionRecord]] = defaultdict(list)
    for rec in records:
        grouped[(rec.facility_id, rec.medicine_id)].append(rec)

    series_map: dict[tuple[int, int], pd.Series] = {}
    for pair, recs in grouped.items():
        recs.sort(key=lambda r: r.consumption_date)
        series_map[pair] = pd.Series(
            [r.units_consumed for r in recs],
            index=pd.Index([r.consumption_date for r in recs], name="date"),
            dtype=float,
        )
    return series_map


def index_policies(
    policies: list[FacilityMedicinePolicy],
) -> dict[tuple[int, int], FacilityMedicinePolicy]:
    return {(p.facility_id, p.medicine_id): p for p in policies}


def resolve_policy_params(
    facility: Facility,
    medicine: Medicine,
    policy: FacilityMedicinePolicy | None,
) -> tuple[int, int, int]:
    """Return (lead_time_days, safety_stock_days, target_coverage_days) deterministically."""
    if policy is not None:
        return (
            policy.lead_time_days,
            policy.safety_stock_days,
            policy.target_coverage_days,
        )
    return (
        medicine.default_lead_time_days,
        facility.default_safety_stock_days,
        30,
    )


def summarize_inbound_transfers(
    transfers: list[TransferProposal],
) -> dict[tuple[int, int], int]:
    """Sum approved or in-transit inbound transfer quantities by (destination_facility_id, medicine_id)."""
    inbound: dict[tuple[int, int], int] = defaultdict(int)
    active_statuses = {TransferStatus.APPROVED.value, TransferStatus.DISPATCHED.value}
    for tr in transfers:
        if tr.status in active_statuses:
            inbound[(tr.destination_facility_id, tr.medicine_id)] += tr.proposed_qty
    return dict(inbound)


def summarize_inbound_procurement(
    orders: list[ProcurementOrder],
) -> dict[tuple[int, int], int]:
    """Sum open procurement quantities (DRAFT/SUBMITTED) by (facility_id, medicine_id)."""
    inbound: dict[tuple[int, int], int] = defaultdict(int)
    open_statuses = {ProcurementStatus.DRAFT.value, ProcurementStatus.SUBMITTED.value}
    for order in orders:
        if order.status in open_statuses:
            inbound[(order.facility_id, order.medicine_id)] += order.ordered_qty
    return dict(inbound)


def resolve_reference_date(reference_date: date | None) -> date:
    return reference_date or date.today()
