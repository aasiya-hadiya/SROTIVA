"""Deterministic analytics API endpoints (stockout, expiry, redistribution, procurement)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.schemas import (
    BatchExpiryAssessmentSchema,
    ProcurementPlanItemSchema,
    RedistributionRecommendationSchema,
    StockoutPredictionSchema,
)
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/stockouts", response_model=list[StockoutPredictionSchema])
def get_stockout_analytics(
    facility_id: int | None = Query(default=None, gt=0),
    medicine_id: int | None = Query(default=None, gt=0),
    risk_level: str | None = Query(default=None, pattern="^(?i)(CRITICAL|HIGH|MODERATE|LOW)$"),
    db: Session = Depends(get_db),
) -> list[StockoutPredictionSchema]:
    """Return deterministic stockout predictions from the baseline moving-average forecaster."""
    items = AnalyticsService(db).get_stockouts(
        facility_id=facility_id,
        medicine_id=medicine_id,
        risk_level=risk_level,
    )
    return [StockoutPredictionSchema.model_validate(item) for item in items]


@router.get("/expiry", response_model=list[BatchExpiryAssessmentSchema])
def get_expiry_analytics(
    facility_id: int | None = Query(default=None, gt=0),
    medicine_id: int | None = Query(default=None, gt=0),
    expiry_status: str | None = Query(
        default=None, pattern="^(?i)(EXPIRED|CRITICAL|WARNING|WATCH|HEALTHY)$"
    ),
    db: Session = Depends(get_db),
) -> list[BatchExpiryAssessmentSchema]:
    """Return batch-level expiry assessments and FEFO wastage projections."""
    items = AnalyticsService(db).get_expiry_assessments(
        facility_id=facility_id,
        medicine_id=medicine_id,
        expiry_status=expiry_status,
    )
    return [BatchExpiryAssessmentSchema.model_validate(item) for item in items]


@router.get("/redistribution", response_model=list[RedistributionRecommendationSchema])
def get_redistribution_recommendations(
    medicine_id: int | None = Query(default=None, gt=0),
    source_facility_id: int | None = Query(default=None, gt=0),
    destination_facility_id: int | None = Query(default=None, gt=0),
    max_transit_hours: float = Query(default=18.0, gt=0.0, le=72.0),
    db: Session = Depends(get_db),
) -> list[RedistributionRecommendationSchema]:
    """Generate read-only, constraint-verified redistribution recommendations."""
    items = AnalyticsService(db).get_redistributions(
        medicine_id=medicine_id,
        source_facility_id=source_facility_id,
        destination_facility_id=destination_facility_id,
        max_transit_hours=max_transit_hours,
    )
    return [RedistributionRecommendationSchema.model_validate(item) for item in items]


@router.get("/procurement", response_model=list[ProcurementPlanItemSchema])
def get_procurement_plan(
    facility_id: int | None = Query(default=None, gt=0),
    medicine_id: int | None = Query(default=None, gt=0),
    urgency: str | None = Query(default=None, pattern="^(?i)(URGENT|STANDARD|NOT_NEEDED)$"),
    only_actionable: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[ProcurementPlanItemSchema]:
    """Return deterministic ROP, safety stock, and recommended order quantities."""
    items = AnalyticsService(db).get_procurement_plan(
        facility_id=facility_id,
        medicine_id=medicine_id,
        urgency=urgency,
        only_actionable=only_actionable,
    )
    return [ProcurementPlanItemSchema.model_validate(item) for item in items]
