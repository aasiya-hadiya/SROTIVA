"""Module 2: Deterministic Medicine Expiry Intelligence & FEFO Simulation."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import math

import pandas as pd

from app.analytics.common import (
    group_batches_by_pair,
    group_consumption_series,
    resolve_reference_date,
)
from app.analytics.forecasting import DemandForecaster, MovingAverageForecaster
from app.models.entities import (
    ConsumptionRecord,
    Facility,
    InventoryBatch,
    Medicine,
)

EXPIRY_SEVERITY_ORDER: dict[str, int] = {
    "EXPIRED": 0,
    "CRITICAL": 1,
    "WARNING": 2,
    "WATCH": 3,
    "HEALTHY": 4,
}


@dataclass(frozen=True)
class BatchExpiryAssessment:
    """Batch-level expiry risk and FEFO wastage projection."""

    batch_id: int
    batch_number: str
    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_sku: str
    medicine_name: str
    unit: str
    quantity_on_hand: int
    reserved_qty: int
    available_qty: int
    expiry_date: date
    days_to_expiry: int
    expiry_status: str
    avg_daily_consumption: float
    projected_consumable_units: int
    projected_wastage_units: int
    projected_wastage_value: Decimal
    currency: str
    recommended_action: str
    action_reason: str
    is_simulated: bool = True


def classify_expiry_status(days_to_expiry: int) -> str:
    """Categorize remaining shelf life into deterministic expiry tiers."""
    if days_to_expiry <= 0:
        return "EXPIRED"
    if days_to_expiry <= 30:
        return "CRITICAL"
    if days_to_expiry <= 60:
        return "WARNING"
    if days_to_expiry <= 90:
        return "WATCH"
    return "HEALTHY"


def analyze_batch_expiry_for_pair(
    *,
    facility: Facility,
    medicine: Medicine,
    batches: list[InventoryBatch],
    avg_daily_consumption: float,
    reference_date: date | None = None,
) -> list[BatchExpiryAssessment]:
    """Simulate FEFO (First Expiry, First Out) local consumption across batches for one pair."""
    ref_date = resolve_reference_date(reference_date)
    ordered = sorted(batches, key=lambda b: (b.expiry_date, b.id))

    assessments: list[BatchExpiryAssessment] = []
    day_cursor = 0.0

    for batch in ordered:
        days_to_expiry = (batch.expiry_date - ref_date).days
        expiry_status = classify_expiry_status(days_to_expiry)
        available_qty = batch.available_qty

        if days_to_expiry <= 0:
            # Expired stock cannot be dispensed; any remaining on-hand stock is wasted.
            consumable = 0
            wastage_units = batch.quantity_on_hand
            wastage_value = (Decimal(wastage_units) * batch.unit_cost).quantize(Decimal("0.01"))
            if wastage_units > 0:
                action = "DISPOSE_EXPIRED"
                reason = (
                    f"Batch expired {abs(days_to_expiry)} day(s) ago; quarantine and dispose of "
                    f"{wastage_units} {medicine.unit}."
                )
            else:
                action = "MONITOR"
                reason = "Expired batch has 0 units on hand."
        else:
            if avg_daily_consumption <= 0.0:
                consumable = 0
            else:
                window_days = max(0.0, float(days_to_expiry) - day_cursor)
                max_consumable_in_window = int(math.floor(window_days * avg_daily_consumption))
                consumable = min(available_qty, max_consumable_in_window)
                if consumable > 0:
                    day_cursor += consumable / avg_daily_consumption

            wastage_units = max(0, available_qty - consumable)
            wastage_value = (Decimal(wastage_units) * batch.unit_cost).quantize(Decimal("0.01"))

            if wastage_units > 0:
                action = "REDISTRIBUTE_EXCESS"
                reason = (
                    f"At {avg_daily_consumption:.1f} {medicine.unit}/day FEFO, only {consumable} of "
                    f"{available_qty} available units can be consumed before expiry in {days_to_expiry}d; "
                    f"{wastage_units} units at risk of wastage."
                )
            elif expiry_status in {"CRITICAL", "WARNING"} and available_qty > 0:
                action = "PRIORITIZE_FEFO"
                reason = (
                    f"Expires in {days_to_expiry}d, but full {available_qty} available units are "
                    f"projected to be consumed locally under FEFO dispensing."
                )
            else:
                action = "MONITOR"
                reason = f"Healthy shelf life ({days_to_expiry} days to expiry)."

        assessments.append(
            BatchExpiryAssessment(
                batch_id=batch.id,
                batch_number=batch.batch_number,
                facility_id=facility.id,
                facility_code=facility.code,
                facility_name=facility.name,
                medicine_id=medicine.id,
                medicine_sku=medicine.sku,
                medicine_name=medicine.name,
                unit=medicine.unit,
                quantity_on_hand=batch.quantity_on_hand,
                reserved_qty=batch.reserved_qty,
                available_qty=available_qty,
                expiry_date=batch.expiry_date,
                days_to_expiry=days_to_expiry,
                expiry_status=expiry_status,
                avg_daily_consumption=round(avg_daily_consumption, 2),
                projected_consumable_units=consumable,
                projected_wastage_units=wastage_units,
                projected_wastage_value=wastage_value,
                currency=batch.currency,
                recommended_action=action,
                action_reason=reason,
                is_simulated=True,
            )
        )

    return assessments


def analyze_network_expiry(
    *,
    facilities: list[Facility],
    medicines: list[Medicine],
    batches: list[InventoryBatch],
    consumption_records: list[ConsumptionRecord],
    reference_date: date | None = None,
    forecaster: DemandForecaster | None = None,
) -> list[BatchExpiryAssessment]:
    """Run batch-level expiry monitoring and FEFO wastage simulation across the network."""
    ref_date = resolve_reference_date(reference_date)
    active_forecaster = forecaster or MovingAverageForecaster(window_days=30)
    fac_map = {f.id: f for f in facilities}
    med_map = {m.id: m for m in medicines}
    batch_map = group_batches_by_pair(batches)
    series_map = group_consumption_series(consumption_records)

    assessments: list[BatchExpiryAssessment] = []
    for (fac_id, med_id), pair_batches in batch_map.items():
        fac = fac_map.get(fac_id)
        med = med_map.get(med_id)
        if fac is None or med is None:
            continue

        series = series_map.get((fac_id, med_id), pd.Series(dtype=float))
        adc = active_forecaster.forecast(series).predicted_daily_demand
        assessments.extend(
            analyze_batch_expiry_for_pair(
                facility=fac,
                medicine=med,
                batches=pair_batches,
                avg_daily_consumption=adc,
                reference_date=ref_date,
            )
        )

    assessments.sort(
        key=lambda item: (
            EXPIRY_SEVERITY_ORDER.get(item.expiry_status, 99),
            -item.projected_wastage_units,
            item.days_to_expiry,
            item.facility_code,
            item.batch_number,
        )
    )
    return assessments
