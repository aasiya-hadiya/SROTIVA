import { useCallback, useEffect, useId, useMemo, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { fetchExpiryAnalytics, fetchFacilities } from '../api/client';
import {
  DataTable,
  EmptyState,
  ErrorAlert,
  ExpiryBadge,
  LoadingState,
  SimulationBanner,
  UpcomingExpiryTimelineChart,
  WastageExposureChart,
  type TableColumn,
} from '../components';
import type { BatchExpiryAssessment, FacilitySummary } from '../types/supplyChain';
import { formatDate, formatInr, formatNumber } from '../utils/formatters';

export function ExpiryPage({ globalSearch }: { globalSearch: string }) {
  const [items, setItems] = useState<BatchExpiryAssessment[]>([]);
  const [facilities, setFacilities] = useState<FacilitySummary[]>([]);
  const [facilityFilter, setFacilityFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const facId = useId();
  const statusId = useId();

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [expiryData, facData] = await Promise.all([
        fetchExpiryAnalytics({}, signal),
        fetchFacilities(signal),
      ]);
      setItems(expiryData);
      setFacilities(facData);
    } catch (err) {
      if ((err as { name?: string }).name === 'AbortError') return;
      setError(err instanceof Error ? err.message : 'Unable to load expiry intelligence.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadData(controller.signal);
    return () => controller.abort();
  }, [loadData]);

  const filtered = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    return items.filter((item) => {
      if (facilityFilter && String(item.facility_id) !== facilityFilter) return false;
      if (statusFilter && item.expiry_status !== statusFilter) return false;
      if (q) {
        const hay = `${item.facility_name} ${item.medicine_name} ${item.batch_number} ${item.recommended_action}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [items, facilityFilter, statusFilter, globalSearch]);

  const totalWastageUnits = useMemo(
    () => filtered.reduce((acc, item) => acc + item.projected_wastage_units, 0),
    [filtered],
  );
  const totalWastageValue = useMemo(
    () => filtered.reduce((acc, item) => acc + Number(item.projected_wastage_value), 0),
    [filtered],
  );

  const columns: TableColumn<BatchExpiryAssessment>[] = [
    {
      key: 'batch',
      header: 'Batch & Medicine',
      isRowHeader: true,
      render: (item) => (
        <div>
          <div className="font-semibold text-slate-900">
            {item.medicine_name}{' '}
            <span className="font-mono text-xs text-teal-800">({item.batch_number})</span>
          </div>
          <div className="text-xs text-slate-600">{item.facility_name}</div>
        </div>
      ),
    },
    {
      key: 'qty',
      header: 'Quantity',
      align: 'right',
      render: (item) => (
        <div>
          <div className="font-semibold text-slate-900">
            {formatNumber(item.available_qty)} avail
          </div>
          <div className="text-[11px] text-slate-500">
            {formatNumber(item.quantity_on_hand)} on hand · {item.reserved_qty} res
          </div>
        </div>
      ),
    },
    {
      key: 'expiryDate',
      header: 'Expiry Date',
      render: (item) => (
        <div>
          <div className="text-xs font-medium text-slate-900">{formatDate(item.expiry_date)}</div>
          <div className="text-[11px] text-slate-600">
            {item.days_to_expiry <= 0
              ? `Expired ${Math.abs(item.days_to_expiry)}d ago`
              : `${item.days_to_expiry} days left`}
          </div>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Tier',
      render: (item) => <ExpiryBadge status={item.expiry_status} />,
    },
    {
      key: 'wastage',
      header: 'FEFO Wastage Risk',
      align: 'right',
      render: (item) => (
        <div>
          <div className="font-semibold text-rose-800">{formatInr(item.projected_wastage_value)}</div>
          <div className="text-[11px] text-slate-600">
            {formatNumber(item.projected_wastage_units)} {item.unit} wasted ·{' '}
            {formatNumber(item.projected_consumable_units)} usable
          </div>
        </div>
      ),
    },
    {
      key: 'action',
      header: 'Recommended Action',
      render: (item) => (
        <div className="max-w-xs">
          <span className="inline-block rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-[#0f2744]">
            {item.recommended_action}
          </span>
          <p className="mt-1 text-xs text-slate-600">{item.action_reason}</p>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <SimulationBanner />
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
            <label htmlFor={statusId} className="text-xs font-semibold text-slate-700">
              Expiry Category
            </label>
            <select
              id={statusId}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="">All categories</option>
              <option value="EXPIRED">EXPIRED (&le;0d)</option>
              <option value="CRITICAL">CRITICAL (1–30d)</option>
              <option value="WARNING">WARNING (31–60d)</option>
              <option value="WATCH">WATCH (61–90d)</option>
              <option value="HEALTHY">HEALTHY (&gt;90d)</option>
            </select>
          </div>

          <div className="flex items-end justify-between gap-2">
            <div className="text-xs text-slate-700">
              Filtered wastage:{' '}
              <strong className="text-rose-800">{formatInr(totalWastageValue)}</strong> (
              {formatNumber(totalWastageUnits)} units)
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
        <LoadingState message="Running FEFO expiry simulation..." />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No batches match these expiry filters"
          description="Clear filters to inspect all batch expiry timelines."
          actionLabel="Clear Filters"
          onAction={() => {
            setFacilityFilter('');
            setStatusFilter('');
          }}
        />
      ) : (
        <>
          <section className="grid gap-6 lg:grid-cols-2">
            <UpcomingExpiryTimelineChart items={filtered} />
            <WastageExposureChart items={filtered} />
          </section>
          <DataTable
            caption="Batch-level expiry monitoring and FEFO wastage projections"
            columns={columns}
            rows={filtered}
            rowKey={(b) => b.batch_id}
          />
        </>
      )}
    </div>
  );
}
