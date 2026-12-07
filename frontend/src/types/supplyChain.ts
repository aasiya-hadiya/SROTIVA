export type StockoutRiskLevel = 'CRITICAL' | 'HIGH' | 'MODERATE' | 'LOW';
export type ExpiryStatus = 'EXPIRED' | 'CRITICAL' | 'WARNING' | 'WATCH' | 'HEALTHY';
export type TransferStatus =
  | 'PROPOSED'
  | 'APPROVED'
  | 'DISPATCHED'
  | 'RECEIVED'
  | 'REJECTED'
  | 'CANCELLED';
export type ProcurementUrgency = 'URGENT' | 'STANDARD' | 'NOT_NEEDED';
export type InventoryAdjustAction = 'CONSUME' | 'RESTOCK' | 'DISPOSE_EXPIRED' | 'CORRECTION';
export type AiFocus = 'network' | 'stockout' | 'expiry' | 'redistribution' | 'procurement';
export type ReportType =
  | 'overview'
  | 'stockouts'
  | 'expiry'
  | 'redistribution'
  | 'procurement'
  | 'audit';

export interface HealthResponse {
  status: string;
  app_name: string;
  tagline: string;
  version: string;
  environment: string;
  region: string;
  currency: string;
  is_simulated_dataset: boolean;
  gemini_configured: boolean;
  gemini_model: string;
}

export interface DatabaseHealthResponse {
  status: string;
  database_connected: boolean;
  persistence_mode: string;
  is_simulated_dataset: boolean;
  counts: Record<string, number>;
}

export interface FacilitySummary {
  id: number;
  code: string;
  name: string;
  facility_type: string;
  region: string;
  district: string;
  latitude: number;
  longitude: number;
  cold_chain_capable: boolean;
  default_safety_stock_days: number;
  is_simulated: boolean;
}

export interface MedicineSummary {
  id: number;
  sku: string;
  name: string;
  generic_name: string;
  category: string;
  unit: string;
  is_essential: boolean;
  requires_cold_chain: boolean;
  unit_cost: string;
  currency: string;
  default_lead_time_days: intLike;
  min_order_qty: number;
  is_simulated: boolean;
}

type intLike = number;

export interface InventoryBatchSummary {
  id: number;
  facility_id: number;
  medicine_id: number;
  batch_number: string;
  quantity_on_hand: number;
  reserved_qty: number;
  available_qty: number;
  expiry_date: string;
  received_date: string;
  unit_cost: string;
  currency: string;
  is_simulated: boolean;
}

export interface InventoryBatchView extends InventoryBatchSummary {
  facility_code: string;
  facility_name: string;
  medicine_sku: string;
  medicine_name: string;
  unit: string;
  days_to_expiry: number;
  expiry_status: ExpiryStatus;
}

export interface InventoryAdjustRequest {
  batch_id: number;
  action: InventoryAdjustAction;
  quantity: number;
  actor_name: string;
  actor_role?: string;
  reason: string;
}

export interface InventoryAdjustResponse {
  batch: InventoryBatchSummary;
  previous_quantity_on_hand: number;
  new_quantity_on_hand: number;
  action: InventoryAdjustAction;
  simulation_notice: string;
  is_simulated: boolean;
}

export interface StockoutPrediction {
  facility_id: number;
  facility_code: string;
  facility_name: string;
  medicine_id: number;
  medicine_sku: string;
  medicine_name: string;
  unit: string;
  total_on_hand_unexpired: number;
  reserved_stock: number;
  usable_stock: number;
  expired_stock: number;
  avg_daily_consumption: number;
  daily_demand_std: number;
  recent_7d_adc: number;
  prior_23d_adc: number;
  demand_trend_pct: number;
  trend_direction: string;
  lead_time_days: number;
  safety_stock_days: number;
  target_coverage_days: number;
  days_remaining: number | null;
  estimated_stockout_date: string | null;
  risk_level: StockoutRiskLevel;
  is_stockout_now: boolean;
  has_active_demand: boolean;
  forecast_model_name: string;
  is_trained_ml_model: boolean;
  risk_reason: string;
  is_simulated: boolean;
}

export interface BatchExpiryAssessment {
  batch_id: number;
  batch_number: string;
  facility_id: number;
  facility_code: string;
  facility_name: string;
  medicine_id: number;
  medicine_sku: string;
  medicine_name: string;
  unit: string;
  quantity_on_hand: number;
  reserved_qty: number;
  available_qty: number;
  expiry_date: string;
  days_to_expiry: number;
  expiry_status: ExpiryStatus;
  avg_daily_consumption: number;
  projected_consumable_units: number;
  projected_wastage_units: number;
  projected_wastage_value: string;
  currency: string;
  recommended_action: string;
  action_reason: string;
  is_simulated: boolean;
}

export interface RedistributionRecommendation {
  source_facility_id: number;
  source_facility_code: string;
  source_facility_name: string;
  destination_facility_id: number;
  destination_facility_code: string;
  destination_facility_name: string;
  medicine_id: number;
  medicine_sku: string;
  medicine_name: string;
  unit: string;
  source_batch_id: number;
  source_batch_number: string;
  source_batch_expiry_date: string;
  source_batch_days_to_expiry: number;
  feasible_qty: number;
  donor_available_before: number;
  donor_safety_stock: number;
  donor_remaining_after: number;
  recipient_usable_before: number;
  recipient_pending_inbound: number;
  recipient_shortfall: number;
  recipient_days_remaining_before: number;
  recipient_risk_level: StockoutRiskLevel;
  distance_km: number;
  estimated_transit_hours: number;
  estimated_transfer_value: string;
  currency: string;
  priority_score: number;
  score_breakdown: Record<string, number>;
  rationale: string;
  constraints_verified: Record<string, boolean>;
  is_simulated: boolean;
}

