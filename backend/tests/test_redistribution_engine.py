"""Phase 2 tests: Smart Resource Redistribution Engine (constraints & read-only guarantee)."""

from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.analytics.redistribution import generate_redistribution_recommendations
from app.models.entities import (
    ConsumptionRecord,
    Facility,
    FacilityMedicinePolicy,
    FacilityType,
    InventoryBatch,
    Medicine,
    TransferProposal,
    TransferStatus,
)
from app.repositories.supply_chain_repo import SupplyChainRepository


def _build_pair_network(
    *,
    ref: date,
    donor_qty: int = 500,
    donor_reserved: int = 0,
    donor_adc: int = 10,
    donor_safety_days: int = 10,
    donor_expiry_days: int = 90,
    recipient_qty: int = 20,
    recipient_adc: int = 20,
    requires_cold_chain: bool = False,
    recipient_cold_chain: bool = True,
    donor_lat: float = 19.0760,
    donor_lon: float = 72.8777,
    dest_lat: float = 19.6967,
    dest_lon: float = 72.7699,
):
    donor = Facility(
        id=1,
        code="SIM-FAC-01",
        name="Donor Hub (Simulated)",
        facility_type=FacilityType.REGIONAL_DEPOT.value,
        region="Mumbai",
        district="Mumbai",
        latitude=donor_lat,
        longitude=donor_lon,
        cold_chain_capable=True,
        default_safety_stock_days=donor_safety_days,
        is_simulated=True,
    )
    recipient = Facility(
        id=2,
        code="SIM-FAC-05",
        name="Recipient PHC (Simulated)",
        facility_type=FacilityType.PHC.value,
        region="Konkan",
        district="Palghar",
        latitude=dest_lat,
        longitude=dest_lon,
        cold_chain_capable=recipient_cold_chain,
        default_safety_stock_days=7,
        is_simulated=True,
    )
    med = Medicine(
        id=1,
        sku="SIM-MED-01",
        name="Test Medicine",
        generic_name="Test Generic",
        category="Essential",
        unit="vials",
        is_essential=True,
        requires_cold_chain=requires_cold_chain,
        unit_cost=Decimal("50.00"),
        currency="INR",
        default_lead_time_days=7,
        min_order_qty=50,
        is_simulated=True,
    )
    batches = [
        InventoryBatch(
            id=1,
            facility_id=1,
            medicine_id=1,
            batch_number="SIM-DONOR-01",
            quantity_on_hand=donor_qty,
            reserved_qty=donor_reserved,
            expiry_date=ref + timedelta(days=donor_expiry_days),
            received_date=ref - timedelta(days=30),
            unit_cost=Decimal("50.00"),
            currency="INR",
            is_simulated=True,
        ),
        InventoryBatch(
            id=2,
            facility_id=2,
            medicine_id=1,
            batch_number="SIM-RECIP-01",
            quantity_on_hand=recipient_qty,
            reserved_qty=0,
            expiry_date=ref + timedelta(days=90),
            received_date=ref - timedelta(days=30),
            unit_cost=Decimal("50.00"),
            currency="INR",
            is_simulated=True,
        ),
    ]
    policies = [
        FacilityMedicinePolicy(
            facility_id=1, medicine_id=1, lead_time_days=5, safety_stock_days=donor_safety_days, target_coverage_days=30
        ),
        FacilityMedicinePolicy(
            facility_id=2, medicine_id=1, lead_time_days=7, safety_stock_days=7, target_coverage_days=30
        ),
    ]
    consumption = []
    for offset in range(1, 31):
        c_date = ref - timedelta(days=offset)
        consumption.append(
            ConsumptionRecord(facility_id=1, medicine_id=1, consumption_date=c_date, units_consumed=donor_adc)
        )
        consumption.append(
            ConsumptionRecord(facility_id=2, medicine_id=1, consumption_date=c_date, units_consumed=recipient_adc)
        )

    return [donor, recipient], [med], batches, consumption, policies


