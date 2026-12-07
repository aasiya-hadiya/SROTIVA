"""Simulated procurement order endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.schemas import ProcurementOrderCreateRequest, ProcurementOrderResponse
from app.services.procurement_service import ProcurementService

router = APIRouter(prefix="/procurement", tags=["procurement"])


@router.get("/orders", response_model=list[ProcurementOrderResponse])
def list_procurement_orders(
    facility_id: int | None = Query(default=None, gt=0),
    status_filter: str | None = Query(
        default=None,
        alias="status",
        pattern="^(?i)(DRAFT|SUBMITTED|RECEIVED|CANCELLED)$",
    ),
    db: Session = Depends(get_db),
) -> list[ProcurementOrderResponse]:
    """List simulated procurement orders."""
    return ProcurementService(db).list_orders(facility_id=facility_id, status=status_filter)


@router.post(
    "/orders",
    response_model=ProcurementOrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_procurement_order(
    payload: ProcurementOrderCreateRequest,
    db: Session = Depends(get_db),
) -> ProcurementOrderResponse:
    """Create a simulated procurement order grounded in ROP & lead-time calculations."""
    return ProcurementService(db).create_order(payload)