export interface ProcurementPlanItem {
  facility_id: number;
  facility_code: string;
  facility_name: string;
  medicine_id: number;
  medicine_sku: string;
  medicine_name: string;
  unit: string;
  usable_stock: number;
  inbound_po_qty: number;
  approved_inbound_transfer_qty: number;
  effective_stock: number;
  avg_daily_consumption: number;
  daily_demand_std: number;
  lead_time_days: number;
  lead_time_demand: number;
  safety_stock: number;
  reorder_point: number;
  target_coverage_days: number;
  needs_procurement: boolean;
  recommended_order_qty: number;
  urgency: ProcurementUrgency;
  estimated_delivery_date: string;
  unit_cost: string;
  estimated_total_cost: string;
  currency: string;
  rationale: string;
  is_simulated: boolean;
}

export interface DashboardOverviewResponse {
  is_simulated: boolean;
  simulation_notice: string;
  currency: string;
  forecast_model_name: string;
  is_trained_ml_model: boolean;
  total_facilities: number;
  total_medicines: number;
  total_active_batches: number;
  total_usable_units: number;
  total_reserved_units: number;
  stockout_risk_counts: Record<StockoutRiskLevel, number>;
  expiry_status_counts: Record<ExpiryStatus, number>;
  projected_wastage_units: number;
  projected_wastage_value: string;
  feasible_redistribution_count: number;
  urgent_procurement_count: number;
  standard_procurement_count: number;
  estimated_procurement_budget: string;
  pending_transfer_proposals: number;
  approved_transfers_awaiting_dispatch: number;
  dispatched_transfers_in_transit: number;
  open_procurement_orders: number;
  top_critical_stockouts: StockoutPrediction[];
  top_expiry_risks: BatchExpiryAssessment[];
  top_redistributions: RedistributionRecommendation[];
}

export interface TransferProposalCreateRequest {
  source_facility_id: number;
  destination_facility_id: number;
  medicine_id: number;
  source_batch_id: number;
  proposed_qty: number;
  created_by: string;
  estimated_transit_hours?: number;
  reason?: string;
}

export interface TransferDecisionRequest {
  actor_name: string;
  actor_role?: string;
  decision_note?: string;
}

export interface TransferDispatchRequest {
  actor_name: string;
  actor_role?: string;
  dispatch_note?: string;
}

export interface TransferReceiptRequest {
  actor_name: string;
  actor_role?: string;
  receipt_note?: string;
}

export interface TransferProposalResponse {
  id: number;
  proposal_code: string;
  source_facility_id: number;
  source_facility_code: string;
  source_facility_name: string;
  destination_facility_id: number;
  destination_facility_code: string;
  destination_facility_name: string;
  medicine_id: number;
  medicine_sku: string;
  medicine_name: string;
  unit: string;
  source_batch_id: number;
  source_batch_number: string;
  destination_batch_id: number | null;
  proposed_qty: number;
  status: TransferStatus;
  urgency_score: number;
  estimated_transit_hours: number;
  donor_safety_stock_snapshot: number;
  rationale_json: Record<string, unknown>;
  is_simulated: boolean;
  simulation_notice: string;
  created_by: string;
  created_at: string;
  reviewed_by: string | null;
  reviewed_at: string | null;
  decision_note: string | null;
  dispatched_by: string | null;
  dispatched_at: string | null;
  received_by: string | null;
  received_at: string | null;
}

export interface ProcurementOrderCreateRequest {
  facility_id: number;
  medicine_id: number;
  ordered_qty?: number;
  status?: 'DRAFT' | 'SUBMITTED';
  created_by: string;
  actor_role?: string;
}

export interface ProcurementOrderResponse {
  id: number;
  order_code: string;
  facility_id: number;
  facility_code: string;
  facility_name: string;
  medicine_id: number;
  medicine_sku: string;
  medicine_name: string;
  unit: string;
  recommended_qty: number;
  ordered_qty: number;
  reorder_point: number;
  urgency: string;
  estimated_lead_time_days: number;
  expected_delivery_date: string;
  estimated_total_cost: string;
  currency: string;
  status: string;
  is_simulated: boolean;
  simulation_notice: string;
  created_by: string;
  created_at: string;
}

export interface AiExplainRequest {
  focus: AiFocus;
  facility_id?: number;
  medicine_id?: number;
}

export interface AiAskRequest {
  question: string;
  facility_id?: number;
  medicine_id?: number;
}

export interface AiInsightResponse {
  focus: string;
  provider: 'gemini' | 'deterministic_fallback';
  model_name: string;
  fallback_used: boolean;
  gemini_status: string;
  summary: string;
  key_findings: string[];
  recommended_actions: string[];
  grounded_metrics: Record<string, unknown>;
  is_simulated: boolean;
  simulation_notice: string;
}

export interface AuditLogEntry {
  id: number;
  timestamp: string;
  actor_name: string;
  actor_role: string;
  action_type: string;
  entity_type: string;
  entity_id: string;
  summary: string;
  details_json: Record<string, unknown>;
  is_simulated: boolean;
}
