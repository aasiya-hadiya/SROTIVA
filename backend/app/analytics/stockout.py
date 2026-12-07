"""Module 1: Deterministic Predictive Stockout Intelligence."""

from dataclasses import dataclass
from datetime import date, timedelta
import math

import pandas as pd

from app.analytics.common import (
    RISK_ORDER,
    group_batches_by_pair,
    group_consumption_series,
    index_policies,
    resolve_policy_params,
    resolve_reference_date,
)
from app.analytics.forecasting import DemandForecaster, MovingAverageForecaster
from app.models.entities import (
    ConsumptionRecord,
    Facility,
    FacilityMedicinePolicy,
    InventoryBatch,
    Medicine,
)


@dataclass(frozen=True)
class StockoutPrediction:
    """Deterministic stockout analysis for a single (facility, medicine) pair."""

    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_sku: str
    medicine_name: str
    unit: str
    total_on_hand_unexpired: int
    reserved_stock: int
    usable_stock: int
    expired_stock: int
    avg_daily_consumption: float
    daily_demand_std: float
    recent_7d_adc: float
    prior_23d_adc: float
    demand_trend_pct: float
    trend_direction: str
    lead_time_days: int
    safety_stock_days: int
    target_coverage_days: int
    days_remaining: float | None
    estimated_stockout_date: date | None
    risk_level: str
    is_stockout_now: bool
    has_active_demand: bool
    forecast_model_name: str
    is_trained_ml_model: bool
    risk_reason: str
    is_simulated: bool = True


def classify_stockout_risk(
    *,
    usable_stock: int,
    avg_daily_consumption: float,
    days_remaining: float | None,
    lead_time_days: int,
    safety_stock_days: int,
) -> tuple[str, str]:
    """Classify stockout risk deterministically against lead time and safety buffer."""
    if avg_daily_consumption <= 0.0:
        if usable_stock == 0:
            return (
                "LOW",
                "Usable stock is 0, but historical daily consumption is 0 (no active depletion projected).",
            )
        return (
            "LOW",
            f"Usable stock is {usable_stock} units with 0 daily consumption; no depletion projected.",
        )

    assert days_remaining is not None
    critical_threshold = max(3.0, lead_time_days * 0.5)
    moderate_threshold = float(lead_time_days + safety_stock_days)

    if usable_stock == 0:
        return ("CRITICAL", "Usable stock is 0 units with active daily demand (immediate stockout).")
    if days_remaining <= critical_threshold:
        return (
            "CRITICAL",
            f"Estimated {days_remaining:.1f} days remaining is at or below critical threshold "
            f"({critical_threshold:.1f} days; lead time {lead_time_days}d).",
        )
    if days_remaining <= float(lead_time_days):
        return (
            "HIGH",
            f"Estimated {days_remaining:.1f} days remaining is within supplier lead time "
            f"({lead_time_days} days).",
        )
    if days_remaining <= moderate_threshold:
        return (
            "MODERATE",
            f"Estimated {days_remaining:.1f} days remaining falls within lead time + safety buffer "
            f"({lead_time_days + safety_stock_days} days).",
        )
    return (
        "LOW",
        f"Estimated {days_remaining:.1f} days remaining exceeds lead time + safety buffer "
        f"({lead_time_days + safety_stock_days} days).",
    )


