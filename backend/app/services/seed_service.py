"""Deterministic, idempotent simulated healthcare supply-chain seed generator.

All data generated here is explicitly marked simulated (`is_simulated=True`)
with zero real patient data and consistent INR costing.
"""

from datetime import date, timedelta
from decimal import Decimal
import logging

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import (
    AuditLog,
    ConsumptionRecord,
    Facility,
    FacilityMedicinePolicy,
    FacilityType,
    InventoryBatch,
    Medicine,
    TransferProposal,
    TransferStatus,
)

logger = logging.getLogger(__name__)

CURRENCY = "INR"

SIMULATED_FACILITIES = [
    {
        "code": "SIM-FAC-01",
        "name": "Mumbai Central Medical Depot (Simulated)",
        "facility_type": FacilityType.REGIONAL_DEPOT.value,
        "region": "Mumbai Metropolitan",
        "district": "Mumbai City",
        "latitude": 19.0760,
        "longitude": 72.8777,
        "cold_chain_capable": True,
        "default_safety_stock_days": 10,
    },
    {
        "code": "SIM-FAC-02",
        "name": "Pune District General Hospital (Simulated)",
        "facility_type": FacilityType.DISTRICT_HOSPITAL.value,
        "region": "Pune Division",
        "district": "Pune",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "cold_chain_capable": True,
        "default_safety_stock_days": 8,
    },
    {
        "code": "SIM-FAC-03",
        "name": "Thane Tertiary Care Hospital (Simulated)",
        "facility_type": FacilityType.TERTIARY_HOSPITAL.value,
        "region": "Mumbai Metropolitan",
        "district": "Thane",
        "latitude": 19.2183,
        "longitude": 72.9781,
        "cold_chain_capable": True,
        "default_safety_stock_days": 7,
    },
    {
        "code": "SIM-FAC-04",
        "name": "Nashik Regional Supply Hub (Simulated)",
        "facility_type": FacilityType.REGIONAL_DEPOT.value,
        "region": "North Maharashtra",
        "district": "Nashik",
        "latitude": 19.9975,
        "longitude": 73.7898,
        "cold_chain_capable": True,
        "default_safety_stock_days": 10,
    },
    {
        "code": "SIM-FAC-05",
        "name": "Palghar Rural PHC (Simulated)",
        "facility_type": FacilityType.PHC.value,
        "region": "Konkan",
        "district": "Palghar",
        "latitude": 19.6967,
        "longitude": 72.7699,
        "cold_chain_capable": False,
        "default_safety_stock_days": 7,
    },
    {
        "code": "SIM-FAC-06",
        "name": "Raigad Coastal Sub-District Hospital (Simulated)",
        "facility_type": FacilityType.DISTRICT_HOSPITAL.value,
        "region": "Konkan",
        "district": "Raigad",
        "latitude": 18.5158,
        "longitude": 73.1822,
        "cold_chain_capable": True,
        "default_safety_stock_days": 7,
    },
    {
        "code": "SIM-FAC-07",
        "name": "Ratnagiri Primary Health Centre (Simulated)",
        "facility_type": FacilityType.PHC.value,
        "region": "Konkan",
        "district": "Ratnagiri",
        "latitude": 16.9902,
        "longitude": 73.3120,
        "cold_chain_capable": False,
        "default_safety_stock_days": 8,
    },
    {
        "code": "SIM-FAC-08",
        "name": "Kolhapur Civil Hospital (Simulated)",
        "facility_type": FacilityType.TERTIARY_HOSPITAL.value,
        "region": "Pune Division",
        "district": "Kolhapur",
        "latitude": 16.7050,
        "longitude": 74.2433,
        "cold_chain_capable": True,
        "default_safety_stock_days": 7,
    },
    {
        "code": "SIM-FAC-09",
        "name": "Satara Community Health Centre (Simulated)",
        "facility_type": FacilityType.PHC.value,
        "region": "Pune Division",
        "district": "Satara",
        "latitude": 17.6805,
        "longitude": 74.0183,
        "cold_chain_capable": True,
        "default_safety_stock_days": 7,
    },
    {
        "code": "SIM-FAC-10",
        "name": "Aurangabad Medical College Hospital (Simulated)",
        "facility_type": FacilityType.TERTIARY_HOSPITAL.value,
        "region": "Marathwada",
        "district": "Chhatrapati Sambhajinagar",
        "latitude": 19.8762,
        "longitude": 75.3433,
        "cold_chain_capable": True,
        "default_safety_stock_days": 8,
    },
    {
        "code": "SIM-FAC-11",
        "name": "Solapur District Hospital (Simulated)",
        "facility_type": FacilityType.DISTRICT_HOSPITAL.value,
        "region": "Pune Division",
        "district": "Solapur",
        "latitude": 17.6599,
        "longitude": 75.9064,
        "cold_chain_capable": True,
        "default_safety_stock_days": 7,
    },
    {
        "code": "SIM-FAC-12",
        "name": "Gadchiroli Tribal PHC (Simulated)",
        "facility_type": FacilityType.PHC.value,
        "region": "Vidarbha",
        "district": "Gadchiroli",
        "latitude": 20.1809,
        "longitude": 80.0015,
        "cold_chain_capable": False,
        "default_safety_stock_days": 10,
    },
]

