"""Audit trail and CSV/JSON report export endpoints."""

from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.schemas import AuditLogEntry
from app.repositories.supply_chain_repo import SupplyChainRepository
from app.services.report_service import ReportService

router = APIRouter(tags=["audit-and-reports"])


@router.get("/audit", response_model=list[AuditLogEntry])
def list_audit_history(
    action_type: str | None = Query(default=None, max_length=64),
    entity_type: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[AuditLogEntry]:
    """List immutable audit history across simulated inventory, transfer, and procurement actions."""
    entries = SupplyChainRepository(db).list_audit_logs(
        action_type=action_type,
        entity_type=entity_type,
        limit=limit,
    )
    return [AuditLogEntry.model_validate(e) for e in entries]


@router.get("/reports/export")
def export_report(
    report_type: Literal[
        "overview", "stockouts", "expiry", "redistribution", "procurement", "audit"
    ] = Query(default="overview"),
    export_format: Literal["json", "csv"] = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
) -> Any:
    """Export simulated supply-chain analytics or audit records in JSON or CSV format."""
    service = ReportService(db)
    if export_format == "csv":
        csv_content = service.export_csv(report_type)
        return Response(
            content=csv_content,
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="srotiva_{report_type}_simulated.csv"'
            },
        )
    return service.export_json(report_type)
