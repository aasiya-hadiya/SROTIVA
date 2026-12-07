"""Phase 2 tests: Predictive Stockout Intelligence (deterministic formulas & edge cases)."""

from datetime import date, timedelta
from decimal import Decimal

import pandas as pd
from sqlalchemy.orm import Session

from app.analytics.forecasting import DemandForecastResult, MovingAverageForecaster
from app.analytics.stockout import (
    analyze_network_stockouts,
    analyze_stockout_for_pair,
)
from app.models.entities import (
    Facility,
    FacilityMedicinePolicy,
    FacilityType,
    InventoryBatch,
    Medicine,
)
from app.repositories.supply_chain_repo import SupplyChainRepository


def _make_facility(fac_id: int = 1, safety_days: int = 7) -> Facility:
    return Facility(
        id=fac_id,
        code=f"SIM-FAC-{fac_id:02d}",
        name=f"Test Facility {fac_id} (Simulated)",
        facility_type=FacilityType.PHC.value,
        region="Konkan",
        district="Palghar",
        latitude=19.7,
        longitude=72.8,
        cold_chain_capable=True,
        default_safety_stock_days=safety_days,
        is_simulated=True,
    )


def _make_medicine(med_id: int = 1, lead_time: int = 6) -> Medicine:
    return Medicine(
        id=med_id,
        sku=f"SIM-MED-{med_id:02d}",
        name="Ceftriaxone 1g Injection",
        generic_name="Ceftriaxone",
        category="Antibiotics",
        unit="vials",
        is_essential=True,
        requires_cold_chain=False,
        unit_cost=Decimal("68.00"),
        currency="INR",
        default_lead_time_days=lead_time,
        min_order_qty=50,
        is_simulated=True,
    )


def _make_batch(
    batch_id: int,
    qty: int,
    reserved: int,
    expiry_date: date,
    ref_date: date,
) -> InventoryBatch:
    return InventoryBatch(
        id=batch_id,
        facility_id=1,
        medicine_id=1,
        batch_number=f"SIM-BCH-{batch_id:03d}",
        quantity_on_hand=qty,
        reserved_qty=reserved,
        expiry_date=expiry_date,
        received_date=ref_date - timedelta(days=30),
        unit_cost=Decimal("68.00"),
        currency="INR",
        is_simulated=True,
    )


def test_stockout_accounts_for_expired_and_reserved_stock() -> None:
    ref = date(2026, 12, 6)
    fac = _make_facility(safety_days=7)
    med = _make_medicine(lead_time=6)
    policy = FacilityMedicinePolicy(
        facility_id=1, medicine_id=1, lead_time_days=6, safety_stock_days=7, target_coverage_days=30
    )

    batches = [
        # Expired yesterday -> excluded from usable & on_hand_unexpired, counted in expired_stock
        _make_batch(1, qty=40, reserved=0, expiry_date=ref - timedelta(days=1), ref_date=ref),
        # Expiring today -> expired (expiry_date <= ref_date)
        _make_batch(2, qty=10, reserved=0, expiry_date=ref, ref_date=ref),
        # Active batch with 50 reserved -> only 100 usable!
        _make_batch(3, qty=150, reserved=50, expiry_date=ref + timedelta(days=60), ref_date=ref),
    ]
    # Constant 20 units/day consumption over 30 days -> ADC = 20.0
    series = pd.Series([20.0] * 30)

    result = analyze_stockout_for_pair(
        facility=fac,
        medicine=med,
        batches=batches,
        consumption_series=series,
        policy=policy,
        reference_date=ref,
    )

    assert result.expired_stock == 50
    assert result.total_on_hand_unexpired == 150
    assert result.reserved_stock == 50
    assert result.usable_stock == 100
    assert result.avg_daily_consumption == 20.0
    assert result.days_remaining == 5.0
    assert result.estimated_stockout_date == date(2026, 12, 11)
    # 5.0 <= lead_time (6) and > max(3.0, 6*0.5=3.0) -> HIGH
    assert result.risk_level == "HIGH"
    assert result.is_stockout_now is False
    assert result.is_trained_ml_model is False