SIMULATED_MEDICINES = [
    ("SIM-MED-01", "Ceftriaxone 1g Injection", "Ceftriaxone Sodium", "Antibiotics", "vials", False, "68.00", 7, 100),
    ("SIM-MED-02", "Amoxicillin 500mg Capsules", "Amoxicillin", "Antibiotics", "capsules", False, "4.50", 5, 500),
    ("SIM-MED-03", "Oxytocin 10 IU/mL", "Oxytocin", "Maternal Health", "ampoules", True, "24.00", 6, 100),
    ("SIM-MED-04", "Insulin Glargine 100 IU/mL", "Insulin Glargine", "Chronic Care", "vials", True, "420.00", 10, 40),
    ("SIM-MED-05", "Epinephrine 1mg/mL", "Adrenaline Bitartrate", "Emergency", "ampoules", False, "18.00", 5, 100),
    ("SIM-MED-06", "Oral Rehydration Salts (ORS)", "Sodium/Glucose Electrolytes", "Hydration", "sachets", False, "12.00", 4, 400),
    ("SIM-MED-07", "Paracetamol 1g/100mL IV", "Paracetamol", "Analgesic", "bottles", False, "45.00", 5, 150),
    ("SIM-MED-08", "Ringer's Lactate 500mL", "Compound Sodium Lactate", "IV Fluids", "bags", False, "52.00", 6, 200),
    ("SIM-MED-09", "Magnesium Sulfate 50%", "Magnesium Sulfate", "Maternal Health", "ampoules", False, "22.00", 7, 100),
    ("SIM-MED-10", "Salbutamol 100mcg Inhaler", "Salbutamol Sulfate", "Respiratory", "inhalers", False, "115.00", 8, 60),
    ("SIM-MED-11", "Metformin 500mg Tablets", "Metformin HCl", "Chronic Care", "tablets", False, "2.20", 5, 1000),
    ("SIM-MED-12", "Amlodipine 5mg Tablets", "Amlodipine Besylate", "Cardiovascular", "tablets", False, "2.80", 5, 800),
    ("SIM-MED-13", "Artesunate 60mg Injection", "Artesunate", "Antimalarial", "vials", False, "145.00", 9, 80),
    ("SIM-MED-14", "Tranexamic Acid 500mg/5mL", "Tranexamic Acid", "Emergency", "ampoules", False, "58.00", 7, 80),
    ("SIM-MED-15", "Azithromycin 500mg Tablets", "Azithromycin", "Antibiotics", "tablets", False, "14.00", 6, 300),
    ("SIM-MED-16", "Tetanus Toxoid Vaccine", "Tetanus Toxoid", "Immunization", "vials", True, "38.00", 12, 80),
    ("SIM-MED-17", "Heparin Sodium 5000 IU/mL", "Heparin Sodium", "Anticoagulant", "vials", False, "165.00", 10, 50),
    ("SIM-MED-18", "Dextrose 5% 500mL", "Dextrose Anhydrous", "IV Fluids", "bags", False, "48.00", 5, 200),
]

