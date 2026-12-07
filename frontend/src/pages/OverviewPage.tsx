import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  ArrowLeftRight,
  Boxes,
  Building2,
  ClockAlert,
  Pill,
  RefreshCw,
  ShoppingCart,
  Sparkles,
} from 'lucide-react';
import { fetchDashboardOverview, fetchInventory, fetchTransfers } from '../api/client';
import {
  EmptyState,
  ErrorAlert,
  ExpiryBadge,
  ExpiryStatusChart,
  FacilityInventoryComparisonChart,
  KpiCard,
  LoadingState,
  RiskBadge,
  SimulationBanner,
  StockoutRiskChart,
  TransferStatusBadge,
  type RouteId,
} from '../components';
import type {
  DashboardOverviewResponse,
  InventoryBatchView,
  TransferProposalResponse,
} from '../types/supplyChain';
import { formatDate, formatDateTime, formatInr, formatNumber } from '../utils/formatters';

interface OverviewPageProps {
  onNavigate: (route: RouteId) => void;
  onOverviewLoaded?: (overview: DashboardOverviewResponse) => void;
}

export function OverviewPage({ onNavigate, onOverviewLoaded }: OverviewPageProps) {
  const [overview, setOverview] = useState<DashboardOverviewResponse | null>(null);
  const [transfers, setTransfers] = useState<TransferProposalResponse[]>([]);
  const [inventoryBatches, setInventoryBatches] = useState<InventoryBatchView[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [overviewData, transferData, inventoryData] = await Promise.all([
        fetchDashboardOverview(signal),
        fetchTransfers(undefined, signal),
        fetchInventory({}, signal),
      ]);
      setOverview(overviewData);
      setTransfers(transferData.slice(0, 6));
      setInventoryBatches(inventoryData);
      onOverviewLoaded?.(overviewData);
    } catch (err) {
      if ((err as { name?: string }).name === 'AbortError') return;
      setError(err instanceof Error ? err.message : 'Unable to load dashboard overview.');
    } finally {
      setLoading(false);
    }
  }, [onOverviewLoaded]);

  useEffect(() => {
    const controller = new AbortController();
    void loadData(controller.signal);
    return () => controller.abort();
  }, [loadData]);

  if (loading) return <LoadingState message="Loading network supply-chain intelligence..." />;
  if (error) return <ErrorAlert message={error} onRetry={() => void loadData()} />;
  if (!overview) {
    return (
      <EmptyState
        title="No supply-chain overview available"
        description="The backend returned an empty overview payload."
        actionLabel="Reload"
        onAction={() => void loadData()}
      />
    );
  }

  const criticalHighCount =
    overview.stockout_risk_counts.CRITICAL + overview.stockout_risk_counts.HIGH;
  const expiringOrExpiredBatches =
    overview.expiry_status_counts.EXPIRED +
    overview.expiry_status_counts.CRITICAL +
    overview.expiry_status_counts.WARNING;
  const totalProcurementActions =
    overview.urgent_procurement_count + overview.standard_procurement_count;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <SimulationBanner notice={overview.simulation_notice} />
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onNavigate('ai-assistant')}
            className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-[#0f2744] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#091a30]"
          >
            <Sparkles className="h-4 w-4 text-teal-300" aria-hidden="true" />
            Ask AI Assistant
          </button>
          <button
            type="button"
            onClick={() => void loadData()}
            className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </button>
        </div>
      </div>

      {/* Primary KPI Grid */}
      <section aria-label="Key Supply-Chain Metrics" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Healthcare Facilities"
          value={formatNumber(overview.total_facilities)}
          subtext={`${formatNumber(overview.total_active_batches)} active stock batches`}
          icon={Building2}
          tone="navy"
          actionLabel="View inventory"
          onAction={() => onNavigate('inventory')}
        />
        <KpiCard
          label="Essential Medicines"
          value={formatNumber(overview.total_medicines)}
          subtext={`${formatNumber(overview.total_usable_units)} usable · ${formatNumber(overview.total_reserved_units)} reserved`}
          icon={Pill}
          tone="teal"
          actionLabel="Browse stock"
          onAction={() => onNavigate('inventory')}
        />
        <KpiCard
          label="Critical & High Stockouts"
          value={formatNumber(criticalHighCount)}
          subtext={`${overview.stockout_risk_counts.CRITICAL} critical · ${overview.stockout_risk_counts.HIGH} high risk`}
          icon={Activity}
          tone="rose"
          actionLabel="Stockout analysis"
          onAction={() => onNavigate('stockouts')}
        />
        <KpiCard
          label="Expiry Wastage Exposure"
          value={formatInr(overview.projected_wastage_value)}
          subtext={`${formatNumber(expiringOrExpiredBatches)} batches ≤60d · ${formatNumber(overview.projected_wastage_units)} units at risk`}
          icon={ClockAlert}
          tone="amber"
          actionLabel="Expiry monitor"
          onAction={() => onNavigate('expiry')}
        />
      </section>

      {/* Secondary Action KPIs */}
      <section aria-label="Operational Queues" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <KpiCard
          label="Redistribution Opportunities"
          value={formatNumber(overview.feasible_redistribution_count)}
          subtext={`${overview.pending_transfer_proposals} pending approval · ${overview.approved_transfers_awaiting_dispatch} awaiting dispatch`}
          icon={ArrowLeftRight}
          tone="teal"
          actionLabel="Open redistribution"
          onAction={() => onNavigate('redistribution')}
        />
        <KpiCard
          label="Procurement Recommendations"
          value={formatNumber(totalProcurementActions)}
          subtext={`${overview.urgent_procurement_count} urgent · Est. ${formatInr(overview.estimated_procurement_budget)}`}
          icon={ShoppingCart}
          tone="navy"
          actionLabel="Plan orders"
          onAction={() => onNavigate('procurement')}
        />
        <KpiCard
          label="Active Forecast Baseline"
          value={overview.is_trained_ml_model ? 'Trained ML' : '30d Moving Avg'}
          subtext={`Model: ${overview.forecast_model_name} (deterministic)`}
          icon={Boxes}
          tone="emerald"
          actionLabel="Export reports"
          onAction={() => onNavigate('audit-reports')}
        />
      </section>

      {/* Visual Risk Summaries */}
      <section className="grid gap-6 lg:grid-cols-2">
        <StockoutRiskChart counts={overview.stockout_risk_counts} />
        <ExpiryStatusChart counts={overview.expiry_status_counts} />
      </section>

      <FacilityInventoryComparisonChart
        batches={inventoryBatches}
        title="Facility-Wise Inventory Comparison (Top Facilities)"
      />

      {/* Priority Alerts & Recent Activity */}
      <section className="grid gap-6 xl:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <h2 className="text-base font-semibold text-[#0f2744]">Priority Stockout Alerts</h2>
            <button
              type="button"
              onClick={() => onNavigate('stockouts')}
              className="text-xs font-semibold text-teal-700 hover:text-teal-900"
            >
              View all &rarr;
            </button>
          </div>
          {overview.top_critical_stockouts.length === 0 ? (
            <p className="mt-4 text-sm text-slate-600">No urgent stockout alerts detected.</p>
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {overview.top_critical_stockouts.map((item) => (
                <li
                  key={`${item.facility_id}-${item.medicine_id}`}
                  className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
                >
                  <div className="min-w-0">
                    <div className="font-semibold text-slate-900">{item.medicine_name}</div>
                    <div className="text-xs text-slate-600">
                      {item.facility_name} · {formatNumber(item.usable_stock)} {item.unit} usable ·{' '}
                      {item.avg_daily_consumption}/day
                    </div>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <div className="text-right text-xs">
                      <div className="font-semibold text-slate-900">
                        {item.days_remaining !== null ? `${item.days_remaining}d left` : 'No demand'}
                      </div>
                      <div className="text-slate-500">
                        {item.estimated_stockout_date ? formatDate(item.estimated_stockout_date) : '—'}
                      </div>
                    </div>
                    <RiskBadge level={item.risk_level} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <h2 className="text-base font-semibold text-[#0f2744]">Priority Expiry Alerts</h2>
            <button
              type="button"
              onClick={() => onNavigate('expiry')}
              className="text-xs font-semibold text-teal-700 hover:text-teal-900"
            >
              View all &rarr;
            </button>
          </div>
          {overview.top_expiry_risks.length === 0 ? (
            <p className="mt-4 text-sm text-slate-600">No immediate expiry wastage risks.</p>
          ) : (
            <ul className="mt-3 divide-y divide-slate-100">
              {overview.top_expiry_risks.map((batch) => (
                <li
                  key={batch.batch_id}
                  className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
                >
                  <div className="min-w-0">
                    <div className="font-semibold text-slate-900">
                      {batch.medicine_name}{' '}
                      <span className="font-mono text-xs text-slate-500">({batch.batch_number})</span>
                    </div>
                    <div className="text-xs text-slate-600">
                      {batch.facility_name} · Wastage risk: {formatNumber(batch.projected_wastage_units)}{' '}
                      {batch.unit} ({formatInr(batch.projected_wastage_value)})
                    </div>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <span className="text-xs font-semibold text-slate-700">
                      {batch.days_to_expiry <= 0 ? 'Expired' : `${batch.days_to_expiry}d left`}
                    </span>
                    <ExpiryBadge status={batch.expiry_status} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      {/* Recent Simulated Transfer Activity */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-base font-semibold text-[#0f2744]">Recent Simulated Transfer Activity</h2>
            <p className="text-xs text-slate-500">
              Multi-stage workflow: PROPOSED &rarr; APPROVED (reserves stock) &rarr; DISPATCHED &rarr; RECEIVED
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('redistribution')}
            className="text-xs font-semibold text-teal-700 hover:text-teal-900"
          >
            Manage transfers &rarr;
          </button>
        </div>
        {transfers.length === 0 ? (
          <p className="mt-4 text-sm text-slate-600">No transfer proposals recorded yet.</p>
        ) : (
          <ul className="mt-3 divide-y divide-slate-100">
            {transfers.map((tr) => (
              <li key={tr.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
                <div>
                  <div className="font-semibold text-slate-900">
                    <span className="font-mono text-xs text-teal-800">{tr.proposal_code}</span> ·{' '}
                    {tr.medicine_name} ({formatNumber(tr.proposed_qty)} {tr.unit})
                  </div>
                  <div className="text-xs text-slate-600">
                    {tr.source_facility_name} &rarr; {tr.destination_facility_name} · Created{' '}
                    {formatDateTime(tr.created_at)}
                  </div>
                </div>
                <TransferStatusBadge status={tr.status} />
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
