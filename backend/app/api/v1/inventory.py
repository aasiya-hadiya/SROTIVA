"""Facilities, medicines, and simulated batch inventory endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.schemas import (
    FacilitySummary,
    InventoryAdjustRequest,
    InventoryAdjustResponse,
    InventoryBatchView,
    MedicineSummary,
)
from app.repositories.supply_chain_repo import SupplyChainRepository
from app.services.inventory_service import InventoryService

router = APIRouter(tags=["inventory"])


@router.get("/facilities", response_model=list[FacilitySummary])
def list_facilities(db: Session = Depends(get_db)) -> list[FacilitySummary]:
    """List all simulated healthcare facilities in the network."""
    return [FacilitySummary.model_validate(f) for f in SupplyChainRepository(db).list_facilities()]


@router.get("/medicines", response_model=list[MedicineSummary])
def list_medicines(db: Session = Depends(get_db)) -> list[MedicineSummary]:
    """List all essential medicines in the simulated catalog."""
    return [MedicineSummary.model_validate(m) for m in SupplyChainRepository(db).list_medicines()]


@router.get("/inventory", response_model=list[InventoryBatchView])
def list_inventory(
    facility_id: int | None = Query(default=None, gt=0),
    medicine_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
) -> list[InventoryBatchView]:
    """List simulated inventory batches with availability and expiry status."""
    return InventoryService(db).list_inventory_views(
        facility_id=facility_id,
        medicine_id=medicine_id,
    )


@router.post("/inventory/adjust", response_model=InventoryAdjustResponse)
def adjust_inventory(
    payload: InventoryAdjustRequest,
    db: Session = Depends(get_db),
) -> InventoryAdjustResponse:
    """Perform a validated, audit-logged simulated batch inventory adjustment."""
    return InventoryService(db).adjust_inventory(payload)
