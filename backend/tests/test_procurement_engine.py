"""Phase 2 tests: Intelligent Procurement Planning Engine."""

from datetime import date, timedelta
from decimal import Decimal

import pandas as pd
from sqlalchemy.orm import Session

from app.analytics.procurement import (
    analyze_procurement_for_pair,
    generate_procurement_plan,
)
from app.models.entities import (
    Facility,
    FacilityMedicinePolicy,
    FacilityType,
    InventoryBatch,
    Medicine,
)
from app.repositories.supply_chain_repo import SupplyChainRepository


def _fac_med_policy() -> tuple[Facility, Medicine, FacilityMedicinePolicy]:
    fac = Facility(
        id=1,
        code="SIM-FAC-03",
        name="Thane Tertiary Hospital (Simulated)",
        facility_type=FacilityType.TERTIARY_HOSPITAL.value,
        region="Mumbai Metropolitan",
        district="Thane",
        latitude=19.2,
        longitude=72.9,
        cold_chain_capable=True,
        default_safety_stock_days=7,
        is_simulated=True,
    )
    med = Medicine(
        id=1,
        sku="SIM-MED-17",
        name="Heparin Sodium 5000 IU/mL",
        generic_name="Heparin Sodium",
        category="Anticoagulant",
        unit="vials",
        is_essential=True,
        requires_cold_chain=False,
        unit_cost=Decimal("165.00"),
        currency="INR",
        default_lead_time_days=10,
        min_order_qty=50,
        is_simulated=True,
    )
    policy = FacilityMedicinePolicy(
        facility_id=1, medicine_id=1, lead_time_days=10, safety_stock_days=7, target_coverage_days=30
    )
    return fac, med, policy


def test_procurement_rop_safety_stock_and_urgent_order_math() -> None:
    ref = date(2026, 12, 6)
    fac, med, policy = _fac_med_policy()

    # Constant 14/day over 30 days -> std=0, lead_time=10 -> LTD = 140
    # safety_stock = max(ceil(14*7)=98, 0) = 98
    # ROP = 140 + 98 = 238
    # usable_stock = 56 (<= 140 LTD) -> URGENT
    # recommended_order_qty = max(50, ceil(14*30 + 238 - 56)) = 420 + 238 - 56 = 602
    batches = [
        InventoryBatch(
            id=1,
            facility_id=1,
            medicine_id=1,
            batch_number="SIM-BCH-01",
            quantity_on_hand=56,
            reserved_qty=0,
            expiry_date=ref + timedelta(days=120),
            received_date=ref - timedelta(days=20),
            unit_cost=Decimal("165.00"),
            currency="INR",
            is_simulated=True,
        )
    ]

    item = analyze_procurement_for_pair(
        facility=fac,
        medicine=med,
        batches=batches,
        consumption_series=pd.Series([14.0] * 30),
        policy=policy,
        reference_date=ref,
    )

    assert item.lead_time_demand == 140.0
    assert item.safety_stock == 98
    assert item.reorder_point == 238
    assert item.needs_procurement is True
    assert item.urgency == "URGENT"
    assert item.recommended_order_qty == 602
    assert item.estimated_delivery_date == date(2026, 12, 16)
    assert item.estimated_total_cost == Decimal("99330.00")
    assert item.currency == "INR"


def test_procurement_accounts_for_inbound_po_and_approved_transfers() -> None:
    ref = date(2026, 12, 6)
    fac, med, policy = _fac_med_policy()
    batches = [
        InventoryBatch(
            id=1,
            facility_id=1,
            medicine_id=1,
            batch_number="SIM-BCH-01",
            quantity_on_hand=56,
            reserved_qty=0,
            expiry_date=ref + timedelta(days=120),
            received_date=ref - timedelta(days=20),
            unit_cost=Decimal("165.00"),
            currency="INR",
            is_simulated=True,
        )
    ]

    # Add 120 inbound PO + 20 approved transfer -> effective = 196 (still <= ROP 238, but > LTD 140 -> STANDARD)
    standard_item = analyze_procurement_for_pair(
        facility=fac,
        medicine=med,
        batches=batches,
        consumption_series=pd.Series([14.0] * 30),
        policy=policy,
        inbound_po_qty=120,
        approved_inbound_transfer_qty=20,
        reference_date=ref,
    )
    assert standard_item.effective_stock == 196
    assert standard_item.urgency == "STANDARD"
    assert standard_item.recommended_order_qty == 462  # 420 + 238 - 196

    # Add enough inbound supply to exceed ROP (238) -> NOT_NEEDED
    covered_item = analyze_procurement_for_pair(
        facility=fac,
        medicine=med,
        batches=batches,
        consumption_series=pd.Series([14.0] * 30),
        policy=policy,
        inbound_po_qty=200,
        approved_inbound_transfer_qty=0,
        reference_date=ref,
    )
    assert covered_item.effective_stock == 256
    assert covered_item.needs_procurement is False
    assert covered_item.urgency == "NOT_NEEDED"
    assert covered_item.recommended_order_qty == 0


def test_procurement_statistical_safety_stock_and_zero_demand() -> None:
    ref = date(2026, 12, 6)
    fac, med, policy = _fac_med_policy()
    # High variance series: alternating 2 and 26 -> mean=14, std=12
    # statistical_ss = ceil(1.65 * 12 * sqrt(10)) = ceil(62.61) = 63
    # policy_ss = ceil(14 * 7) = 98 -> max(98, 63) = 98
    # If safety_stock_days=2 -> policy_ss=28 -> statistical_ss=63 dominates!
    short_policy = FacilityMedicinePolicy(
        facility_id=1, medicine_id=1, lead_time_days=10, safety_stock_days=2, target_coverage_days=30
    )
    high_var_item = analyze_procurement_for_pair(
        facility=fac,
        medicine=med,
        batches=[],
        consumption_series=pd.Series([2.0, 26.0] * 15),
        policy=short_policy,
        reference_date=ref,
    )
    assert high_var_item.safety_stock == 63

    # Zero consumption edge case
    zero_item = analyze_procurement_for_pair(
        facility=fac,
        medicine=med,
        batches=[],
        consumption_series=pd.Series([0.0] * 30),
        policy=policy,
        reference_date=ref,
    )
    assert zero_item.needs_procurement is False
    assert zero_item.urgency == "NOT_NEEDED"
    assert zero_item.recommended_order_qty == 0


def test_seeded_procurement_plan_identifies_urgent_items(db_session: Session) -> None:
    repo = SupplyChainRepository(db_session)
    plan = generate_procurement_plan(
        facilities=repo.list_facilities(),
        medicines=repo.list_medicines(),
        batches=repo.list_batches(),
        consumption_records=repo.list_consumption_records(),
        policies=repo.list_policies(),
        existing_transfers=repo.list_transfer_proposals(),
        only_actionable=True,
    )
    assert len(plan) >= 5
    urgencies = {p.urgency for p in plan}
    assert "URGENT" in urgencies
    assert all(p.currency == "INR" and p.recommended_order_qty > 0 for p in plan)
