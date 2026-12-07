"""Grounded AI Decision Intelligence endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.gemini_service import GroundedGeminiService
from app.core.database import get_db
from app.models.schemas import AiAskRequest, AiExplainRequest, AiInsightResponse

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/explain", response_model=AiInsightResponse)
def explain_supply_chain_state(
    payload: AiExplainRequest,
    db: Session = Depends(get_db),
) -> AiInsightResponse:
    """Generate a grounded Gemini explanation (with deterministic fallback if unavailable)."""
    return GroundedGeminiService().generate_insight(
        db,
        focus=payload.focus,
        facility_id=payload.facility_id,
        medicine_id=payload.medicine_id,
    )


@router.post("/ask", response_model=AiInsightResponse)
def ask_decision_assistant(
    payload: AiAskRequest,
    db: Session = Depends(get_db),
) -> AiInsightResponse:
    """Answer a decision-maker question strictly from live deterministic platform metrics."""
    return GroundedGeminiService().generate_insight(
        db,
        focus="network",
        facility_id=payload.facility_id,
        medicine_id=payload.medicine_id,
        question=payload.question,
    )
