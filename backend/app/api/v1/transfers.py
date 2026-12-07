"""Multi-stage simulated transfer governance endpoints."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.schemas import (
    TransferDecisionRequest,
    TransferDispatchRequest,
    TransferProposalCreateRequest,
    TransferProposalResponse,
    TransferReceiptRequest,
)
from app.services.transfer_service import TransferService

router = APIRouter(prefix="/transfers", tags=["transfers"])


@router.get("", response_model=list[TransferProposalResponse])
def list_transfers(
    status_filter: str | None = Query(
        default=None,
        alias="status",
        pattern="^(?i)(PROPOSED|APPROVED|DISPATCHED|RECEIVED|REJECTED|CANCELLED)$",
    ),
    db: Session = Depends(get_db),
) -> list[TransferProposalResponse]:
    """List simulated transfer proposals and their lifecycle states."""
    return TransferService(db).list_proposals(status=status_filter)


@router.post(
    "/propose",
    response_model=TransferProposalResponse,
    status_code=status.HTTP_201_CREATED,
)
def propose_transfer(
    payload: TransferProposalCreateRequest,
    db: Session = Depends(get_db),
) -> TransferProposalResponse:
    """Create a simulated transfer proposal (does not modify or reserve inventory)."""
    return TransferService(db).create_proposal(payload)


@router.post("/{proposal_id}/approve", response_model=TransferProposalResponse)
def approve_transfer(
    proposal_id: int,
    payload: TransferDecisionRequest,
    db: Session = Depends(get_db),
) -> TransferProposalResponse:
    """Approve a PROPOSED transfer after revalidating donor safety stock and reserving stock."""
    return TransferService(db).approve_proposal(proposal_id, payload)


@router.post("/{proposal_id}/reject", response_model=TransferProposalResponse)
def reject_transfer(
    proposal_id: int,
    payload: TransferDecisionRequest,
    db: Session = Depends(get_db),
) -> TransferProposalResponse:
    """Reject a PROPOSED or APPROVED transfer, releasing any active reservation."""
    return TransferService(db).reject_proposal(proposal_id, payload)


@router.post("/{proposal_id}/dispatch", response_model=TransferProposalResponse)
def dispatch_transfer(
    proposal_id: int,
    payload: TransferDispatchRequest,
    db: Session = Depends(get_db),
) -> TransferProposalResponse:
    """Simulate dispatch of an APPROVED transfer (deducts donor stock and clears reservation)."""
    return TransferService(db).dispatch_proposal(proposal_id, payload)


@router.post("/{proposal_id}/receive", response_model=TransferProposalResponse)
def receive_transfer(
    proposal_id: int,
    payload: TransferReceiptRequest,
    db: Session = Depends(get_db),
) -> TransferProposalResponse:
    """Simulate receipt of a DISPATCHED transfer (credits recipient batch inventory)."""
    return TransferService(db).receive_proposal(proposal_id, payload)
