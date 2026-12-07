"""Module 3: Deterministic Smart Resource Redistribution Engine.

Read-only recommendation engine: generating recommendations never modifies
database state or inventory quantities.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
import math
from typing import Any

from app.analytics.common import (
    group_batches_by_pair,
    index_policies,
    resolve_policy_params,
    resolve_reference_date,
    summarize_inbound_transfers,
)
from app.analytics.expiry import BatchExpiryAssessment, analyze_network_expiry
from app.analytics.forecasting import DemandForecaster
from app.analytics.stockout import StockoutPrediction, analyze_network_stockouts
from app.models.entities import (
    ConsumptionRecord,
    Facility,
    FacilityMedicinePolicy,
    InventoryBatch,
    Medicine,
    TransferProposal,
)

EARTH_RADIUS_KM = 6371.0
AVG_ROAD_SPEED_KMH = 40.0
HANDLING_OVERHEAD_HOURS = 1.0


@dataclass(frozen=True)
class RedistributionRecommendation:
    """Explainable, constraint-validated simulated transfer recommendation."""

    source_facility_id: int
    source_facility_code: str
    source_facility_name: str
    destination_facility_id: int
    destination_facility_code: str
    destination_facility_name: str
    medicine_id: int
    medicine_sku: str
    medicine_name: str
    unit: str
    source_batch_id: int
    source_batch_number: str
    source_batch_expiry_date: date
    source_batch_days_to_expiry: int
    feasible_qty: int
    donor_available_before: int
    donor_safety_stock: int
    donor_remaining_after: int
    recipient_usable_before: int
    recipient_pending_inbound: int
    recipient_shortfall: int
    recipient_days_remaining_before: float
    recipient_risk_level: str
    distance_km: float
    estimated_transit_hours: float
    estimated_transfer_value: Decimal
    currency: str
    priority_score: float
    score_breakdown: dict[str, float]
    rationale: str
    constraints_verified: dict[str, Any] = field(default_factory=dict)
    is_simulated: bool = True


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two coordinates."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return 2.0 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def estimate_transit_hours(distance_km: float) -> float:
    """Deterministic road transit + dispatch handling time estimate."""
    if distance_km <= 0.0:
        return round(HANDLING_OVERHEAD_HOURS, 2)
    return round(max(1.5, distance_km / AVG_ROAD_SPEED_KMH + HANDLING_OVERHEAD_HOURS), 2)


def _compute_priority_score(
    *,
    recipient_risk_level: str,
    recipient_days_remaining: float,
    batch_wastage_units: int,
    batch_days_to_expiry: int,
    feasible_qty: int,
    recipient_shortfall: int,
    estimated_transit_hours: float,
    max_transit_hours: float,
) -> tuple[float, dict[str, float]]:
    base_risk = 30.0 if recipient_risk_level == "CRITICAL" else 18.0
    depletion_bonus = 15.0 * max(0.0, 1.0 - min(recipient_days_remaining, 10.0) / 10.0)
    urgency_pts = round(base_risk + depletion_bonus, 2)

    if batch_wastage_units > 0:
        expiry_pts = 25.0
    elif batch_days_to_expiry <= 60:
        expiry_pts = 15.0
    else:
        expiry_pts = 5.0

    coverage_ratio = min(1.0, feasible_qty / max(1, recipient_shortfall))
    coverage_pts = round(15.0 * coverage_ratio, 2)

    transit_ratio = max(0.0, 1.0 - (estimated_transit_hours / max(1.0, max_transit_hours)))
    transit_pts = round(15.0 * transit_ratio, 2)

    total = round(urgency_pts + expiry_pts + coverage_pts + transit_pts, 2)
    return total, {
        "urgency_points": urgency_pts,
        "expiry_rescue_points": expiry_pts,
        "shortfall_coverage_points": coverage_pts,
        "transit_efficiency_points": transit_pts,
    }


def generate_redistribution_recommendations(
    *,
    facilities: list[Facility],
    medicines: list[Medicine],
    batches: list[InventoryBatch],
    consumption_records: list[ConsumptionRecord],
    policies: list[FacilityMedicinePolicy],
    existing_transfers: list[TransferProposal] | None = None,
    reference_date: date | None = None,
    forecaster: DemandForecaster | None = None,
    max_transit_hours: float = 18.0,
    min_dest_shelf_life_days: int = 14,
    min_transfer_qty: int = 5,
) -> list[RedistributionRecommendation]:
    """Match surplus facilities with shortage facilities without modifying inventory."""
    ref_date = resolve_reference_date(reference_date)
    fac_map = {f.id: f for f in facilities}
    med_map = {m.id: m for m in medicines}
    batch_map = group_batches_by_pair(batches)
    policy_map = index_policies(policies)
    inbound_map = summarize_inbound_transfers(existing_transfers or [])

    stockouts = analyze_network_stockouts(
        facilities=facilities,
        medicines=medicines,
        batches=batches,
        consumption_records=consumption_records,
        policies=policies,
        reference_date=ref_date,
        forecaster=forecaster,
    )
    expiry_items = analyze_network_expiry(
        facilities=facilities,
        medicines=medicines,
        batches=batches,
        consumption_records=consumption_records,
        reference_date=ref_date,
        forecaster=forecaster,
    )

    stockout_map: dict[tuple[int, int], StockoutPrediction] = {
        (s.facility_id, s.medicine_id): s for s in stockouts
    }
    expiry_by_batch: dict[int, BatchExpiryAssessment] = {e.batch_id: e for e in expiry_items}

    # Build virtual donor surplus pools (read-only accounting across candidate matches)
    donor_safety_stock: dict[tuple[int, int], int] = {}
    donor_surplus_remaining: dict[tuple[int, int], int] = {}
    batch_available_remaining: dict[int, int] = {}

    for (fac_id, med_id), pair_batches in batch_map.items():
        fac = fac_map.get(fac_id)
        med = med_map.get(med_id)
        if fac is None or med is None:
            continue
        if med.requires_cold_chain and not fac.cold_chain_capable:
            continue

        stock_info = stockout_map.get((fac_id, med_id))
        adc = stock_info.avg_daily_consumption if stock_info else 0.0
        _, safety_days, _ = resolve_policy_params(fac, med, policy_map.get((fac_id, med_id)))
        safety_units = math.ceil(adc * safety_days)

        active_batches = [b for b in pair_batches if b.expiry_date > ref_date and b.available_qty > 0]
        total_avail = sum(b.available_qty for b in active_batches)
        surplus = max(0, total_avail - safety_units)

        if surplus > 0:
            donor_safety_stock[(fac_id, med_id)] = safety_units
            donor_surplus_remaining[(fac_id, med_id)] = surplus
            for b in active_batches:
                batch_available_remaining[b.id] = b.available_qty

    # Identify recipients needing urgent/high replenishment
    recipients = [
        s
        for s in stockouts
        if s.risk_level in {"CRITICAL", "HIGH"} and s.has_active_demand
    ]

    recommendations: list[RedistributionRecommendation] = []

    for rec in recipients:
        dest_fac = fac_map[rec.facility_id]
        med = med_map[rec.medicine_id]

        if med.requires_cold_chain and not dest_fac.cold_chain_capable:
            continue

        pending_inbound = inbound_map.get((rec.facility_id, rec.medicine_id), 0)
        target_stock = math.ceil(rec.avg_daily_consumption * rec.target_coverage_days)
        initial_shortfall = max(0, target_stock - (rec.usable_stock + pending_inbound))
        shortfall_remaining = initial_shortfall

        if shortfall_remaining <= 0:
            continue

        # Evaluate all candidate donor batches for this medicine
        candidates: list[tuple[float, Facility, InventoryBatch, float, float, int]] = []
        for (donor_id, med_id), surplus_left in donor_surplus_remaining.items():
            if med_id != rec.medicine_id or donor_id == rec.facility_id or surplus_left <= 0:
                continue

            donor_fac = fac_map[donor_id]
            dist_km = round(
                haversine_km(
                    donor_fac.latitude,
                    donor_fac.longitude,
                    dest_fac.latitude,
                    dest_fac.longitude,
                ),
                2,
            )
            transit_hrs = estimate_transit_hours(dist_km)
            if transit_hrs > max_transit_hours:
                continue

            transit_days = math.ceil(transit_hrs / 24.0)
            min_required_expiry_days = transit_days + min_dest_shelf_life_days

            for batch in batch_map.get((donor_id, med_id), []):
                batch_left = batch_available_remaining.get(batch.id, 0)
                days_to_exp = (batch.expiry_date - ref_date).days
                if batch_left <= 0 or days_to_exp < min_required_expiry_days:
                    continue

                probe_qty = min(surplus_left, batch_left, shortfall_remaining)
                if probe_qty < min(min_transfer_qty, shortfall_remaining):
                    continue

                exp_assess = expiry_by_batch.get(batch.id)
                wastage = exp_assess.projected_wastage_units if exp_assess else 0
                score, _ = _compute_priority_score(
                    recipient_risk_level=rec.risk_level,
                    recipient_days_remaining=rec.days_remaining or 0.0,
                    batch_wastage_units=wastage,
                    batch_days_to_expiry=days_to_exp,
                    feasible_qty=probe_qty,
                    recipient_shortfall=initial_shortfall,
                    estimated_transit_hours=transit_hrs,
                    max_transit_hours=max_transit_hours,
                )
                candidates.append((score, donor_fac, batch, dist_km, transit_hrs, days_to_exp))

        # Select highest-scoring feasible matches until shortfall is satisfied
        candidates.sort(key=lambda c: (-c[0], c[5], c[4], c[1].code, c[2].batch_number))

        for _, donor_fac, batch, dist_km, transit_hrs, days_to_exp in candidates:
            if shortfall_remaining <= 0:
                break

            donor_key = (donor_fac.id, med.id)
            surplus_left = donor_surplus_remaining.get(donor_key, 0)
            batch_left = batch_available_remaining.get(batch.id, 0)
            feasible_qty = min(surplus_left, batch_left, shortfall_remaining)

            if feasible_qty <= 0 or feasible_qty < min(min_transfer_qty, shortfall_remaining):
                continue

            donor_stock_info = stockout_map.get(donor_key)
            donor_avail_before = donor_stock_info.usable_stock if donor_stock_info else batch_left
            safety_units = donor_safety_stock[donor_key]
            exp_assess = expiry_by_batch.get(batch.id)
            wastage = exp_assess.projected_wastage_units if exp_assess else 0

            score, breakdown = _compute_priority_score(
                recipient_risk_level=rec.risk_level,
                recipient_days_remaining=rec.days_remaining or 0.0,
                batch_wastage_units=wastage,
                batch_days_to_expiry=days_to_exp,
                feasible_qty=feasible_qty,
                recipient_shortfall=initial_shortfall,
                estimated_transit_hours=transit_hrs,
                max_transit_hours=max_transit_hours,
            )

            donor_after = donor_avail_before - feasible_qty
            # Update virtual allocations (read-only; database untouched)
            donor_surplus_remaining[donor_key] = surplus_left - feasible_qty
            batch_available_remaining[batch.id] = batch_left - feasible_qty
            shortfall_remaining -= feasible_qty

            value_inr = (Decimal(feasible_qty) * batch.unit_cost).quantize(Decimal("0.01"))
            rationale = (
                f"{dest_fac.name} has {rec.days_remaining:.1f}d of {med.name} remaining "
                f"({rec.risk_level} risk). {donor_fac.name} holds {donor_avail_before} available "
                f"{med.unit} above its {safety_units}-unit safety stock; transferring {feasible_qty} "
                f"{med.unit} from batch {batch.batch_number} ({days_to_exp}d to expiry) preserves "
                f"donor safety stock ({donor_after} remaining) within {transit_hrs:.1f}h transit."
            )

            recommendations.append(
                RedistributionRecommendation(
                    source_facility_id=donor_fac.id,
                    source_facility_code=donor_fac.code,
                    source_facility_name=donor_fac.name,
                    destination_facility_id=dest_fac.id,
                    destination_facility_code=dest_fac.code,
                    destination_facility_name=dest_fac.name,
                    medicine_id=med.id,
                    medicine_sku=med.sku,
                    medicine_name=med.name,
                    unit=med.unit,
                    source_batch_id=batch.id,
                    source_batch_number=batch.batch_number,
                    source_batch_expiry_date=batch.expiry_date,
                    source_batch_days_to_expiry=days_to_exp,
                    feasible_qty=feasible_qty,
                    donor_available_before=donor_avail_before,
                    donor_safety_stock=safety_units,
                    donor_remaining_after=donor_after,
                    recipient_usable_before=rec.usable_stock,
                    recipient_pending_inbound=pending_inbound,
                    recipient_shortfall=initial_shortfall,
                    recipient_days_remaining_before=rec.days_remaining or 0.0,
                    recipient_risk_level=rec.risk_level,
                    distance_km=dist_km,
                    estimated_transit_hours=transit_hrs,
                    estimated_transfer_value=value_inr,
                    currency=batch.currency,
                    priority_score=score,
                    score_breakdown=breakdown,
                    rationale=rationale,
                    constraints_verified={
                        "donor_safety_stock_preserved": donor_after >= safety_units,
                        "cold_chain_compatible": (
                            (not med.requires_cold_chain)
                            or (donor_fac.cold_chain_capable and dest_fac.cold_chain_capable)
                        ),
                        "within_max_transit_hours": transit_hrs <= max_transit_hours,
                        "sufficient_destination_shelf_life": (
                            days_to_exp >= math.ceil(transit_hrs / 24.0) + min_dest_shelf_life_days
                        ),
                    },
                    is_simulated=True,
                )
            )

    recommendations.sort(
        key=lambda r: (
            -r.priority_score,
            r.recipient_days_remaining_before,
            r.estimated_transit_hours,
            r.source_facility_code,
        )
    )
    return recommendations
