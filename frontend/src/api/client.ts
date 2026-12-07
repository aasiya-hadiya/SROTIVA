import type {
  AiAskRequest,
  AiExplainRequest,
  AiInsightResponse,
  AuditLogEntry,
  BatchExpiryAssessment,
  DashboardOverviewResponse,
  DatabaseHealthResponse,
  FacilitySummary,
  HealthResponse,
  InventoryAdjustRequest,
  InventoryAdjustResponse,
  InventoryBatchView,
  MedicineSummary,
  ProcurementOrderCreateRequest,
  ProcurementOrderResponse,
  ProcurementPlanItem,
  RedistributionRecommendation,
  ReportType,
  StockoutPrediction,
  TransferDecisionRequest,
  TransferDispatchRequest,
  TransferProposalCreateRequest,
  TransferProposalResponse,
  TransferReceiptRequest,
} from '../types/supplyChain';

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api/v1';

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

interface FastApiValidationDetail {
  loc?: Array<string | number>;
  msg?: string;
}

function extractErrorMessage(payload: unknown, status: number): string {
  if (payload && typeof payload === 'object' && 'detail' in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) {
      const messages = (detail as FastApiValidationDetail[])
        .map((item) => {
          const field = item.loc ? item.loc[item.loc.length - 1] : '';
          return field ? `${String(field)}: ${item.msg ?? 'Invalid value'}` : item.msg ?? 'Invalid input';
        })
        .filter(Boolean);
      if (messages.length > 0) return messages.join('; ');
    }
  }
  return `Request failed with HTTP ${status}`;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let payload: unknown = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    throw new ApiError(extractErrorMessage(payload, response.status), response.status);
  }

  return response.json() as Promise<T>;
}

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') {
      search.set(key, String(value));
    }
  }
  const encoded = search.toString();
  return encoded ? `?${encoded}` : '';
}

export function fetchApiHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/health', { signal });
}

export function fetchDatabaseHealth(signal?: AbortSignal): Promise<DatabaseHealthResponse> {
  return requestJson<DatabaseHealthResponse>('/health/db', { signal });
}

export function fetchDashboardOverview(signal?: AbortSignal): Promise<DashboardOverviewResponse> {
  return requestJson<DashboardOverviewResponse>('/dashboard/overview', { signal });
}

export function fetchFacilities(signal?: AbortSignal): Promise<FacilitySummary[]> {
  return requestJson<FacilitySummary[]>('/facilities', { signal });
}

export function fetchMedicines(signal?: AbortSignal): Promise<MedicineSummary[]> {
  return requestJson<MedicineSummary[]>('/medicines', { signal });
}

export function fetchInventory(
  filters: { facility_id?: number; medicine_id?: number } = {},
  signal?: AbortSignal,
): Promise<InventoryBatchView[]> {
  return requestJson<InventoryBatchView[]>(`/inventory${buildQuery(filters)}`, { signal });
}

export function adjustInventory(payload: InventoryAdjustRequest): Promise<InventoryAdjustResponse> {
  return requestJson<InventoryAdjustResponse>('/inventory/adjust', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchStockoutAnalytics(
  filters: { facility_id?: number; medicine_id?: number; risk_level?: string } = {},
  signal?: AbortSignal,
): Promise<StockoutPrediction[]> {
  return requestJson<StockoutPrediction[]>(`/analytics/stockouts${buildQuery(filters)}`, { signal });
}

export function fetchExpiryAnalytics(
  filters: { facility_id?: number; medicine_id?: number; expiry_status?: string } = {},
  signal?: AbortSignal,
): Promise<BatchExpiryAssessment[]> {
  return requestJson<BatchExpiryAssessment[]>(`/analytics/expiry${buildQuery(filters)}`, { signal });
}

export function fetchRedistributionRecommendations(
  filters: {
    medicine_id?: number;
    source_facility_id?: number;
    destination_facility_id?: number;
    max_transit_hours?: number;
  } = {},
  signal?: AbortSignal,
): Promise<RedistributionRecommendation[]> {
  return requestJson<RedistributionRecommendation[]>(
    `/analytics/redistribution${buildQuery(filters)}`,
    { signal },
  );
}

export function fetchProcurementPlan(
  filters: {
    facility_id?: number;
    medicine_id?: number;
    urgency?: string;
    only_actionable?: boolean;
  } = {},
  signal?: AbortSignal,
): Promise<ProcurementPlanItem[]> {
  return requestJson<ProcurementPlanItem[]>(`/analytics/procurement${buildQuery(filters)}`, {
    signal,
  });
}

export function fetchTransfers(status?: string, signal?: AbortSignal): Promise<TransferProposalResponse[]> {
  return requestJson<TransferProposalResponse[]>(`/transfers${buildQuery({ status })}`, { signal });
}

export function proposeTransfer(
  payload: TransferProposalCreateRequest,
): Promise<TransferProposalResponse> {
  return requestJson<TransferProposalResponse>('/transfers/propose', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function approveTransfer(
  proposalId: number,
  payload: TransferDecisionRequest,
): Promise<TransferProposalResponse> {
  return requestJson<TransferProposalResponse>(`/transfers/${proposalId}/approve`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function rejectTransfer(
  proposalId: number,
  payload: TransferDecisionRequest,
): Promise<TransferProposalResponse> {
  return requestJson<TransferProposalResponse>(`/transfers/${proposalId}/reject`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function dispatchTransfer(
  proposalId: number,
  payload: TransferDispatchRequest,
): Promise<TransferProposalResponse> {
  return requestJson<TransferProposalResponse>(`/transfers/${proposalId}/dispatch`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function receiveTransfer(
  proposalId: number,
  payload: TransferReceiptRequest,
): Promise<TransferProposalResponse> {
  return requestJson<TransferProposalResponse>(`/transfers/${proposalId}/receive`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchProcurementOrders(
  filters: { facility_id?: number; status?: string } = {},
  signal?: AbortSignal,
): Promise<ProcurementOrderResponse[]> {
  return requestJson<ProcurementOrderResponse[]>(`/procurement/orders${buildQuery(filters)}`, {
    signal,
  });
}

export function createProcurementOrder(
  payload: ProcurementOrderCreateRequest,
): Promise<ProcurementOrderResponse> {
  return requestJson<ProcurementOrderResponse>('/procurement/orders', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function explainWithAi(payload: AiExplainRequest): Promise<AiInsightResponse> {
  return requestJson<AiInsightResponse>('/ai/explain', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function askAiAssistant(payload: AiAskRequest): Promise<AiInsightResponse> {
  return requestJson<AiInsightResponse>('/ai/ask', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function fetchAuditLogs(
  filters: { action_type?: string; entity_type?: string; limit?: number } = {},
  signal?: AbortSignal,
): Promise<AuditLogEntry[]> {
  return requestJson<AuditLogEntry[]>(`/audit${buildQuery(filters)}`, { signal });
}

export async function downloadReportExport(
  reportType: ReportType,
  format: 'json' | 'csv',
): Promise<{ blob: Blob; filename: string }> {
  const query = buildQuery({ report_type: reportType, format });
  const response = await fetch(`${API_BASE_URL}/reports/export${query}`);
  if (!response.ok) {
    let payload: unknown = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    throw new ApiError(extractErrorMessage(payload, response.status), response.status);
  }
  const blob = await response.blob();
  const filename = `srotiva_${reportType}_simulated.${format}`;
  return { blob, filename };
}
