"""Modular, database-independent SQLAlchemy repository layer."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import (
    AuditLog,
    ConsumptionRecord,
    Facility,
    FacilityMedicinePolicy,
    InventoryBatch,
    Medicine,
    ProcurementOrder,
    TransferProposal,
)


class SupplyChainRepository:
    """Encapsulates all persistence queries independent of underlying SQL dialect."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _is_sqlite(self) -> bool:
        bind = self.db.get_bind()
        return bind is not None and bind.dialect.name == "sqlite"

    def get_entity_counts(self) -> dict[str, int]:
        """Return record counts across core tables for readiness and diagnostics."""
        return {
            "facilities": self.db.scalar(select(func.count()).select_from(Facility)) or 0,
            "medicines": self.db.scalar(select(func.count()).select_from(Medicine)) or 0,
            "inventory_batches": self.db.scalar(select(func.count()).select_from(InventoryBatch)) or 0,
            "consumption_records": self.db.scalar(select(func.count()).select_from(ConsumptionRecord)) or 0,
            "policies": self.db.scalar(select(func.count()).select_from(FacilityMedicinePolicy)) or 0,
            "transfer_proposals": self.db.scalar(select(func.count()).select_from(TransferProposal)) or 0,
            "procurement_orders": self.db.scalar(select(func.count()).select_from(ProcurementOrder)) or 0,
            "audit_logs": self.db.scalar(select(func.count()).select_from(AuditLog)) or 0,
        }

    def list_facilities(self) -> list[Facility]:
        return list(self.db.scalars(select(Facility).order_by(Facility.code)).all())

    def get_facility(self, facility_id: int) -> Facility | None:
        return self.db.get(Facility, facility_id)

    def list_medicines(self) -> list[Medicine]:
        return list(self.db.scalars(select(Medicine).order_by(Medicine.sku)).all())

    def get_medicine(self, medicine_id: int) -> Medicine | None:
        return self.db.get(Medicine, medicine_id)

    def get_batch(self, batch_id: int, *, for_update: bool = False) -> InventoryBatch | None:
        stmt = select(InventoryBatch).where(InventoryBatch.id == batch_id)
        if for_update and not self._is_sqlite():
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def list_batches(
        self,
        facility_id: int | None = None,
        medicine_id: int | None = None,
    ) -> list[InventoryBatch]:
        stmt = select(InventoryBatch).order_by(InventoryBatch.expiry_date, InventoryBatch.id)
        if facility_id is not None:
            stmt = stmt.where(InventoryBatch.facility_id == facility_id)
        if medicine_id is not None:
            stmt = stmt.where(InventoryBatch.medicine_id == medicine_id)
        return list(self.db.scalars(stmt).all())

    def list_policies(self) -> list[FacilityMedicinePolicy]:
        return list(self.db.scalars(select(FacilityMedicinePolicy)).all())

    def get_policy(self, facility_id: int, medicine_id: int) -> FacilityMedicinePolicy | None:
        return self.db.scalar(
            select(FacilityMedicinePolicy).where(
                FacilityMedicinePolicy.facility_id == facility_id,
                FacilityMedicinePolicy.medicine_id == medicine_id,
            )
        )

    def list_consumption_records(
        self,
        facility_id: int | None = None,
        medicine_id: int | None = None,
    ) -> list[ConsumptionRecord]:
        stmt = select(ConsumptionRecord).order_by(ConsumptionRecord.consumption_date)
        if facility_id is not None:
            stmt = stmt.where(ConsumptionRecord.facility_id == facility_id)
        if medicine_id is not None:
            stmt = stmt.where(ConsumptionRecord.medicine_id == medicine_id)
        return list(self.db.scalars(stmt).all())

    def list_transfer_proposals(self, status: str | None = None) -> list[TransferProposal]:
        stmt = select(TransferProposal).order_by(TransferProposal.created_at.desc(), TransferProposal.id.desc())
        if status is not None:
            stmt = stmt.where(TransferProposal.status == status)
        return list(self.db.scalars(stmt).all())

    def get_transfer_proposal(
        self, proposal_id: int, *, for_update: bool = False
    ) -> TransferProposal | None:
        stmt = select(TransferProposal).where(TransferProposal.id == proposal_id)
        if for_update and not self._is_sqlite():
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def list_procurement_orders(
        self,
        facility_id: int | None = None,
        status: str | None = None,
    ) -> list[ProcurementOrder]:
        stmt = select(ProcurementOrder).order_by(
            ProcurementOrder.created_at.desc(), ProcurementOrder.id.desc()
        )
        if facility_id is not None:
            stmt = stmt.where(ProcurementOrder.facility_id == facility_id)
        if status is not None:
            stmt = stmt.where(ProcurementOrder.status == status)
        return list(self.db.scalars(stmt).all())

    def list_audit_logs(
        self,
        *,
        action_type: str | None = None,
        entity_type: str | None = None,
        limit: int = 100,
    ) -> list[AuditLog]:
        stmt = select(AuditLog).order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
        if action_type is not None:
            stmt = stmt.where(AuditLog.action_type == action_type)
        if entity_type is not None:
            stmt = stmt.where(AuditLog.entity_type == entity_type)
        return list(self.db.scalars(stmt.limit(limit)).all())

    def add_audit_log(
        self,
        *,
        actor_name: str,
        actor_role: str,
        action_type: str,
        entity_type: str,
        entity_id: str,
        summary: str,
        details_json: dict | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            actor_name=actor_name,
            actor_role=actor_role,
            action_type=action_type,
            entity_type=entity_type,
            entity_id=entity_id,
            summary=summary,
            details_json=details_json or {},
            is_simulated=True,
        )
        self.db.add(entry)
        return entry
