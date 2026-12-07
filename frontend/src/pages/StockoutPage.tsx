import { useCallback, useEffect, useId, useMemo, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { fetchFacilities, fetchStockoutAnalytics } from '../api/client';
import {
  ConsumptionTrendAreaChart,
  DataTable,
  EmptyState,
  ErrorAlert,
  LoadingState,
  RiskBadge,
  SimulationBanner,
  StockRunwayChart,
  StockVsDemandAreaChart,
  type TableColumn,
} from '../components';
import type { FacilitySummary, StockoutPrediction } from '../types/supplyChain';
import { formatDate, formatNumber } from '../utils/formatters';

export function StockoutPage({ globalSearch }: { globalSearch: string }) {
  const [items, setItems] = useState<StockoutPrediction[]>([]);
  const [facilities, setFacilities] = useState<FacilitySummary[]>([]);
  const [facilityFilter, setFacilityFilter] = useState('');
  const [riskFilter, setRiskFilter] = useState('');
  const [sortKey, setSortKey] = useState<string>('daysRemaining');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const facId = useId();
  const riskId = useId();

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [stockData, facData] = await Promise.all([
        fetchStockoutAnalytics({}, signal),
        fetchFacilities(signal),
      ]);
      setItems(stockData);
      setFacilities(facData);
    } catch (err) {
      if ((err as { name?: string }).name === 'AbortError') return;
      setError(err instanceof Error ? err.message : 'Unable to load stockout analytics.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadData(controller.signal);
    return () => controller.abort();
  }, [loadData]);

  const filteredAndSorted = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    const filtered = items.filter((item) => {
      if (facilityFilter && String(item.facility_id) !== facilityFilter) return false;
      if (riskFilter && item.risk_level !== riskFilter) return false;
      if (q) {
        const hay = `${item.facility_name} ${item.facility_code} ${item.medicine_name} ${item.medicine_sku}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const sorted = [...filtered];
    sorted.sort((a, b) => {
      let va: number | string = 0;
      let vb: number | string = 0;
      if (sortKey === 'usable') {
        va = a.usable_stock;
        vb = b.usable_stock;
      } else if (sortKey === 'adc') {
        va = a.avg_daily_consumption;
        vb = b.avg_daily_consumption;
      } else if (sortKey === 'leadTime') {
        va = a.lead_time_days;
        vb = b.lead_time_days;
      } else {
        va = a.days_remaining ?? 999999;
        vb = b.days_remaining ?? 999999;
      }
      if (va < vb) return sortDir === 'asc' ? -1 : 1;
      if (va > vb) return sortDir === 'asc' ? 1 : -1;
      return 0;
    });
    return sorted;
  }, [items, facilityFilter, riskFilter, globalSearch, sortKey, sortDir]);

  const toggleSort = (key: string) => {
    if (sortKey === key) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortKey(key);
      setSortDir('asc');
    }
  };

  const columns: TableColumn<StockoutPrediction>[] = [
    {
      key: 'medicine',
      header: 'Medicine & Facility',
      isRowHeader: true,
      render: (item) => (
        <div>
          <div className="font-semibold text-slate-900">{item.medicine_name}</div>
          <div className="text-xs text-slate-600">
            {item.facility_name} ({item.facility_code})
          </div>
        </div>
      ),
    },
    {
      key: 'usable',
      header: 'Usable Stock',
      align: 'right',
      sortValue: (i) => i.usable_stock,
      render: (item) => (
        <div>
          <div className="font-semibold text-slate-900">
            {formatNumber(item.usable_stock)} {item.unit}
          </div>
          {(item.reserved_stock > 0 || item.expired_stock > 0) && (
            <div className="text-[11px] text-slate-500">
              {item.reserved_stock} res · {item.expired_stock} exp
            </div>
          )}
        </div>
      ),
    },
    {
      key: 'adc',
      header: 'Avg Daily Use',
      align: 'right',
      sortValue: (i) => i.avg_daily_consumption,
      render: (item) => (
        <div>
          <div className="font-medium text-slate-900">{item.avg_daily_consumption}/day</div>
          <div className="text-[11px] text-slate-500">
            {item.trend_direction} ({item.demand_trend_pct >= 0 ? '+' : ''}
            {item.demand_trend_pct}%)
          </div>
        </div>
      ),
    },
    {
      key: 'daysRemaining',
      header: 'Days Remaining',
      align: 'right',
      sortValue: (i) => i.days_remaining ?? 999999,
      render: (item) => (
        <span className="font-semibold text-slate-900">
          {item.days_remaining !== null ? `${item.days_remaining} d` : 'No active demand'}
        </span>
      ),
    },
    {
      key: 'stockoutDate',
      header: 'Projected Stockout',
      render: (item) => (
        <span className="text-xs font-medium text-slate-700">
          {item.estimated_stockout_date ? formatDate(item.estimated_stockout_date) : '—'}
        </span>
      ),
    },
    {
      key: 'leadTime',
      header: 'Lead Time',
      align: 'right',
      sortValue: (i) => i.lead_time_days,
      render: (item) => <span className="text-xs text-slate-700">{item.lead_time_days} days</span>,
    },
    {
      key: 'risk',
      header: 'Risk',
      render: (item) => <RiskBadge level={item.risk_level} />,
    },
  ];

  const baselineName = items[0]?.forecast_model_name ?? 'moving_average_30d_baseline';

  return (
    <div className="space-y-5">
      <SimulationBanner
        notice={`Predictions computed deterministically via ${baselineName} (baseline only, not a trained ML model).`}
      />
      {error && <ErrorAlert message={error} onRetry={() => void loadData()} />}

      <search className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="flex flex-col gap-1">
            <label htmlFor={facId} className="text-xs font-semibold text-slate-700">
              Facility
            </label>
            <select
              id={facId}
              value={facilityFilter}
              onChange={(e) => setFacilityFilter(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="">All facilities</option>
              {facilities.map((f) => (
                <option key={f.id} value={String(f.id)}>
                  {f.code} — {f.name}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor={riskId} className="text-xs font-semibold text-slate-700">
              Risk Classification
            </label>
            <select
              id={riskId}
              value={riskFilter}
              onChange={(e) => setRiskFilter(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="">All risk levels</option>
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MODERATE">MODERATE</option>
              <option value="LOW">LOW</option>
            </select>
          </div>

          <div className="flex items-end justify-between gap-2">
            <div className="text-xs text-slate-600">
              Showing <span className="font-semibold text-slate-900">{filteredAndSorted.length}</span>{' '}
              records
            </div>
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
      </search>

      {loading ? (
        <LoadingState message="Running stockout risk intelligence..." />
      ) : filteredAndSorted.length === 0 ? (
        <EmptyState
          title="No matching stockout predictions"
          description="Adjust your facility or risk filter to view predictions."
          actionLabel="Reset Filters"
          onAction={() => {
            setFacilityFilter('');
            setRiskFilter('');
          }}
        />
      ) : (
        <>
          <section className="grid gap-6 lg:grid-cols-2">
            <StockVsDemandAreaChart items={filteredAndSorted} />
            <ConsumptionTrendAreaChart items={filteredAndSorted} />
          </section>
          <StockRunwayChart items={filteredAndSorted} />
          <DataTable
            caption="Predictive stockout analysis across facility-medicine pairs"
            columns={columns}
            rows={filteredAndSorted}
            rowKey={(item) => `${item.facility_id}-${item.medicine_id}`}
            sortKey={sortKey}
            sortDirection={sortDir}
            onSortChange={toggleSort}
          />
        </>
      )}
    </div>
  );
}
