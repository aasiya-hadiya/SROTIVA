"""Pydantic DTOs for API contracts, strict input validation, and health responses."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class HealthResponse(BaseModel):
    """Basic application liveness response."""

    status: str
    app_name: str
    tagline: str
    version: str
    environment: str
    region: str
    currency: str
    is_simulated_dataset: bool = True
    gemini_configured: bool
    gemini_model: str


class DatabaseHealthResponse(BaseModel):
    """Database readiness & dataset count summary (no secrets exposed)."""

    status: str
    database_connected: bool
    persistence_mode: str
    is_simulated_dataset: bool = True
    counts: dict[str, int]


class FacilitySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    facility_type: str
    region: str
    district: str
    latitude: float
    longitude: float
    cold_chain_capable: bool
    default_safety_stock_days: int
    is_simulated: bool


class MedicineSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    generic_name: str
    category: str
    unit: str
    is_essential: bool
    requires_cold_chain: bool
    unit_cost: Decimal
    currency: str
    default_lead_time_days: int
    min_order_qty: int
    is_simulated: bool


class InventoryBatchSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    facility_id: int
    medicine_id: int
    batch_number: str
    quantity_on_hand: int
    reserved_qty: int
    available_qty: int = Field(description="quantity_on_hand minus reserved_qty")
    expiry_date: date
    received_date: date
    unit_cost: Decimal
    currency: str
    is_simulated: bool


class InventoryBatchView(InventoryBatchSummary):
    facility_code: str
    facility_name: str
    medicine_sku: str
    medicine_name: str
    unit: str
    days_to_expiry: int
    expiry_status: str


class InventoryAdjustRequest(BaseModel):
    """Validated simulated inventory adjustment payload."""

    batch_id: int = Field(..., gt=0)
    action: Literal["CONSUME", "RESTOCK", "DISPOSE_EXPIRED", "CORRECTION"]
    quantity: int = Field(..., ge=0, le=1_000_000)
    actor_name: str = Field(..., min_length=2, max_length=80)
    actor_role: str = Field(default="Inventory Manager", min_length=2, max_length=64)
    reason: str = Field(..., min_length=3, max_length=240)

    @field_validator("actor_name", "actor_role", "reason")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank.")
        return cleaned


class InventoryAdjustResponse(BaseModel):
    batch: InventoryBatchSummary
    previous_quantity_on_hand: int
    new_quantity_on_hand: int
    action: str
    simulation_notice: str
    is_simulated: bool = True


class StockoutPredictionSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_sku: str
    medicine_name: str
    unit: str
    total_on_hand_unexpired: int
    reserved_stock: int
    usable_stock: int
    expired_stock: int
    avg_daily_consumption: float
    daily_demand_std: float
    recent_7d_adc: float
    prior_23d_adc: float
    demand_trend_pct: float
    trend_direction: str
    lead_time_days: int
    safety_stock_days: int
    target_coverage_days: int
    days_remaining: float | None
    estimated_stockout_date: date | None
    risk_level: str
    is_stockout_now: bool
    has_active_demand: bool
    forecast_model_name: str
    is_trained_ml_model: bool
    risk_reason: str
    is_simulated: bool = True


class BatchExpiryAssessmentSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    batch_id: int
    batch_number: str
    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_sku: str
    medicine_name: str
    unit: str
    quantity_on_hand: int
    reserved_qty: int
    available_qty: int
    expiry_date: date
    days_to_expiry: int
    expiry_status: str
    avg_daily_consumption: float
    projected_consumable_units: int
    projected_wastage_units: int
    projected_wastage_value: Decimal
    currency: str
    recommended_action: str
    action_reason: str
    is_simulated: bool = True


class RedistributionRecommendationSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source_facility_id: int
    source_facility_code: str
    source_facility_name: str
    destination_facility_id: int
    destination_facility_code: str
    destination_facility_name: str
    medicine_id: int
    medicine_sku: str
    medicine_name: str
    unit: str
    source_batch_id: int
    source_batch_number: str
    source_batch_expiry_date: date
    source_batch_days_to_expiry: int
    feasible_qty: int
    donor_available_before: int
    donor_safety_stock: int
    donor_remaining_after: int
    recipient_usable_before: int
    recipient_pending_inbound: int
    recipient_shortfall: int
    recipient_days_remaining_before: float
    recipient_risk_level: str
    distance_km: float
    estimated_transit_hours: float
    estimated_transfer_value: Decimal
    currency: str
    priority_score: float
    score_breakdown: dict[str, float]
    rationale: str
    constraints_verified: dict[str, Any]
    is_simulated: bool = True


class ProcurementPlanItemSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_sku: str
    medicine_name: str
    unit: str
    usable_stock: int
    inbound_po_qty: int
    approved_inbound_transfer_qty: int
    effective_stock: int
    avg_daily_consumption: float
    daily_demand_std: float
    lead_time_days: int
    lead_time_demand: float
    safety_stock: int
    reorder_point: int
    target_coverage_days: int
    needs_procurement: bool
    recommended_order_qty: int
    urgency: str
    estimated_delivery_date: date
    unit_cost: Decimal
    estimated_total_cost: Decimal
    currency: str
    rationale: str
    is_simulated: bool = True


class DashboardOverviewResponse(BaseModel):
    is_simulated: bool = True
    simulation_notice: str
    currency: str
    forecast_model_name: str
    is_trained_ml_model: bool
    total_facilities: int
    total_medicines: int
    total_active_batches: int
    total_usable_units: int
    total_reserved_units: int
    stockout_risk_counts: dict[str, int]
    expiry_status_counts: dict[str, int]
    projected_wastage_units: int
    projected_wastage_value: Decimal
    feasible_redistribution_count: int
    urgent_procurement_count: int
    standard_procurement_count: int
    estimated_procurement_budget: Decimal
    pending_transfer_proposals: int
    approved_transfers_awaiting_dispatch: int
    dispatched_transfers_in_transit: int
    open_procurement_orders: int
    top_critical_stockouts: list[StockoutPredictionSchema]
    top_expiry_risks: list[BatchExpiryAssessmentSchema]
    top_redistributions: list[RedistributionRecommendationSchema]


class TransferProposalCreateRequest(BaseModel):
    source_facility_id: int = Field(..., gt=0)
    destination_facility_id: int = Field(..., gt=0)
    medicine_id: int = Field(..., gt=0)
    source_batch_id: int = Field(..., gt=0)
    proposed_qty: int = Field(..., gt=0, le=1_000_000)
    created_by: str = Field(..., min_length=2, max_length=80)
    estimated_transit_hours: float = Field(default=4.0, gt=0.0, le=72.0)
    reason: str = Field(
        default="Simulated transfer proposal from redistribution analysis",
        min_length=3,
        max_length=280,
    )


class TransferDecisionRequest(BaseModel):
    actor_name: str = Field(..., min_length=2, max_length=80)
    actor_role: str = Field(default="Supply Chain Coordinator", min_length=2, max_length=64)
    decision_note: str = Field(default="", max_length=280)


class TransferDispatchRequest(BaseModel):
    actor_name: str = Field(..., min_length=2, max_length=80)
    actor_role: str = Field(default="Depot Pharmacist", min_length=2, max_length=64)
    dispatch_note: str = Field(default="Simulated dispatch initiated.", max_length=280)


class TransferReceiptRequest(BaseModel):
    actor_name: str = Field(..., min_length=2, max_length=80)
    actor_role: str = Field(default="Receiving Pharmacist", min_length=2, max_length=64)
    receipt_note: str = Field(default="Simulated delivery verified and received.", max_length=280)


class TransferProposalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    proposal_code: str
    source_facility_id: int
    source_facility_code: str
    source_facility_name: str
    destination_facility_id: int
    destination_facility_code: str
    destination_facility_name: str
    medicine_id: int
    medicine_sku: str
    medicine_name: str
    unit: str
    source_batch_id: int
    source_batch_number: str
    destination_batch_id: int | None
    proposed_qty: int
    status: str
    urgency_score: float
    estimated_transit_hours: float
    donor_safety_stock_snapshot: int
    rationale_json: dict[str, Any]
    is_simulated: bool
    simulation_notice: str
    created_by: str
    created_at: datetime
    reviewed_by: str | None
    reviewed_at: datetime | None
    decision_note: str | None
    dispatched_by: str | None
    dispatched_at: datetime | None
    received_by: str | None
    received_at: datetime | None


class ProcurementOrderCreateRequest(BaseModel):
    facility_id: int = Field(..., gt=0)
    medicine_id: int = Field(..., gt=0)
    ordered_qty: int | None = Field(default=None, gt=0, le=1_000_000)
    status: Literal["DRAFT", "SUBMITTED"] = "SUBMITTED"
    created_by: str = Field(..., min_length=2, max_length=80)
    actor_role: str = Field(default="Procurement Officer", min_length=2, max_length=64)


class ProcurementOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_code: str
    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_sku: str
    medicine_name: str
    unit: str
    recommended_qty: int
    ordered_qty: int
    reorder_point: int
    urgency: str
    estimated_lead_time_days: int
    expected_delivery_date: date
    estimated_total_cost: Decimal
    currency: str
    status: str
    is_simulated: bool
    simulation_notice: str
    created_by: str
    created_at: datetime


class AiExplainRequest(BaseModel):
    focus: Literal["network", "stockout", "expiry", "redistribution", "procurement"] = "network"
    facility_id: int | None = Field(default=None, gt=0)
    medicine_id: int | None = Field(default=None, gt=0)


class AiAskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)
    facility_id: int | None = Field(default=None, gt=0)
    medicine_id: int | None = Field(default=None, gt=0)


class AiInsightResponse(BaseModel):
    focus: str
    provider: Literal["gemini", "deterministic_fallback"]
    model_name: str
    fallback_used: bool
    gemini_status: str
    summary: str
    key_findings: list[str]
    recommended_actions: list[str]
    grounded_metrics: dict[str, Any]
    is_simulated: bool = True
    simulation_notice: str


class AuditLogEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timestamp: datetime
    actor_name: str
    actor_role: str
    action_type: str
    entity_type: str
    entity_id: str
    summary: str
    details_json: dict[str, Any]
    is_simulated: bool
