"""Simulated procurement order management grounded in deterministic ROP calculations."""

from datetime import date
from decimal import Decimal

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analytics.common import summarize_inbound_procurement, summarize_inbound_transfers
from app.analytics.forecasting import MovingAverageForecaster
from app.analytics.procurement import analyze_procurement_for_pair
from app.models.entities import ProcurementOrder
from app.models.schemas import ProcurementOrderCreateRequest, ProcurementOrderResponse
from app.repositories.supply_chain_repo import SupplyChainRepository
from app.services.analytics_service import SIMULATION_NOTICE
from app.services.exceptions import NotFoundError


class ProcurementService:
    """Creates and lists simulated procurement orders without auto-purchasing."""

    def __init__(self, db: Session, reference_date: date | None = None) -> None:
        self.db = db
        self.repo = SupplyChainRepository(db)
        self.reference_date = reference_date
        self.forecaster = MovingAverageForecaster(window_days=30)

    def _to_response(self, order: ProcurementOrder) -> ProcurementOrderResponse:
        fac_map = {f.id: f for f in self.repo.list_facilities()}
        med_map = {m.id: m for m in self.repo.list_medicines()}
        fac = fac_map[order.facility_id]
        med = med_map[order.medicine_id]
        return ProcurementOrderResponse(
            id=order.id,
            order_code=order.order_code,
            facility_id=order.facility_id,
            facility_code=fac.code,
            facility_name=fac.name,
            medicine_id=order.medicine_id,
            medicine_sku=med.sku,
            medicine_name=med.name,
            unit=med.unit,
            recommended_qty=order.recommended_qty,
            ordered_qty=order.ordered_qty,
            reorder_point=order.reorder_point,
            urgency=order.urgency,
            estimated_lead_time_days=order.estimated_lead_time_days,
            expected_delivery_date=order.expected_delivery_date,
            estimated_total_cost=order.estimated_total_cost,
            currency=order.currency,
            status=order.status,
            is_simulated=order.is_simulated,
            simulation_notice=SIMULATION_NOTICE,
            created_by=order.created_by,
            created_at=order.created_at,
        )

    def list_orders(
        self, *, facility_id: int | None = None, status: str | None = None
    ) -> list[ProcurementOrderResponse]:
        orders = self.repo.list_procurement_orders(
            facility_id=facility_id,
            status=status.upper() if status else None,
        )
        return [self._to_response(o) for o in orders]

    def create_order(self, payload: ProcurementOrderCreateRequest) -> ProcurementOrderResponse:
        """Create a simulated purchase order anchored to deterministic ROP math."""
        fac = self.repo.get_facility(payload.facility_id)
        med = self.repo.get_medicine(payload.medicine_id)
        if fac is None:
            raise NotFoundError(f"Facility {payload.facility_id} not found.")
        if med is None:
            raise NotFoundError(f"Medicine {payload.medicine_id} not found.")

        batches = self.repo.list_batches(facility_id=fac.id, medicine_id=med.id)
        records = self.repo.list_consumption_records(facility_id=fac.id, medicine_id=med.id)
        series = pd.Series([r.units_consumed for r in records], dtype=float)
        policy = self.repo.get_policy(fac.id, med.id)

        inbound_po = summarize_inbound_procurement(
            self.repo.list_procurement_orders(facility_id=fac.id)
        ).get((fac.id, med.id), 0)
        inbound_tr = summarize_inbound_transfers(self.repo.list_transfer_proposals()).get(
            (fac.id, med.id), 0
        )

        calc = analyze_procurement_for_pair(
            facility=fac,
            medicine=med,
            batches=batches,
            consumption_series=series,
            policy=policy,
            inbound_po_qty=inbound_po,
            approved_inbound_transfer_qty=inbound_tr,
            reference_date=self.reference_date,
            forecaster=self.forecaster,
        )

        chosen_qty = payload.ordered_qty or max(calc.recommended_order_qty, med.min_order_qty)
        total_cost = (Decimal(chosen_qty) * med.unit_cost).quantize(Decimal("0.01"))
        urgency = calc.urgency if calc.urgency != "NOT_NEEDED" else "STANDARD"

        next_num = (self.db.scalar(select(func.max(ProcurementOrder.id))) or 0) + 1
        order_code = f"SIM-PO-{next_num:04d}"

        order = ProcurementOrder(
            order_code=order_code,
            facility_id=fac.id,
            medicine_id=med.id,
            recommended_qty=calc.recommended_order_qty,
            ordered_qty=chosen_qty,
            reorder_point=calc.reorder_point,
            urgency=urgency,
            estimated_lead_time_days=calc.lead_time_days,
            expected_delivery_date=calc.estimated_delivery_date,
            estimated_total_cost=total_cost,
            currency=med.currency,
            status=payload.status,
            is_simulated=True,
            created_by=payload.created_by.strip(),
        )
        self.db.add(order)
        self.db.flush()

        self.repo.add_audit_log(
            actor_name=payload.created_by.strip(),
            actor_role=payload.actor_role.strip(),
            action_type="PROCUREMENT_CREATED",
            entity_type="PROCUREMENT_ORDER",
            entity_id=order.order_code,
            summary=(
                f"Created simulated procurement order {order.order_code} ({order.status}): "
                f"{chosen_qty} {med.unit} of {med.name} for {fac.code} "
                f"(Est. {total_cost} {med.currency}, ETA {calc.estimated_delivery_date.isoformat()})."
            ),
            details_json={
                "order_id": order.id,
                "facility_code": fac.code,
                "medicine_sku": med.sku,
                "recommended_qty": calc.recommended_order_qty,
                "ordered_qty": chosen_qty,
                "reorder_point": calc.reorder_point,
                "estimated_total_cost": str(total_cost),
                "currency": med.currency,
                "status": order.status,
                "is_simulated": True,
            },
        )
        self.db.commit()
        self.db.refresh(order)
        return self._to_response(order)
