"""Audit trail retrieval and CSV/JSON export generation."""

import csv
from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal
import io
import json
from typing import Any

from sqlalchemy.orm import Session

from app.repositories.supply_chain_repo import SupplyChainRepository
from app.services.analytics_service import SIMULATION_NOTICE, AnalyticsService


def _json_default(obj: Any) -> Any:
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return str(obj)
    return str(obj)


class ReportService:
    """Provides audit queries and structured CSV/JSON simulated supply-chain exports."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SupplyChainRepository(db)
        self.analytics = AnalyticsService(db)

    def _collect_rows(self, report_type: str) -> list[dict[str, Any]]:
        if report_type == "stockouts":
            return [asdict(item) for item in self.analytics.get_stockouts()]
        if report_type == "expiry":
            return [asdict(item) for item in self.analytics.get_expiry_assessments()]
        if report_type == "redistribution":
            return [asdict(item) for item in self.analytics.get_redistributions()]
        if report_type == "procurement":
            return [asdict(item) for item in self.analytics.get_procurement_plan()]
        if report_type == "audit":
            return [
                {
                    "id": entry.id,
                    "timestamp": entry.timestamp.isoformat(),
                    "actor_name": entry.actor_name,
                    "actor_role": entry.actor_role,
                    "action_type": entry.action_type,
                    "entity_type": entry.entity_type,
                    "entity_id": entry.entity_id,
                    "summary": entry.summary,
                    "details_json": json.dumps(entry.details_json, default=_json_default),
                    "is_simulated": entry.is_simulated,
                }
                for entry in self.repo.list_audit_logs(limit=500)
            ]
        # overview
        overview = self.analytics.get_dashboard_overview()
        return [overview.model_dump(mode="json")]

    def export_json(self, report_type: str) -> dict[str, Any]:
        rows = self._collect_rows(report_type)
        serialized_rows = json.loads(json.dumps(rows, default=_json_default))
        return {
            "report_type": report_type,
            "is_simulated": True,
            "simulation_notice": SIMULATION_NOTICE,
            "currency": "INR",
            "record_count": len(serialized_rows),
            "records": serialized_rows,
        }

    def export_csv(self, report_type: str) -> str:
        rows = self._collect_rows(report_type)
        output = io.StringIO()
        if not rows:
            output.write("is_simulated,message\nTrue,No simulated records available.\n")
            return output.getvalue()

        flat_rows: list[dict[str, Any]] = []
        for row in rows:
            flat_row: dict[str, Any] = {}
            for k, v in row.items():
                if isinstance(v, (dict, list)):
                    flat_row[k] = json.dumps(v, default=_json_default)
                else:
                    flat_row[k] = _json_default(v) if isinstance(v, (date, datetime, Decimal)) else v
            flat_rows.append(flat_row)

        fieldnames = list(flat_rows[0].keys())
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(flat_rows)
        return output.getvalue()
