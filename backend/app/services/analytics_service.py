"""Analytics orchestration service delegating strictly to Phase 2 deterministic engines."""

from collections import Counter
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.analytics import (
    BatchExpiryAssessment,
    MovingAverageForecaster,
    ProcurementPlanItem,
    RedistributionRecommendation,
    StockoutPrediction,
    analyze_network_expiry,
    analyze_network_stockouts,
    generate_procurement_plan,
    generate_redistribution_recommendations,
)
from app.core.config import get_settings
from app.models.entities import TransferStatus
from app.models.schemas import (
    BatchExpiryAssessmentSchema,
    DashboardOverviewResponse,
    RedistributionRecommendationSchema,
    StockoutPredictionSchema,
)
from app.repositories.supply_chain_repo import SupplyChainRepository

SIMULATION_NOTICE = (
    "Simulated healthcare supply-chain environment: all inventory, analytics, "
    "transfers, and procurement orders are for demonstration only."
)


class AnalyticsService:
    """Thin coordinator calling deterministic analytics engines without duplicating math."""

    def __init__(self, db: Session, reference_date: date | None = None) -> None:
        self.repo = SupplyChainRepository(db)
        self.reference_date = reference_date
        self.forecaster = MovingAverageForecaster(window_days=30)

    def _load_core_inputs(self):
        return (
            self.repo.list_facilities(),
            self.repo.list_medicines(),
            self.repo.list_batches(),
            self.repo.list_consumption_records(),
            self.repo.list_policies(),
        )

    def get_stockouts(
        self,
        *,
        facility_id: int | None = None,
        medicine_id: int | None = None,
        risk_level: str | None = None,
    ) -> list[StockoutPrediction]:
        facilities, medicines, batches, consumption, policies = self._load_core_inputs()
        items = analyze_network_stockouts(
            facilities=facilities,
            medicines=medicines,
            batches=batches,
            consumption_records=consumption,
            policies=policies,
            reference_date=self.reference_date,
            forecaster=self.forecaster,
        )
        return [
            item
            for item in items
            if (facility_id is None or item.facility_id == facility_id)
            and (medicine_id is None or item.medicine_id == medicine_id)
            and (risk_level is None or item.risk_level == risk_level.upper())
        ]

    def get_expiry_assessments(
        self,
        *,
        facility_id: int | None = None,
        medicine_id: int | None = None,
        expiry_status: str | None = None,
    ) -> list[BatchExpiryAssessment]:
        facilities, medicines, batches, consumption, _ = self._load_core_inputs()
        items = analyze_network_expiry(
            facilities=facilities,
            medicines=medicines,
            batches=batches,
            consumption_records=consumption,
            reference_date=self.reference_date,
            forecaster=self.forecaster,
        )
        return [
            item
            for item in items
            if (facility_id is None or item.facility_id == facility_id)
            and (medicine_id is None or item.medicine_id == medicine_id)
            and (expiry_status is None or item.expiry_status == expiry_status.upper())
        ]

    def get_redistributions(
        self,
        *,
        medicine_id: int | None = None,
        source_facility_id: int | None = None,
        destination_facility_id: int | None = None,
        max_transit_hours: float = 18.0,
    ) -> list[RedistributionRecommendation]:
        facilities, medicines, batches, consumption, policies = self._load_core_inputs()
        transfers = self.repo.list_transfer_proposals()
        items = generate_redistribution_recommendations(
            facilities=facilities,
            medicines=medicines,
            batches=batches,
            consumption_records=consumption,
            policies=policies,
            existing_transfers=transfers,
            reference_date=self.reference_date,
            forecaster=self.forecaster,
            max_transit_hours=max_transit_hours,
        )
        return [
            item
            for item in items
            if (medicine_id is None or item.medicine_id == medicine_id)
            and (source_facility_id is None or item.source_facility_id == source_facility_id)
            and (
                destination_facility_id is None
                or item.destination_facility_id == destination_facility_id
            )
        ]

    def get_procurement_plan(
        self,
        *,
        facility_id: int | None = None,
        medicine_id: int | None = None,
        urgency: str | None = None,
        only_actionable: bool = False,
    ) -> list[ProcurementPlanItem]:
        facilities, medicines, batches, consumption, policies = self._load_core_inputs()
        orders = self.repo.list_procurement_orders()
        transfers = self.repo.list_transfer_proposals()
        items = generate_procurement_plan(
            facilities=facilities,
            medicines=medicines,
            batches=batches,
            consumption_records=consumption,
            policies=policies,
            existing_orders=orders,
            existing_transfers=transfers,
            reference_date=self.reference_date,
            forecaster=self.forecaster,
            only_actionable=only_actionable,
        )
        return [
            item
            for item in items
            if (facility_id is None or item.facility_id == facility_id)
            and (medicine_id is None or item.medicine_id == medicine_id)
            and (urgency is None or item.urgency == urgency.upper())
        ]

    def get_dashboard_overview(self) -> DashboardOverviewResponse:
        settings = get_settings()
        facilities, medicines, batches, consumption, policies = self._load_core_inputs()
        transfers = self.repo.list_transfer_proposals()
        orders = self.repo.list_procurement_orders()

        stockouts = analyze_network_stockouts(
            facilities=facilities,
            medicines=medicines,
            batches=batches,
            consumption_records=consumption,
            policies=policies,
            reference_date=self.reference_date,
            forecaster=self.forecaster,
        )
        expiry_items = analyze_network_expiry(
            facilities=facilities,
            medicines=medicines,
            batches=batches,
            consumption_records=consumption,
            reference_date=self.reference_date,
            forecaster=self.forecaster,
        )
        redistributions = generate_redistribution_recommendations(
            facilities=facilities,
            medicines=medicines,
            batches=batches,
            consumption_records=consumption,
            policies=policies,
            existing_transfers=transfers,
            reference_date=self.reference_date,
            forecaster=self.forecaster,
        )
        procurement = generate_procurement_plan(
            facilities=facilities,
            medicines=medicines,
            batches=batches,
            consumption_records=consumption,
            policies=policies,
            existing_orders=orders,
            existing_transfers=transfers,
            reference_date=self.reference_date,
            forecaster=self.forecaster,
            only_actionable=True,
        )

        risk_counter = Counter(s.risk_level for s in stockouts)
        expiry_counter = Counter(e.expiry_status for e in expiry_items)
        wastage_units = sum(e.projected_wastage_units for e in expiry_items)
        wastage_value = sum(
            (e.projected_wastage_value for e in expiry_items),
            start=Decimal("0.00"),
        )
        procurement_budget = sum(
            (p.estimated_total_cost for p in procurement),
            start=Decimal("0.00"),
        )

        active_batches = [e for e in expiry_items if e.expiry_status != "EXPIRED"]

        return DashboardOverviewResponse(
            is_simulated=True,
            simulation_notice=SIMULATION_NOTICE,
            currency=settings.currency,
            forecast_model_name=self.forecaster.name,
            is_trained_ml_model=self.forecaster.is_trained_ml_model,
            total_facilities=len(facilities),
            total_medicines=len(medicines),
            total_active_batches=len(active_batches),
            total_usable_units=sum(s.usable_stock for s in stockouts),
            total_reserved_units=sum(s.reserved_stock for s in stockouts),
            stockout_risk_counts={
                "CRITICAL": risk_counter.get("CRITICAL", 0),
                "HIGH": risk_counter.get("HIGH", 0),
                "MODERATE": risk_counter.get("MODERATE", 0),
                "LOW": risk_counter.get("LOW", 0),
            },
            expiry_status_counts={
                "EXPIRED": expiry_counter.get("EXPIRED", 0),
                "CRITICAL": expiry_counter.get("CRITICAL", 0),
                "WARNING": expiry_counter.get("WARNING", 0),
                "WATCH": expiry_counter.get("WATCH", 0),
                "HEALTHY": expiry_counter.get("HEALTHY", 0),
            },
            projected_wastage_units=wastage_units,
            projected_wastage_value=wastage_value.quantize(Decimal("0.01")),
            feasible_redistribution_count=len(redistributions),
            urgent_procurement_count=sum(1 for p in procurement if p.urgency == "URGENT"),
            standard_procurement_count=sum(1 for p in procurement if p.urgency == "STANDARD"),
            estimated_procurement_budget=procurement_budget.quantize(Decimal("0.01")),
            pending_transfer_proposals=sum(
                1 for t in transfers if t.status == TransferStatus.PROPOSED.value
            ),
            approved_transfers_awaiting_dispatch=sum(
                1 for t in transfers if t.status == TransferStatus.APPROVED.value
            ),
            dispatched_transfers_in_transit=sum(
                1 for t in transfers if t.status == TransferStatus.DISPATCHED.value
            ),
            open_procurement_orders=sum(
                1 for o in orders if o.status in {"DRAFT", "SUBMITTED"}
            ),
            top_critical_stockouts=[
                StockoutPredictionSchema.model_validate(s) for s in stockouts[:5]
            ],
            top_expiry_risks=[
                BatchExpiryAssessmentSchema.model_validate(e)
                for e in expiry_items
                if e.projected_wastage_units > 0 or e.expiry_status in {"EXPIRED", "CRITICAL"}
            ][:5],
            top_redistributions=[
                RedistributionRecommendationSchema.model_validate(r)
                for r in redistributions[:5]
            ],
        )
