"""Simulated inventory management & audit-logged batch adjustment service."""

from datetime import date

from sqlalchemy.orm import Session

from app.analytics.expiry import classify_expiry_status
from app.models.schemas import (
    InventoryAdjustRequest,
    InventoryAdjustResponse,
    InventoryBatchSummary,
    InventoryBatchView,
)
from app.repositories.supply_chain_repo import SupplyChainRepository
from app.services.analytics_service import SIMULATION_NOTICE
from app.services.exceptions import ConflictError, NotFoundError, ValidationError


class InventoryService:
    """Handles read-views and validated simulated batch adjustments."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SupplyChainRepository(db)

    def list_inventory_views(
        self,
        *,
        facility_id: int | None = None,
        medicine_id: int | None = None,
        reference_date: date | None = None,
    ) -> list[InventoryBatchView]:
        ref_date = reference_date or date.today()
        fac_map = {f.id: f for f in self.repo.list_facilities()}
        med_map = {m.id: m for m in self.repo.list_medicines()}
        batches = self.repo.list_batches(facility_id=facility_id, medicine_id=medicine_id)

        views: list[InventoryBatchView] = []
        for batch in batches:
            fac = fac_map[batch.facility_id]
            med = med_map[batch.medicine_id]
            days_to_exp = (batch.expiry_date - ref_date).days
            views.append(
                InventoryBatchView(
                    id=batch.id,
                    facility_id=batch.facility_id,
                    medicine_id=batch.medicine_id,
                    batch_number=batch.batch_number,
                    quantity_on_hand=batch.quantity_on_hand,
                    reserved_qty=batch.reserved_qty,
                    available_qty=batch.available_qty,
                    expiry_date=batch.expiry_date,
                    received_date=batch.received_date,
                    unit_cost=batch.unit_cost,
                    currency=batch.currency,
                    is_simulated=batch.is_simulated,
                    facility_code=fac.code,
                    facility_name=fac.name,
                    medicine_sku=med.sku,
                    medicine_name=med.name,
                    unit=med.unit,
                    days_to_expiry=days_to_exp,
                    expiry_status=classify_expiry_status(days_to_exp),
                )
            )
        return views

    def adjust_inventory(
        self,
        payload: InventoryAdjustRequest,
        *,
        reference_date: date | None = None,
    ) -> InventoryAdjustResponse:
        ref_date = reference_date or date.today()
        batch = self.repo.get_batch(payload.batch_id, for_update=True)
        if batch is None:
            raise NotFoundError(f"Inventory batch {payload.batch_id} not found.")

        previous_qty = batch.quantity_on_hand

        if payload.action == "CONSUME":
            if payload.quantity <= 0:
                raise ValidationError("CONSUME quantity must be greater than 0.")
            if batch.expiry_date <= ref_date:
                raise ConflictError("Cannot consume an expired batch; use DISPOSE_EXPIRED instead.")
            if payload.quantity > batch.available_qty:
                raise ConflictError(
                    f"Cannot consume {payload.quantity} units: only {batch.available_qty} "
                    f"unreserved units available ({batch.reserved_qty} reserved)."
                )
            batch.quantity_on_hand -= payload.quantity

        elif payload.action == "RESTOCK":
            if payload.quantity <= 0:
                raise ValidationError("RESTOCK quantity must be greater than 0.")
            batch.quantity_on_hand += payload.quantity

        elif payload.action == "DISPOSE_EXPIRED":
            if batch.expiry_date > ref_date:
                raise ConflictError("Batch is not expired; DISPOSE_EXPIRED only applies to expired stock.")
            if batch.reserved_qty > 0:
                raise ConflictError("Cannot dispose batch with active transfer reservations.")
            batch.quantity_on_hand = 0

        elif payload.action == "CORRECTION":
            if payload.quantity < batch.reserved_qty:
                raise ConflictError(
                    f"Corrected quantity ({payload.quantity}) cannot be less than reserved_qty "
                    f"({batch.reserved_qty})."
                )
            batch.quantity_on_hand = payload.quantity

        self.db.flush()
        self.repo.add_audit_log(
            actor_name=payload.actor_name,
            actor_role=payload.actor_role,
            action_type="INVENTORY_ADJUSTED",
            entity_type="INVENTORY_BATCH",
            entity_id=batch.batch_number,
            summary=(
                f"Simulated {payload.action} on batch {batch.batch_number}: "
                f"{previous_qty} -> {batch.quantity_on_hand} ({payload.reason})."
            ),
            details_json={
                "batch_id": batch.id,
                "facility_id": batch.facility_id,
                "medicine_id": batch.medicine_id,
                "action": payload.action,
                "requested_quantity": payload.quantity,
                "previous_quantity_on_hand": previous_qty,
                "new_quantity_on_hand": batch.quantity_on_hand,
                "reserved_qty": batch.reserved_qty,
                "reason": payload.reason,
                "is_simulated": True,
            },
        )
        self.db.commit()
        self.db.refresh(batch)

        return InventoryAdjustResponse(
            batch=InventoryBatchSummary.model_validate(batch),
            previous_quantity_on_hand=previous_qty,
            new_quantity_on_hand=batch.quantity_on_hand,
            action=payload.action,
            simulation_notice=SIMULATION_NOTICE,
            is_simulated=True,
        )
