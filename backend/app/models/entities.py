"""Database-independent SQLAlchemy 2.0 ORM entities for SROTIVA."""

from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


class FacilityType(StrEnum):
    REGIONAL_DEPOT = "REGIONAL_DEPOT"
    TERTIARY_HOSPITAL = "TERTIARY_HOSPITAL"
    DISTRICT_HOSPITAL = "DISTRICT_HOSPITAL"
    PHC = "PHC"


class TransferStatus(StrEnum):
    PROPOSED = "PROPOSED"
    APPROVED = "APPROVED"
    DISPATCHED = "DISPATCHED"
    RECEIVED = "RECEIVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class ProcurementUrgency(StrEnum):
    URGENT = "URGENT"
    STANDARD = "STANDARD"


class ProcurementStatus(StrEnum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    RECEIVED = "RECEIVED"
    CANCELLED = "CANCELLED"


class Facility(Base):
    """Simulated healthcare facility or medical supply depot."""

    __tablename__ = "facilities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    facility_type: Mapped[str] = mapped_column(String(32), nullable=False)
    region: Mapped[str] = mapped_column(String(80), nullable=False)
    district: Mapped[str] = mapped_column(String(80), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    cold_chain_capable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    default_safety_stock_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    batches: Mapped[list["InventoryBatch"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan"
    )
    policies: Mapped[list["FacilityMedicinePolicy"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan"
    )


class Medicine(Base):
    """Essential medicine catalog item with consistent INR costing."""

    __tablename__ = "medicines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    generic_name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    is_essential: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    requires_cold_chain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    default_lead_time_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    min_order_qty: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    batches: Mapped[list["InventoryBatch"]] = relationship(
        back_populates="medicine", cascade="all, delete-orphan"
    )


class InventoryBatch(Base):
    """Batch-level stock tracking including reservation state for approved transfers."""

    __tablename__ = "inventory_batches"
    __table_args__ = (
        CheckConstraint("quantity_on_hand >= 0", name="ck_batch_qty_non_negative"),
        CheckConstraint("reserved_qty >= 0", name="ck_batch_reserved_non_negative"),
        CheckConstraint("reserved_qty <= quantity_on_hand", name="ck_batch_reserved_lte_qty"),
        UniqueConstraint("facility_id", "batch_number", name="uq_facility_batch_number"),
        Index("ix_batch_facility_medicine", "facility_id", "medicine_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False)
    batch_number: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity_on_hand: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_qty: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    received_date: Mapped[date] = mapped_column(Date, nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    facility: Mapped["Facility"] = relationship(back_populates="batches")
    medicine: Mapped["Medicine"] = relationship(back_populates="batches")

    @property
    def available_qty(self) -> int:
        """Unreserved stock available for consumption or new redistribution."""
        return max(0, self.quantity_on_hand - self.reserved_qty)


class ConsumptionRecord(Base):
    """Daily historical medicine consumption per facility (no patient PII)."""

    __tablename__ = "consumption_records"
    __table_args__ = (
        CheckConstraint("units_consumed >= 0", name="ck_consumption_non_negative"),
        UniqueConstraint(
            "facility_id",
            "medicine_id",
            "consumption_date",
            name="uq_consumption_facility_med_date",
        ),
        Index("ix_consumption_facility_med_date", "facility_id", "medicine_id", "consumption_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False)
    consumption_date: Mapped[date] = mapped_column(Date, nullable=False)
    units_consumed: Mapped[int] = mapped_column(Integer, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class FacilityMedicinePolicy(Base):
    """Lead time, safety stock, and coverage targets per facility-medicine pair."""

    __tablename__ = "facility_medicine_policies"
    __table_args__ = (
        UniqueConstraint("facility_id", "medicine_id", name="uq_policy_facility_medicine"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    safety_stock_days: Mapped[int] = mapped_column(Integer, nullable=False)
    target_coverage_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    facility: Mapped["Facility"] = relationship(back_populates="policies")
    medicine: Mapped["Medicine"] = relationship()


class TransferProposal(Base):
    """Simulated multi-stage redistribution workflow (never implies real-world movement)."""

    __tablename__ = "transfer_proposals"
    __table_args__ = (
        CheckConstraint("proposed_qty > 0", name="ck_transfer_qty_positive"),
        CheckConstraint(
            "source_facility_id != destination_facility_id",
            name="ck_transfer_distinct_facilities",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    proposal_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    source_facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False
    )
    destination_facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False
    )
    medicine_id: Mapped[int] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )
    source_batch_id: Mapped[int] = mapped_column(
        ForeignKey("inventory_batches.id", ondelete="RESTRICT"), nullable=False
    )
    destination_batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("inventory_batches.id", ondelete="SET NULL"), nullable=True
    )
    proposed_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=TransferStatus.PROPOSED.value, nullable=False, index=True
    )
    urgency_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    estimated_transit_hours: Mapped[float] = mapped_column(Float, default=4.0, nullable=False)
    donor_safety_stock_snapshot: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rationale_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_by: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    dispatched_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProcurementOrder(Base):
    """Simulated procurement purchase order based on ROP & lead-time calculations."""

    __tablename__ = "procurement_orders"
    __table_args__ = (
        CheckConstraint("ordered_qty > 0", name="ck_po_ordered_qty_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="RESTRICT"), nullable=False
    )
    medicine_id: Mapped[int] = mapped_column(
        ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False
    )
    recommended_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    ordered_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    reorder_point: Mapped[int] = mapped_column(Integer, nullable=False)
    urgency: Mapped[str] = mapped_column(
        String(24), default=ProcurementUrgency.STANDARD.value, nullable=False
    )
    estimated_lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_delivery_date: Mapped[date] = mapped_column(Date, nullable=False)
    estimated_total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=ProcurementStatus.SUBMITTED.value, nullable=False, index=True
    )
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AuditLog(Base):
    """Immutable audit trail for all simulated governance and inventory actions."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    actor_name: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(64), nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    summary: Mapped[str] = mapped_column(String(280), nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