# Curated facility-medicine allocations:
# (fac_code, med_sku, daily_demand, lead_time_days, batches: [(qty, days_to_expiry, reserved)])
CURATED_SCENARIOS: list[tuple[str, str, int, int, list[tuple[int, int, int]]]] = [
    # --- Scenario A: Last-mile Ceftriaxone shortage at Palghar & Ratnagiri; Mumbai Depot surplus + Raigad near-expiry ---
    ("SIM-FAC-01", "SIM-MED-01", 30, 5, [(900, 180, 0), (450, 320, 0)]),
    ("SIM-FAC-05", "SIM-MED-01", 18, 7, [(36, 110, 0)]),  # 2 days left -> CRITICAL
    ("SIM-FAC-07", "SIM-MED-01", 14, 8, [(55, 95, 0)]),   # ~3.9 days left -> CRITICAL
    ("SIM-FAC-06", "SIM-MED-01", 10, 6, [(320, 22, 0), (140, 210, 0)]),  # 320 units expiring in 22d (> local consumption)
    ("SIM-FAC-03", "SIM-MED-01", 40, 6, [(240, 140, 0)]),  # 6 days -> HIGH

    # --- Scenario B: Oxytocin (Cold Chain) critical at Satara CHC; Pune & Kolhapur surplus ---
    ("SIM-FAC-01", "SIM-MED-03", 20, 6, [(650, 150, 50)]),  # 50 reserved for sample approved transfer
    ("SIM-FAC-02", "SIM-MED-03", 16, 5, [(420, 90, 0)]),
    ("SIM-FAC-09", "SIM-MED-03", 12, 7, [(24, 75, 0)]),    # 2 days -> CRITICAL
    ("SIM-FAC-08", "SIM-MED-03", 15, 6, [(260, 25, 0)]),   # Near expiry surplus

    # --- Scenario C: Insulin Glargine (Cold Chain) high cost & lead time ---
    ("SIM-FAC-04", "SIM-MED-04", 8, 9, [(240, 200, 0)]),
    ("SIM-FAC-10", "SIM-MED-04", 18, 10, [(95, 130, 0)]),  # ~5.3 days (< 10d lead time) -> CRITICAL
    ("SIM-FAC-11", "SIM-MED-04", 6, 8, [(190, 28, 0)]),    # Expiring in 28d -> wastage risk

    # --- Scenario D: Artesunate at Gadchiroli Tribal PHC (malaria belt) ---
    ("SIM-FAC-04", "SIM-MED-13", 6, 8, [(320, 240, 0)]),
    ("SIM-FAC-12", "SIM-MED-13", 12, 11, [(30, 120, 0)]),  # 2.5 days -> CRITICAL
    ("SIM-FAC-10", "SIM-MED-13", 10, 9, [(85, 160, 0)]),   # 8.5 days -> HIGH

    # --- Scenario E: ORS & Ringer's Lactate high-volume essentials ---
    ("SIM-FAC-01", "SIM-MED-06", 120, 4, [(3600, 280, 0)]),
    ("SIM-FAC-05", "SIM-MED-06", 75, 6, [(150, 160, 0)]),   # 2 days -> CRITICAL
    ("SIM-FAC-12", "SIM-MED-08", 45, 9, [(90, 190, 0)]),    # 2 days -> CRITICAL
    ("SIM-FAC-02", "SIM-MED-08", 50, 5, [(1400, 220, 0)]),
    ("SIM-FAC-06", "SIM-MED-08", 35, 6, [(40, -4, 0), (310, 145, 0)]),  # 40 EXPIRED units!

    # --- Scenario F: Epinephrine, Paracetamol IV, Amoxicillin ---
    ("SIM-FAC-05", "SIM-MED-05", 15, 6, [(0, 90, 0)]),     # Stockout (0 on hand) -> CRITICAL
    ("SIM-FAC-04", "SIM-MED-05", 10, 5, [(380, 190, 0)]),
    ("SIM-FAC-03", "SIM-MED-07", 55, 5, [(330, 120, 0)]),  # 6 days vs 5d LT -> MODERATE
    ("SIM-FAC-08", "SIM-MED-02", 180, 5, [(4200, 19, 0), (3000, 260, 0)]),  # Expiry risk on 4200 caps

    # --- Scenario G: Network-wide procurement candidates (low everywhere) ---
    ("SIM-FAC-03", "SIM-MED-17", 14, 10, [(56, 150, 0)]),   # 4 days vs 10d LT -> URGENT procurement
    ("SIM-FAC-10", "SIM-MED-15", 60, 7, [(360, 180, 0)]),   # 6 days vs 7d LT -> URGENT procurement
    ("SIM-FAC-02", "SIM-MED-16", 20, 12, [(180, 160, 0)]),  # 9 days vs 12d LT -> URGENT procurement
    ("SIM-FAC-01", "SIM-MED-11", 300, 5, [(9000, 300, 0)]),
    ("SIM-FAC-07", "SIM-MED-14", 8, 7, [(48, 130, 0)]),     # 6 days vs 7d LT -> HIGH
    ("SIM-FAC-09", "SIM-MED-10", 10, 8, [(90, 210, 0)]),    # 9 days -> MODERATE
    ("SIM-FAC-11", "SIM-MED-12", 160, 5, [(3800, 240, 0)]),
    ("SIM-FAC-02", "SIM-MED-09", 18, 6, [(260, 175, 0)]),
    ("SIM-FAC-08", "SIM-MED-18", 65, 5, [(980, 200, 0)]),
]


