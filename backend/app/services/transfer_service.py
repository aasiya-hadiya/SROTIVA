"""Multi-stage simulated transfer workflow with atomic reservations and audit logging.

State transitions:
    PROPOSED -> APPROVED -> DISPATCHED -> RECEIVED
    PROPOSED | APPROVED -> REJECTED

Strict invariants:
- Creating a proposal (PROPOSED) never alters InventoryBatch quantities.
- Approving revalidates donor safety stock & reserves stock transactionally.
- Dispatching deducts donor quantity_on_hand and releases reserved_qty.
- Receiving creates/credits recipient InventoryBatch.
- Rejecting an APPROVED proposal releases its reserved_qty.
- Every action records a simulated AuditLog entry.
"""

from datetime import UTC, date, datetime
import math

import pandas as pd
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.analytics.common import resolve_policy_params
from app.analytics.forecasting import MovingAverageForecaster
from app.models.entities import (
    InventoryBatch,
    TransferProposal,
    TransferStatus,
)
from app.models.schemas import (
    TransferDecisionRequest,
    TransferDispatchRequest,
    TransferProposalCreateRequest,
    TransferProposalResponse,
    TransferReceiptRequest,
)
from app.repositories.supply_chain_repo import SupplyChainRepository
from app.services.analytics_service import SIMULATION_NOTICE
from app.services.exceptions import ConflictError, NotFoundError, ValidationError


