"""Phase 2 tests: Medicine Expiry Intelligence & FEFO Simulation."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.analytics.expiry import (
    analyze_batch_expiry_for_pair,
    analyze_network_expiry,
    classify_expiry_status,
)
from app.models.entities import Facility, FacilityType, InventoryBatch, Medicine
from app.repositories.supply_chain_repo import SupplyChainRepository


def _setup_fac_med() -> tuple[Facility, Medicine]:
    fac = Facility(
        id=1,
        code="SIM-FAC-06",
        name="Raigad Hospital (Simulated)",
        facility_type=FacilityType.DISTRICT_HOSPITAL.value,
        region="Konkan",
        district="Raigad",
        latitude=18.5,
        longitude=73.1,
        cold_chain_capable=True,
        default_safety_stock_days=7,
        is_simulated=True,
    )
    med = Medicine(
        id=1,
        sku="SIM-MED-01",
        name="Ceftriaxone 1g Injection",
        generic_name="Ceftriaxone",
        category="Antibiotics",
        unit="vials",
        is_essential=True,
        requires_cold_chain=False,
        unit_cost=Decimal("68.00"),
        currency="INR",
        default_lead_time_days=6,
        min_order_qty=50,
        is_simulated=True,
    )
    return fac, med


def test_expiry_tier_classification() -> None:
    assert classify_expiry_status(-2) == "EXPIRED"
    assert classify_expiry_status(0) == "EXPIRED"
    assert classify_expiry_status(1) == "CRITICAL"
    assert classify_expiry_status(30) == "CRITICAL"
    assert classify_expiry_status(31) == "WARNING"
    assert classify_expiry_status(60) == "WARNING"
    assert classify_expiry_status(61) == "WATCH"
    assert classify_expiry_status(90) == "WATCH"
    assert classify_expiry_status(91) == "HEALTHY"


def test_fefo_sequential_consumption_and_wastage_math() -> None:
    ref = date(2026, 12, 6)
    fac, med = _setup_fac_med()

    batches = [
        # Batch A: expired 3 days ago -> 0 consumable, 25 wasted
        InventoryBatch(
            id=1,
            facility_id=1,
            medicine_id=1,
            batch_number="SIM-EXP-01",
            quantity_on_hand=25,
            reserved_qty=0,
            expiry_date=ref - timedelta(days=3),
            received_date=ref - timedelta(days=100),
            unit_cost=Decimal("68.00"),
            currency="INR",
            is_simulated=True,
        ),
        # Batch B: expires in 20 days, 100 units -> at 10/day takes days 0..10 -> 0 waste
        InventoryBatch(
            id=2,
            facility_id=1,
            medicine_id=1,
            batch_number="SIM-FEFO-01",
            quantity_on_hand=100,
            reserved_qty=0,
            expiry_date=ref + timedelta(days=20),
            received_date=ref - timedelta(days=40),
            unit_cost=Decimal("68.00"),
            currency="INR",
            is_simulated=True,
        ),
        # Batch C: expires in 30 days, 280 units (30 reserved -> 250 available).
        # Only days 10..30 = 20 days remain = 200 units consumable -> 50 units wasted!
        InventoryBatch(
            id=3,
            facility_id=1,
            medicine_id=1,
            batch_number="SIM-FEFO-02",
            quantity_on_hand=280,
            reserved_qty=30,
            expiry_date=ref + timedelta(days=30),
            received_date=ref - timedelta(days=20),
            unit_cost=Decimal("68.00"),
            currency="INR",
            is_simulated=True,
        ),
    ]

    results = analyze_batch_expiry_for_pair(
        facility=fac,
        medicine=med,
        batches=batches,
        avg_daily_consumption=10.0,
        reference_date=ref,
    )

    by_num = {r.batch_number: r for r in results}

    assert by_num["SIM-EXP-01"].expiry_status == "EXPIRED"
    assert by_num["SIM-EXP-01"].projected_consumable_units == 0
    assert by_num["SIM-EXP-01"].projected_wastage_units == 25
    assert by_num["SIM-EXP-01"].projected_wastage_value == Decimal("1700.00")
    assert by_num["SIM-EXP-01"].recommended_action == "DISPOSE_EXPIRED"

    assert by_num["SIM-FEFO-01"].expiry_status == "CRITICAL"
    assert by_num["SIM-FEFO-01"].projected_consumable_units == 100
    assert by_num["SIM-FEFO-01"].projected_wastage_units == 0
    assert by_num["SIM-FEFO-01"].recommended_action == "PRIORITIZE_FEFO"

    assert by_num["SIM-FEFO-02"].available_qty == 250
    assert by_num["SIM-FEFO-02"].projected_consumable_units == 200
    assert by_num["SIM-FEFO-02"].projected_wastage_units == 50
    assert by_num["SIM-FEFO-02"].projected_wastage_value == Decimal("3400.00")
    assert by_num["SIM-FEFO-02"].currency == "INR"
    assert by_num["SIM-FEFO-02"].recommended_action == "REDISTRIBUTE_EXCESS"


def test_fefo_zero_demand_projects_full_wastage() -> None:
    ref = date(2026, 12, 6)
    fac, med = _setup_fac_med()
    batch = InventoryBatch(
        id=10,
        facility_id=1,
        medicine_id=1,
        batch_number="SIM-ZERO-01",
        quantity_on_hand=60,
        reserved_qty=10,
        expiry_date=ref + timedelta(days=25),
        received_date=ref - timedelta(days=30),
        unit_cost=Decimal("68.00"),
        currency="INR",
        is_simulated=True,
    )
    results = analyze_batch_expiry_for_pair(
        facility=fac,
        medicine=med,
        batches=[batch],
        avg_daily_consumption=0.0,
        reference_date=ref,
    )
    assert results[0].projected_consumable_units == 0
    assert results[0].projected_wastage_units == 50
    assert results[0].recommended_action == "REDISTRIBUTE_EXCESS"


def test_network_expiry_on_seeded_db(db_session: Session) -> None:
    repo = SupplyChainRepository(db_session)
    assessments = analyze_network_expiry(
        facilities=repo.list_facilities(),
        medicines=repo.list_medicines(),
        batches=repo.list_batches(),
        consumption_records=repo.list_consumption_records(),
    )
    actions = {a.recommended_action for a in assessments}
    statuses = {a.expiry_status for a in assessments}
    assert "EXPIRED" in statuses
    assert "CRITICAL" in statuses
    assert {"DISPOSE_EXPIRED", "REDISTRIBUTE_EXCESS", "MONITOR"}.issubset(actions)