def _deterministic_daily_consumption(base_adc: int, day_offset: int, fac_index: int, med_index: int) -> int:
    """Compute realistic deterministic daily usage without random numbers."""
    # Gentle weekly cycle + deterministic slight upward trend in last 7 days for stressed items
    cycle = ((day_offset + fac_index * 3 + med_index) % 5) - 2
    trend_boost = 2 if (day_offset < 7 and (fac_index + med_index) % 3 == 0) else 0
    return max(1, base_adc + cycle + trend_boost)


def seed_database_if_empty(db: Session, reference_date: date | None = None) -> bool:
    """Populate simulated healthcare supply-chain dataset if database is empty.

    Returns True if seed data was inserted, False if data already existed.
    """
    existing_facilities = db.scalar(select(func.count()).select_from(Facility)) or 0
    if existing_facilities > 0:
        logger.info("Database already contains %d facilities; skipping seed.", existing_facilities)
        return False

    ref_date = reference_date or date.today()
    logger.info("Seeding simulated SROTIVA dataset (reference_date=%s)...", ref_date)

    facility_map: dict[str, Facility] = {}
    for item in SIMULATED_FACILITIES:
        facility = Facility(**item, is_simulated=True)
        db.add(facility)
        facility_map[item["code"]] = facility

    medicine_map: dict[str, Medicine] = {}
    for sku, name, generic, category, unit, cold_chain, cost_str, lt_days, moq in SIMULATED_MEDICINES:
        medicine = Medicine(
            sku=sku,
            name=name,
            generic_name=generic,
            category=category,
            unit=unit,
            is_essential=True,
            requires_cold_chain=cold_chain,
            unit_cost=Decimal(cost_str),
            currency=CURRENCY,
            default_lead_time_days=lt_days,
            min_order_qty=moq,
            is_simulated=True,
        )
        db.add(medicine)
        medicine_map[sku] = medicine

    db.flush()

    batch_counter = 1
    reserved_oxytocin_batch: InventoryBatch | None = None

    for idx, (fac_code, med_sku, base_adc, lead_time_days, batches_spec) in enumerate(CURATED_SCENARIOS):
        fac = facility_map[fac_code]
        med = medicine_map[med_sku]

        policy = FacilityMedicinePolicy(
            facility_id=fac.id,
            medicine_id=med.id,
            lead_time_days=lead_time_days,
            safety_stock_days=fac.default_safety_stock_days,
            target_coverage_days=30,
            is_simulated=True,
        )
        db.add(policy)

        for qty_on_hand, days_to_expiry, reserved_qty in batches_spec:
            batch = InventoryBatch(
                facility_id=fac.id,
                medicine_id=med.id,
                batch_number=f"SIM-BCH-{batch_counter:04d}",
                quantity_on_hand=qty_on_hand,
                reserved_qty=reserved_qty,
                expiry_date=ref_date + timedelta(days=days_to_expiry),
                received_date=ref_date - timedelta(days=45),
                unit_cost=med.unit_cost,
                currency=CURRENCY,
                is_simulated=True,
            )
            db.add(batch)
            if fac_code == "SIM-FAC-01" and med_sku == "SIM-MED-03" and reserved_qty > 0:
                reserved_oxytocin_batch = batch
            batch_counter += 1

        # 30 days of deterministic historical consumption (ref_date - 30 .. ref_date - 1)
        for day_offset in range(1, 31):
            c_date = ref_date - timedelta(days=day_offset)
            units = _deterministic_daily_consumption(base_adc, day_offset, fac.id, med.id)
            db.add(
                ConsumptionRecord(
                    facility_id=fac.id,
                    medicine_id=med.id,
                    consumption_date=c_date,
                    units_consumed=units,
                    is_simulated=True,
                )
            )

    db.flush()

    # Sample transfer proposals illustrating strict workflow separation:
    # 1) PROPOSED: does NOT reserve or modify stock
    ceftriaxone_raigad_batch = db.scalar(
        select(InventoryBatch)
        .where(
            InventoryBatch.facility_id == facility_map["SIM-FAC-06"].id,
            InventoryBatch.medicine_id == medicine_map["SIM-MED-01"].id,
        )
        .order_by(InventoryBatch.expiry_date)
    )
    if ceftriaxone_raigad_batch is not None:
        db.add(
            TransferProposal(
                proposal_code="SIM-TRF-0001",
                source_facility_id=facility_map["SIM-FAC-06"].id,
                destination_facility_id=facility_map["SIM-FAC-05"].id,
                medicine_id=medicine_map["SIM-MED-01"].id,
                source_batch_id=ceftriaxone_raigad_batch.id,
                proposed_qty=120,
                status=TransferStatus.PROPOSED.value,
                urgency_score=94.5,
                estimated_transit_hours=4.5,
                donor_safety_stock_snapshot=70,
                rationale_json={
                    "reason": "Simulated expiry rescue + last-mile stockout prevention",
                    "recipient_days_remaining": 2.0,
                    "donor_batch_days_to_expiry": 22,
                    "note": "PROPOSED only: no inventory reserved or moved.",
                },
                is_simulated=True,
                created_by="SROTIVA Recommendation Engine",
            )
        )

    # 2) APPROVED: reserves 50 ampoules on Mumbai Depot Oxytocin batch awaiting simulated dispatch
    if reserved_oxytocin_batch is not None:
        db.add(
            TransferProposal(
                proposal_code="SIM-TRF-0002",
                source_facility_id=facility_map["SIM-FAC-01"].id,
                destination_facility_id=facility_map["SIM-FAC-09"].id,
                medicine_id=medicine_map["SIM-MED-03"].id,
                source_batch_id=reserved_oxytocin_batch.id,
                proposed_qty=50,
                status=TransferStatus.APPROVED.value,
                urgency_score=91.0,
                estimated_transit_hours=5.0,
                donor_safety_stock_snapshot=200,
                rationale_json={
                    "reason": "Simulated cold-chain maternal medicine replenishment",
                    "note": "APPROVED: 50 units reserved on source batch; awaiting simulated dispatch.",
                },
                is_simulated=True,
                created_by="SROTIVA Recommendation Engine",
                reviewed_by="Dr. Ananya Kulkarni (Simulated Pharmacist)",
                decision_note="Approved after verifying Mumbai Depot cold-chain safety buffer.",
            )
        )

    db.add(
        AuditLog(
            actor_name="System Seeder",
            actor_role="SYSTEM",
            action_type="SIMULATED_DATASET_INITIALIZED",
            entity_type="NETWORK",
            entity_id="SIM-NET-01",
            summary="Initialized simulated healthcare supply-chain dataset (12 facilities, 18 medicines, INR currency).",
            details_json={
                "facilities_count": len(SIMULATED_FACILITIES),
                "medicines_count": len(SIMULATED_MEDICINES),
                "currency": CURRENCY,
                "is_simulated": True,
            },
            is_simulated=True,
        )
    )

    db.commit()
    logger.info("Simulated dataset seeded successfully.")
    return True