def analyze_stockout_for_pair(
    *,
    facility: Facility,
    medicine: Medicine,
    batches: list[InventoryBatch],
    consumption_series: pd.Series,
    policy: FacilityMedicinePolicy | None = None,
    reference_date: date | None = None,
    forecaster: DemandForecaster | None = None,
) -> StockoutPrediction:
    """Compute stockout metrics for one facility-medicine pair."""
    ref_date = resolve_reference_date(reference_date)
    active_forecaster = forecaster or MovingAverageForecaster(window_days=30)
    lead_time_days, safety_stock_days, target_coverage_days = resolve_policy_params(
        facility, medicine, policy
    )

    expired_stock = sum(b.quantity_on_hand for b in batches if b.expiry_date <= ref_date)
    unexpired_batches = [b for b in batches if b.expiry_date > ref_date]
    total_on_hand_unexpired = sum(b.quantity_on_hand for b in unexpired_batches)
    reserved_stock = sum(b.reserved_qty for b in unexpired_batches)
    usable_stock = sum(b.available_qty for b in unexpired_batches)

    forecast = active_forecaster.forecast(consumption_series, horizon_days=lead_time_days)
    adc = forecast.predicted_daily_demand
    has_active_demand = adc > 0.0

    if not has_active_demand:
        days_remaining: float | None = None
        est_stockout_date: date | None = None
    elif usable_stock <= 0:
        days_remaining = 0.0
        est_stockout_date = ref_date
    else:
        raw_days = usable_stock / adc
        days_remaining = round(raw_days, 2)
        est_stockout_date = ref_date + timedelta(days=math.floor(raw_days))

    risk_level, risk_reason = classify_stockout_risk(
        usable_stock=usable_stock,
        avg_daily_consumption=adc,
        days_remaining=days_remaining,
        lead_time_days=lead_time_days,
        safety_stock_days=safety_stock_days,
    )

    return StockoutPrediction(
        facility_id=facility.id,
        facility_code=facility.code,
        facility_name=facility.name,
        medicine_id=medicine.id,
        medicine_sku=medicine.sku,
        medicine_name=medicine.name,
        unit=medicine.unit,
        total_on_hand_unexpired=total_on_hand_unexpired,
        reserved_stock=reserved_stock,
        usable_stock=usable_stock,
        expired_stock=expired_stock,
        avg_daily_consumption=round(adc, 2),
        daily_demand_std=round(forecast.daily_demand_std, 2),
        recent_7d_adc=round(forecast.recent_7d_adc, 2),
        prior_23d_adc=round(forecast.prior_23d_adc, 2),
        demand_trend_pct=forecast.demand_trend_pct,
        trend_direction=forecast.trend_direction,
        lead_time_days=lead_time_days,
        safety_stock_days=safety_stock_days,
        target_coverage_days=target_coverage_days,
        days_remaining=days_remaining,
        estimated_stockout_date=est_stockout_date,
        risk_level=risk_level,
        is_stockout_now=(usable_stock == 0 and has_active_demand),
        has_active_demand=has_active_demand,
        forecast_model_name=forecast.model_name,
        is_trained_ml_model=forecast.is_trained_ml_model,
        risk_reason=risk_reason,
        is_simulated=True,
    )


def analyze_network_stockouts(
    *,
    facilities: list[Facility],
    medicines: list[Medicine],
    batches: list[InventoryBatch],
    consumption_records: list[ConsumptionRecord],
    policies: list[FacilityMedicinePolicy],
    reference_date: date | None = None,
    forecaster: DemandForecaster | None = None,
) -> list[StockoutPrediction]:
    """Compute stockout intelligence across all active facility-medicine pairs."""
    ref_date = resolve_reference_date(reference_date)
    fac_map = {f.id: f for f in facilities}
    med_map = {m.id: m for m in medicines}
    batch_map = group_batches_by_pair(batches)
    series_map = group_consumption_series(consumption_records)
    policy_map = index_policies(policies)

    active_pairs = sorted(set(batch_map.keys()) | set(series_map.keys()) | set(policy_map.keys()))
    results: list[StockoutPrediction] = []

    for fac_id, med_id in active_pairs:
        fac = fac_map.get(fac_id)
        med = med_map.get(med_id)
        if fac is None or med is None:
            continue
        results.append(
            analyze_stockout_for_pair(
                facility=fac,
                medicine=med,
                batches=batch_map.get((fac_id, med_id), []),
                consumption_series=series_map.get((fac_id, med_id), pd.Series(dtype=float)),
                policy=policy_map.get((fac_id, med_id)),
                reference_date=ref_date,
                forecaster=forecaster,
            )
        )

    results.sort(
        key=lambda item: (
            RISK_ORDER.get(item.risk_level, 99),
            item.days_remaining if item.days_remaining is not None else float("inf"),
            item.facility_code,
            item.medicine_sku,
        )
    )
    return results