class TransferService:
    """Transactional state-machine manager for simulated medicine redistribution."""

    def __init__(self, db: Session, reference_date: date | None = None) -> None:
        self.db = db
        self.repo = SupplyChainRepository(db)
        self.reference_date = reference_date
        self.forecaster = MovingAverageForecaster(window_days=30)

    def _ref_date(self) -> date:
        return self.reference_date or date.today()

    def _compute_donor_safety_stock(self, facility_id: int, medicine_id: int) -> int:
        fac = self.repo.get_facility(facility_id)
        med = self.repo.get_medicine(medicine_id)
        if fac is None or med is None:
            return 0
        policy = self.repo.get_policy(facility_id, medicine_id)
        _, safety_days, _ = resolve_policy_params(fac, med, policy)
        records = self.repo.list_consumption_records(
            facility_id=facility_id, medicine_id=medicine_id
        )
        series = pd.Series([r.units_consumed for r in records], dtype=float)
        adc = self.forecaster.forecast(series).predicted_daily_demand
        return math.ceil(adc * safety_days)

    def _to_response(self, proposal: TransferProposal) -> TransferProposalResponse:
        fac_map = {f.id: f for f in self.repo.list_facilities()}
        med_map = {m.id: m for m in self.repo.list_medicines()}
        src = fac_map[proposal.source_facility_id]
        dst = fac_map[proposal.destination_facility_id]
        med = med_map[proposal.medicine_id]
        src_batch = self.repo.get_batch(proposal.source_batch_id)

        return TransferProposalResponse(
            id=proposal.id,
            proposal_code=proposal.proposal_code,
            source_facility_id=proposal.source_facility_id,
            source_facility_code=src.code,
            source_facility_name=src.name,
            destination_facility_id=proposal.destination_facility_id,
            destination_facility_code=dst.code,
            destination_facility_name=dst.name,
            medicine_id=proposal.medicine_id,
            medicine_sku=med.sku,
            medicine_name=med.name,
            unit=med.unit,
            source_batch_id=proposal.source_batch_id,
            source_batch_number=src_batch.batch_number if src_batch else "UNKNOWN",
            destination_batch_id=proposal.destination_batch_id,
            proposed_qty=proposal.proposed_qty,
            status=proposal.status,
            urgency_score=proposal.urgency_score,
            estimated_transit_hours=proposal.estimated_transit_hours,
            donor_safety_stock_snapshot=proposal.donor_safety_stock_snapshot,
            rationale_json=proposal.rationale_json,
            is_simulated=proposal.is_simulated,
            simulation_notice=SIMULATION_NOTICE,
            created_by=proposal.created_by,
            created_at=proposal.created_at,
            reviewed_by=proposal.reviewed_by,
            reviewed_at=proposal.reviewed_at,
            decision_note=proposal.decision_note,
            dispatched_by=proposal.dispatched_by,
            dispatched_at=proposal.dispatched_at,
            received_by=proposal.received_by,
            received_at=proposal.received_at,
        )

    def list_proposals(self, *, status: str | None = None) -> list[TransferProposalResponse]:
        proposals = self.repo.list_transfer_proposals(status=status.upper() if status else None)
        return [self._to_response(p) for p in proposals]

    def create_proposal(self, payload: TransferProposalCreateRequest) -> TransferProposalResponse:
        """Create a PROPOSED transfer without modifying or reserving inventory."""
        if payload.source_facility_id == payload.destination_facility_id:
            raise ValidationError("Source and destination facilities must be distinct.")

        src = self.repo.get_facility(payload.source_facility_id)
        dst = self.repo.get_facility(payload.destination_facility_id)
        med = self.repo.get_medicine(payload.medicine_id)
        batch = self.repo.get_batch(payload.source_batch_id)

        if src is None or dst is None:
            raise NotFoundError("Source or destination facility not found.")
        if med is None:
            raise NotFoundError(f"Medicine {payload.medicine_id} not found.")
        if batch is None:
            raise NotFoundError(f"Source batch {payload.source_batch_id} not found.")
        if batch.facility_id != src.id or batch.medicine_id != med.id:
            raise ValidationError(
                "Source batch does not belong to the specified source facility and medicine."
            )

        ref_date = self._ref_date()
        if batch.expiry_date <= ref_date:
            raise ConflictError("Cannot propose transfer from an expired batch.")

        if med.requires_cold_chain and (not src.cold_chain_capable or not dst.cold_chain_capable):
            raise ValidationError(
                f"{med.name} requires cold-chain capability at both source and destination facilities."
            )

        if payload.proposed_qty > batch.available_qty:
            raise ConflictError(
                f"Proposed quantity ({payload.proposed_qty}) exceeds batch available quantity "
                f"({batch.available_qty})."
            )

        safety_stock = self._compute_donor_safety_stock(src.id, med.id)
        active_batches = [
            b
            for b in self.repo.list_batches(facility_id=src.id, medicine_id=med.id)
            if b.expiry_date > ref_date
        ]
        total_donor_available = sum(b.available_qty for b in active_batches)
        if total_donor_available - payload.proposed_qty < safety_stock:
            raise ConflictError(
                f"Proposed transfer would reduce {src.name} available stock "
                f"({total_donor_available - payload.proposed_qty}) below safety stock ({safety_stock})."
            )

        next_num = (self.db.scalar(select(func.max(TransferProposal.id))) or 0) + 1
        proposal_code = f"SIM-TRF-{next_num:04d}"

        proposal = TransferProposal(
            proposal_code=proposal_code,
            source_facility_id=src.id,
            destination_facility_id=dst.id,
            medicine_id=med.id,
            source_batch_id=batch.id,
            proposed_qty=payload.proposed_qty,
            status=TransferStatus.PROPOSED.value,
            urgency_score=85.0,
            estimated_transit_hours=payload.estimated_transit_hours,
            donor_safety_stock_snapshot=safety_stock,
            rationale_json={
                "reason": payload.reason,
                "source_batch_number": batch.batch_number,
                "source_available_at_proposal": total_donor_available,
                "note": "PROPOSED only: no inventory reserved or moved.",
            },
            is_simulated=True,
            created_by=payload.created_by.strip(),
        )
        self.db.add(proposal)
        self.db.flush()

        self.repo.add_audit_log(
            actor_name=payload.created_by.strip(),
            actor_role="Supply Chain Coordinator",
            action_type="TRANSFER_PROPOSED",
            entity_type="TRANSFER_PROPOSAL",
            entity_id=proposal.proposal_code,
            summary=(
                f"Proposed simulated transfer {proposal.proposal_code}: {payload.proposed_qty} "
                f"{med.unit} of {med.name} from {src.code} to {dst.code} (no stock reserved)."
            ),
            details_json={
                "proposal_id": proposal.id,
                "source_facility_code": src.code,
                "destination_facility_code": dst.code,
                "medicine_sku": med.sku,
                "proposed_qty": payload.proposed_qty,
                "is_simulated": True,
            },
        )
        self.db.commit()
        self.db.refresh(proposal)
        return self._to_response(proposal)

    def approve_proposal(
        self, proposal_id: int, payload: TransferDecisionRequest
    ) -> TransferProposalResponse:
        """Atomically transition PROPOSED -> APPROVED and reserve stock after safety-stock check."""
        now = datetime.now(UTC)
        ref_date = self._ref_date()

        # First statement is a conditional UPDATE so both SQLite & Postgres lock cleanly.
        claimed = self.db.execute(
            update(TransferProposal)
            .where(
                TransferProposal.id == proposal_id,
                TransferProposal.status == TransferStatus.PROPOSED.value,
            )
            .values(
                status=TransferStatus.APPROVED.value,
                reviewed_by=payload.actor_name.strip(),
                reviewed_at=now,
                decision_note=payload.decision_note.strip() or "Approved for simulated dispatch.",
            )
        )
        if claimed.rowcount != 1:
            self.db.rollback()
            existing = self.repo.get_transfer_proposal(proposal_id)
            if existing is None:
                raise NotFoundError(f"Transfer proposal {proposal_id} not found.")
            raise ConflictError(
                f"Transfer proposal {existing.proposal_code} cannot be approved from status "
                f"'{existing.status}'."
            )

        proposal = self.repo.get_transfer_proposal(proposal_id, for_update=True)
        assert proposal is not None

        # Atomically reserve proposed_qty on the donor batch if unreserved stock suffices.
        reserved_res = self.db.execute(
            update(InventoryBatch)
            .where(
                InventoryBatch.id == proposal.source_batch_id,
                InventoryBatch.expiry_date > ref_date,
                (InventoryBatch.quantity_on_hand - InventoryBatch.reserved_qty)
                >= proposal.proposed_qty,
            )
            .values(reserved_qty=InventoryBatch.reserved_qty + proposal.proposed_qty)
        )
        if reserved_res.rowcount != 1:
            self.db.rollback()
            raise ConflictError(
                f"Cannot approve {proposal.proposal_code}: insufficient unreserved stock or batch expired."
            )

        # Revalidate donor safety stock across all active batches for (source_facility, medicine)
        # AFTER reserving this proposal's quantity.
        self.db.expire_all()
        safety_stock = self._compute_donor_safety_stock(
            proposal.source_facility_id, proposal.medicine_id
        )
        active_donor_batches = [
            b
            for b in self.repo.list_batches(
                facility_id=proposal.source_facility_id, medicine_id=proposal.medicine_id
            )
            if b.expiry_date > ref_date
        ]
        remaining_donor_available = sum(b.available_qty for b in active_donor_batches)
        if remaining_donor_available < safety_stock:
            self.db.rollback()
            raise ConflictError(
                f"Approval blocked: reserving {proposal.proposed_qty} units would leave "
                f"{remaining_donor_available} available units at donor facility, below safety stock "
                f"({safety_stock})."
            )

        proposal = self.repo.get_transfer_proposal(proposal_id)
        assert proposal is not None
        proposal.donor_safety_stock_snapshot = safety_stock

        self.repo.add_audit_log(
            actor_name=payload.actor_name.strip(),
            actor_role=payload.actor_role.strip(),
            action_type="TRANSFER_APPROVED",
            entity_type="TRANSFER_PROPOSAL",
            entity_id=proposal.proposal_code,
            summary=(
                f"Approved simulated transfer {proposal.proposal_code}; reserved {proposal.proposed_qty} "
                f"units on donor batch (remaining available: {remaining_donor_available}, "
                f"safety stock: {safety_stock})."
            ),
            details_json={
                "proposal_id": proposal.id,
                "reserved_qty": proposal.proposed_qty,
                "remaining_donor_available": remaining_donor_available,
                "donor_safety_stock": safety_stock,
                "decision_note": payload.decision_note,
                "is_simulated": True,
            },
        )
        self.db.commit()
        self.db.refresh(proposal)
        return self._to_response(proposal)

    def reject_proposal(
        self, proposal_id: int, payload: TransferDecisionRequest
    ) -> TransferProposalResponse:
        """Reject a PROPOSED or APPROVED transfer; release reservation if previously APPROVED."""
        existing = self.repo.get_transfer_proposal(proposal_id)
        if existing is None:
            raise NotFoundError(f"Transfer proposal {proposal_id} not found.")
        if existing.status not in {
            TransferStatus.PROPOSED.value,
            TransferStatus.APPROVED.value,
        }:
            raise ConflictError(
                f"Transfer proposal {existing.proposal_code} cannot be rejected from status "
                f"'{existing.status}'."
            )

        previous_status = existing.status
        now = datetime.now(UTC)

        claimed = self.db.execute(
            update(TransferProposal)
            .where(
                TransferProposal.id == proposal_id,
                TransferProposal.status == previous_status,
            )
            .values(
                status=TransferStatus.REJECTED.value,
                reviewed_by=payload.actor_name.strip(),
                reviewed_at=now,
                decision_note=payload.decision_note.strip() or "Rejected by reviewer.",
            )
        )
        if claimed.rowcount != 1:
            self.db.rollback()
            raise ConflictError(
                f"Concurrent state change prevented rejecting {existing.proposal_code}."
            )

        released_qty = 0
        if previous_status == TransferStatus.APPROVED.value:
            released = self.db.execute(
                update(InventoryBatch)
                .where(
                    InventoryBatch.id == existing.source_batch_id,
                    InventoryBatch.reserved_qty >= existing.proposed_qty,
                )
                .values(reserved_qty=InventoryBatch.reserved_qty - existing.proposed_qty)
            )
            if released.rowcount != 1:
                self.db.rollback()
                raise ConflictError("Failed to release batch reservation during rejection.")
            released_qty = existing.proposed_qty

        self.db.expire_all()
        proposal = self.repo.get_transfer_proposal(proposal_id)
        assert proposal is not None

        self.repo.add_audit_log(
            actor_name=payload.actor_name.strip(),
            actor_role=payload.actor_role.strip(),
            action_type="TRANSFER_REJECTED",
            entity_type="TRANSFER_PROPOSAL",
            entity_id=proposal.proposal_code,
            summary=(
                f"Rejected simulated transfer {proposal.proposal_code} from {previous_status}; "
                f"released {released_qty} reserved units."
            ),
            details_json={
                "proposal_id": proposal.id,
                "previous_status": previous_status,
                "released_reserved_qty": released_qty,
                "decision_note": payload.decision_note,
                "is_simulated": True,
            },
        )
        self.db.commit()
        self.db.refresh(proposal)
        return self._to_response(proposal)

    def dispatch_proposal(
        self, proposal_id: int, payload: TransferDispatchRequest
    ) -> TransferProposalResponse:
        """Simulate physical dispatch (APPROVED -> DISPATCHED): deducts donor on-hand & reservation."""
        now = datetime.now(UTC)

        claimed = self.db.execute(
            update(TransferProposal)
            .where(
                TransferProposal.id == proposal_id,
                TransferProposal.status == TransferStatus.APPROVED.value,
            )
            .values(
                status=TransferStatus.DISPATCHED.value,
                dispatched_by=payload.actor_name.strip(),
                dispatched_at=now,
            )
        )
        if claimed.rowcount != 1:
            self.db.rollback()
            existing = self.repo.get_transfer_proposal(proposal_id)
            if existing is None:
                raise NotFoundError(f"Transfer proposal {proposal_id} not found.")
            raise ConflictError(
                f"Transfer proposal {existing.proposal_code} cannot be dispatched from status "
                f"'{existing.status}'."
            )

        proposal = self.repo.get_transfer_proposal(proposal_id, for_update=True)
        assert proposal is not None

        deducted = self.db.execute(
            update(InventoryBatch)
            .where(
                InventoryBatch.id == proposal.source_batch_id,
                InventoryBatch.reserved_qty >= proposal.proposed_qty,
                InventoryBatch.quantity_on_hand >= proposal.proposed_qty,
            )
            .values(
                quantity_on_hand=InventoryBatch.quantity_on_hand - proposal.proposed_qty,
                reserved_qty=InventoryBatch.reserved_qty - proposal.proposed_qty,
            )
        )
        if deducted.rowcount != 1:
            self.db.rollback()
            raise ConflictError(
                f"Cannot dispatch {proposal.proposal_code}: donor batch reservation mismatch."
            )

        self.db.expire_all()
        proposal = self.repo.get_transfer_proposal(proposal_id)
        assert proposal is not None

        self.repo.add_audit_log(
            actor_name=payload.actor_name.strip(),
            actor_role=payload.actor_role.strip(),
            action_type="TRANSFER_DISPATCHED",
            entity_type="TRANSFER_PROPOSAL",
            entity_id=proposal.proposal_code,
            summary=(
                f"Simulated dispatch of {proposal.proposal_code}: deducted {proposal.proposed_qty} "
                f"units and cleared reservation on donor batch (no real-world movement)."
            ),
            details_json={
                "proposal_id": proposal.id,
                "source_batch_id": proposal.source_batch_id,
                "dispatched_qty": proposal.proposed_qty,
                "dispatch_note": payload.dispatch_note,
                "is_simulated": True,
            },
        )
        self.db.commit()
        self.db.refresh(proposal)
        return self._to_response(proposal)

    def receive_proposal(
        self, proposal_id: int, payload: TransferReceiptRequest
    ) -> TransferProposalResponse:
        """Simulate delivery receipt (DISPATCHED -> RECEIVED): credits recipient inventory batch."""
        now = datetime.now(UTC)
        ref_date = self._ref_date()

        claimed = self.db.execute(
            update(TransferProposal)
            .where(
                TransferProposal.id == proposal_id,
                TransferProposal.status == TransferStatus.DISPATCHED.value,
            )
            .values(
                status=TransferStatus.RECEIVED.value,
                received_by=payload.actor_name.strip(),
                received_at=now,
            )
        )
        if claimed.rowcount != 1:
            self.db.rollback()
            existing = self.repo.get_transfer_proposal(proposal_id)
            if existing is None:
                raise NotFoundError(f"Transfer proposal {proposal_id} not found.")
            raise ConflictError(
                f"Transfer proposal {existing.proposal_code} cannot be received from status "
                f"'{existing.status}'."
            )

        proposal = self.repo.get_transfer_proposal(proposal_id, for_update=True)
        assert proposal is not None

        source_batch = self.repo.get_batch(proposal.source_batch_id)
        if source_batch is None:
            self.db.rollback()
            raise NotFoundError("Source batch missing during simulated receipt.")

        dest_batch = InventoryBatch(
            facility_id=proposal.destination_facility_id,
            medicine_id=proposal.medicine_id,
            batch_number=f"{source_batch.batch_number}-RCV-{proposal.id}",
            quantity_on_hand=proposal.proposed_qty,
            reserved_qty=0,
            expiry_date=source_batch.expiry_date,
            received_date=ref_date,
            unit_cost=source_batch.unit_cost,
            currency=source_batch.currency,
            is_simulated=True,
        )
        self.db.add(dest_batch)
        self.db.flush()

        proposal.destination_batch_id = dest_batch.id

        self.repo.add_audit_log(
            actor_name=payload.actor_name.strip(),
            actor_role=payload.actor_role.strip(),
            action_type="TRANSFER_RECEIVED",
            entity_type="TRANSFER_PROPOSAL",
            entity_id=proposal.proposal_code,
            summary=(
                f"Simulated receipt of {proposal.proposal_code}: credited {proposal.proposed_qty} "
                f"units into recipient batch {dest_batch.batch_number}."
            ),
            details_json={
                "proposal_id": proposal.id,
                "destination_batch_id": dest_batch.id,
                "destination_batch_number": dest_batch.batch_number,
                "received_qty": proposal.proposed_qty,
                "receipt_note": payload.receipt_note,
                "is_simulated": True,
            },
        )
        self.db.commit()
        self.db.refresh(proposal)
        return self._to_response(proposal)