def test_redistribution_respects_safety_stock_and_exact_feasible_qty() -> None:
    ref = date(2026, 12, 6)
    # Donor: 500 on hand - 50 reserved = 450 available; safety stock = 10 * 10 = 100 -> surplus = 350
    # Recipient: 20 on hand, ADC = 20, target 30d = 600 -> shortfall = 580
    # Feasible = min(350, 580) = 350 -> donor remaining after = 100 (exactly safety stock!)
    facilities, meds, batches, consumption, policies = _build_pair_network(
        ref=ref,
        donor_qty=500,
        donor_reserved=50,
        donor_adc=10,
        donor_safety_days=10,
        recipient_qty=20,
        recipient_adc=20,
    )

    recs = generate_redistribution_recommendations(
        facilities=facilities,
        medicines=meds,
        batches=batches,
        consumption_records=consumption,
        policies=policies,
        reference_date=ref,
    )

    assert len(recs) == 1
    rec = recs[0]
    assert rec.feasible_qty == 350
    assert rec.donor_available_before == 450
    assert rec.donor_safety_stock == 100
    assert rec.donor_remaining_after == 100
    assert rec.recipient_shortfall == 580
    assert rec.constraints_verified["donor_safety_stock_preserved"] is True
    assert rec.estimated_transfer_value == Decimal("17500.00")
    assert rec.currency == "INR"
    assert set(rec.score_breakdown.keys()) == {
        "urgency_points",
        "expiry_rescue_points",
        "shortfall_coverage_points",
        "transit_efficiency_points",
    }

    # Verify read-only guarantee: batch quantities untouched
    assert batches[0].quantity_on_hand == 500
    assert batches[0].reserved_qty == 50
    assert batches[1].quantity_on_hand == 20


def test_redistribution_blocks_donor_below_safety_stock() -> None:
    ref = date(2026, 12, 6)
    # Donor has 100 available == 100 safety stock -> 0 surplus
    facilities, meds, batches, consumption, policies = _build_pair_network(
        ref=ref, donor_qty=100, donor_adc=10, donor_safety_days=10
    )
    recs = generate_redistribution_recommendations(
        facilities=facilities,
        medicines=meds,
        batches=batches,
        consumption_records=consumption,
        policies=policies,
        reference_date=ref,
    )
    assert recs == []


def test_redistribution_enforces_cold_chain_expiry_and_transit_constraints() -> None:
    ref = date(2026, 12, 6)

    # 1. Cold-chain mismatch blocked
    facilities, meds, batches, consumption, policies = _build_pair_network(
        ref=ref, requires_cold_chain=True, recipient_cold_chain=False
    )
    assert (
        generate_redistribution_recommendations(
            facilities=facilities,
            medicines=meds,
            batches=batches,
            consumption_records=consumption,
            policies=policies,
            reference_date=ref,
        )
        == []
    )

    # 2. Insufficient destination shelf life (10d expiry < 1d transit + 14d min shelf life)
    facilities, meds, batches, consumption, policies = _build_pair_network(
        ref=ref, donor_expiry_days=10
    )
    assert (
        generate_redistribution_recommendations(
            facilities=facilities,
            medicines=meds,
            batches=batches,
            consumption_records=consumption,
            policies=policies,
            reference_date=ref,
        )
        == []
    )

    # 3. Distance exceeds max_transit_hours (Mumbai to Gadchiroli ~750km > 2h cap)
    facilities, meds, batches, consumption, policies = _build_pair_network(
        ref=ref, dest_lat=20.1809, dest_lon=80.0015
    )
    assert (
        generate_redistribution_recommendations(
            facilities=facilities,
            medicines=meds,
            batches=batches,
            consumption_records=consumption,
            policies=policies,
            reference_date=ref,
            max_transit_hours=6.0,
        )
        == []
    )


def test_redistribution_accounts_for_approved_inbound_transfers() -> None:
    ref = date(2026, 12, 6)
    facilities, meds, batches, consumption, policies = _build_pair_network(
        ref=ref, recipient_qty=20, recipient_adc=20
    )
    existing = [
        TransferProposal(
            id=1,
            proposal_code="SIM-TRF-0099",
            source_facility_id=1,
            destination_facility_id=2,
            medicine_id=1,
            source_batch_id=1,
            proposed_qty=580,
            status=TransferStatus.APPROVED.value,
            created_by="Tester",
        )
    ]
    recs = generate_redistribution_recommendations(
        facilities=facilities,
        medicines=meds,
        batches=batches,
        consumption_records=consumption,
        policies=policies,
        existing_transfers=existing,
        reference_date=ref,
    )
    assert recs == []


def test_seeded_redistribution_does_not_mutate_db_inventory(db_session: Session) -> None:
    repo = SupplyChainRepository(db_session)
    batches = repo.list_batches()
    snapshot_before = [(b.id, b.quantity_on_hand, b.reserved_qty) for b in batches]

    recs = generate_redistribution_recommendations(
        facilities=repo.list_facilities(),
        medicines=repo.list_medicines(),
        batches=batches,
        consumption_records=repo.list_consumption_records(),
        policies=repo.list_policies(),
        existing_transfers=repo.list_transfer_proposals(),
    )

    snapshot_after = [(b.id, b.quantity_on_hand, b.reserved_qty) for b in repo.list_batches()]
    assert snapshot_before == snapshot_after
    assert len(recs) >= 3
    assert all(r.constraints_verified["donor_safety_stock_preserved"] for r in recs)
    assert all(r.constraints_verified["cold_chain_compatible"] for r in recs)