def test_stockout_zero_consumption_and_zero_stock_edge_cases() -> None:
    ref = date(2026, 12, 6)
    fac = _make_facility()
    med = _make_medicine(lead_time=6)

    # Case 1: Zero consumption with stock on hand
    res_zero_demand = analyze_stockout_for_pair(
        facility=fac,
        medicine=med,
        batches=[_make_batch(1, qty=100, reserved=0, expiry_date=ref + timedelta(days=90), ref_date=ref)],
        consumption_series=pd.Series([0.0] * 14),
        reference_date=ref,
    )
    assert res_zero_demand.avg_daily_consumption == 0.0
    assert res_zero_demand.days_remaining is None
    assert res_zero_demand.estimated_stockout_date is None
    assert res_zero_demand.has_active_demand is False
    assert res_zero_demand.risk_level == "LOW"

    # Case 2: Zero usable stock (all reserved) with active demand -> immediate CRITICAL stockout
    res_zero_usable = analyze_stockout_for_pair(
        facility=fac,
        medicine=med,
        batches=[_make_batch(2, qty=50, reserved=50, expiry_date=ref + timedelta(days=90), ref_date=ref)],
        consumption_series=pd.Series([10.0] * 30),
        reference_date=ref,
    )
    assert res_zero_usable.usable_stock == 0
    assert res_zero_usable.days_remaining == 0.0
    assert res_zero_usable.estimated_stockout_date == ref
    assert res_zero_usable.is_stockout_now is True
    assert res_zero_usable.risk_level == "CRITICAL"


def test_stockout_risk_tiers_and_surge_trend() -> None:
    ref = date(2026, 12, 6)
    fac = _make_facility(safety_days=7)
    med = _make_medicine(lead_time=6)
    # 23 days at 10/day + 7 days at 20/day -> ADC = (230 + 140)/30 = 12.3333, trend = +100% (SURGING)
    series = pd.Series([10.0] * 23 + [20.0] * 7)

    # CRITICAL: 24 usable / 12.3333 = 1.95d <= 3.0d
    crit = analyze_stockout_for_pair(
        facility=fac,
        medicine=med,
        batches=[_make_batch(1, qty=24, reserved=0, expiry_date=ref + timedelta(days=60), ref_date=ref)],
        consumption_series=series,
        reference_date=ref,
    )
    assert crit.risk_level == "CRITICAL"
    assert crit.trend_direction == "SURGING"
    assert crit.demand_trend_pct == 100.0

    # MODERATE: 123 usable / 12.3333 = 9.97d (between 6d LT and 13d LT+SS)
    mod = analyze_stockout_for_pair(
        facility=fac,
        medicine=med,
        batches=[_make_batch(2, qty=123, reserved=0, expiry_date=ref + timedelta(days=60), ref_date=ref)],
        consumption_series=series,
        reference_date=ref,
    )
    assert mod.risk_level == "MODERATE"

    # LOW: 300 usable / 12.3333 = 24.32d > 13d
    low = analyze_stockout_for_pair(
        facility=fac,
        medicine=med,
        batches=[_make_batch(3, qty=300, reserved=0, expiry_date=ref + timedelta(days=60), ref_date=ref)],
        consumption_series=series,
        reference_date=ref,
    )
    assert low.risk_level == "LOW"


def test_stockout_accepts_custom_forecaster_interface() -> None:
    class StubMLForecaster:
        @property
        def name(self) -> str:
            return "stub_test_forecaster"

        @property
        def is_trained_ml_model(self) -> bool:
            return False

        def forecast(self, daily_consumption: pd.Series, horizon_days: int = 14) -> DemandForecastResult:
            return DemandForecastResult(
                predicted_daily_demand=25.0,
                daily_demand_std=1.0,
                recent_7d_adc=25.0,
                prior_23d_adc=25.0,
                demand_trend_pct=0.0,
                trend_direction="STABLE",
                horizon_days=horizon_days,
                horizon_total_demand=25.0 * horizon_days,
                window_days_used=len(daily_consumption),
                model_name=self.name,
                is_trained_ml_model=False,
            )

    ref = date(2026, 12, 6)
    res = analyze_stockout_for_pair(
        facility=_make_facility(),
        medicine=_make_medicine(lead_time=6),
        batches=[_make_batch(1, qty=100, reserved=0, expiry_date=ref + timedelta(days=90), ref_date=ref)],
        consumption_series=pd.Series([10.0] * 30),
        reference_date=ref,
        forecaster=StubMLForecaster(),
    )
    assert res.forecast_model_name == "stub_test_forecaster"
    assert res.avg_daily_consumption == 25.0
    assert res.days_remaining == 4.0


def test_network_stockouts_on_seeded_db(db_session: Session) -> None:
    repo = SupplyChainRepository(db_session)
    predictions = analyze_network_stockouts(
        facilities=repo.list_facilities(),
        medicines=repo.list_medicines(),
        batches=repo.list_batches(),
        consumption_records=repo.list_consumption_records(),
        policies=repo.list_policies(),
        forecaster=MovingAverageForecaster(window_days=30),
    )
    assert len(predictions) >= 30
    risks = {p.risk_level for p in predictions}
    assert {"CRITICAL", "HIGH", "LOW"}.issubset(risks)
    assert any(p.is_stockout_now for p in predictions)
