import { useCallback, useEffect, useId, useMemo, useState } from 'react';
import { Download, FileJson, FileSpreadsheet, RefreshCw } from 'lucide-react';
import { downloadReportExport, fetchAuditLogs } from '../api/client';
import {
  DataTable,
  EmptyState,
  ErrorAlert,
  LoadingState,
  SimulatedBadge,
  SimulationBanner,
  SuccessBanner,
  type TableColumn,
} from '../components';
import type { AuditLogEntry, ReportType } from '../types/supplyChain';
import { formatDateTime, triggerBrowserDownload } from '../utils/formatters';

const REPORT_TYPES: Array<{ id: ReportType; label: string; description: string }> = [
  { id: 'overview', label: 'Executive Overview', description: 'KPI snapshot and risk counts' },
  { id: 'stockouts', label: 'Stockout Predictions', description: 'ADC, runway, and risk tiers' },
  { id: 'expiry', label: 'Expiry & FEFO Wastage', description: 'Batch shelf life and INR exposure' },
  { id: 'redistribution', label: 'Redistribution Matches', description: 'Safety-stock validated proposals' },
  { id: 'procurement', label: 'Procurement Plan', description: 'ROP, safety stock, and order budget' },
  { id: 'audit', label: 'Audit History Log', description: 'Immutable governance trail' },
];

export function AuditReportsPage({ globalSearch }: { globalSearch: string }) {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [actionFilter, setActionFilter] = useState('');
  const [entityFilter, setEntityFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [downloadingKey, setDownloadingKey] = useState<string | null>(null);
  const [downloadMsg, setDownloadMsg] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const actionSelectId = useId();
  const entitySelectId = useId();

  const loadAudit = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAuditLogs(
        {
          action_type: actionFilter || undefined,
          entity_type: entityFilter || undefined,
          limit: 200,
        },
        signal,
      );
      setLogs(data);
    } catch (err) {
      if ((err as { name?: string }).name === 'AbortError') return;
      setError(err instanceof Error ? err.message : 'Unable to load audit log.');
    } finally {
      setLoading(false);
    }
  }, [actionFilter, entityFilter]);

  useEffect(() => {
    const controller = new AbortController();
    void loadAudit(controller.signal);
    return () => controller.abort();
  }, [loadAudit]);

  const filteredLogs = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    if (!q) return logs;
    return logs.filter((entry) =>
      `${entry.action_type} ${entry.entity_id} ${entry.actor_name} ${entry.summary}`
        .toLowerCase()
        .includes(q),
    );
  }, [logs, globalSearch]);

  const handleDownload = async (reportType: ReportType, format: 'csv' | 'json') => {
    const key = `${reportType}-${format}`;
    setDownloadingKey(key);
    setDownloadError(null);
    setDownloadMsg(null);
    try {
      const { blob, filename } = await downloadReportExport(reportType, format);
      triggerBrowserDownload(blob, filename);
      setDownloadMsg(`Downloaded ${filename}.`);
    } catch (err) {
      setDownloadError(err instanceof Error ? err.message : 'Export download failed.');
    } finally {
      setDownloadingKey(null);
    }
  };

  const columns: TableColumn<AuditLogEntry>[] = [
    {
      key: 'timestamp',
      header: 'Timestamp',
      isRowHeader: true,
      render: (e) => (
        <span className="whitespace-nowrap text-xs font-medium text-slate-700">
          {formatDateTime(e.timestamp)}
        </span>
      ),
    },
    {
      key: 'actor',
      header: 'Actor',
      render: (e) => (
        <div>
          <div className="font-semibold text-slate-900">{e.actor_name}</div>
          <div className="text-xs text-slate-500">{e.actor_role}</div>
        </div>
      ),
    },
    {
      key: 'action',
      header: 'Action & Entity',
      render: (e) => (
        <div>
          <span className="inline-block rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-[#0f2744]">
            {e.action_type}
          </span>
          <div className="mt-1 font-mono text-xs text-teal-800">
            {e.entity_type} · {e.entity_id}
          </div>
        </div>
      ),
    },
    {
      key: 'summary',
      header: 'Summary',
      render: (e) => (
        <div className="max-w-lg text-xs leading-relaxed text-slate-700">
          {e.summary}
          <span className="ml-2">
            <SimulatedBadge />
          </span>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <SimulationBanner />

      {/* Export Reports Section */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-base font-semibold text-[#0f2744]">Export Supply-Chain Reports</h2>
            <p className="text-xs text-slate-600">
              Download live simulated analytics and audit history in CSV or JSON format.
            </p>
          </div>
          <Download className="h-4 w-4 text-teal-700" aria-hidden="true" />
        </div>

        {downloadMsg && (
          <div className="mt-3">
            <SuccessBanner message={downloadMsg} onDismiss={() => setDownloadMsg(null)} />
          </div>
        )}
        {downloadError && (
          <div className="mt-3">
            <ErrorAlert message={downloadError} onDismiss={() => setDownloadError(null)} />
          </div>
        )}

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {REPORT_TYPES.map((rep) => (
            <div
              key={rep.id}
              className="flex flex-col justify-between rounded-lg border border-slate-200 bg-slate-50/70 p-4"
            >
              <div>
                <div className="text-sm font-semibold text-slate-900">{rep.label}</div>
                <p className="mt-0.5 text-xs text-slate-600">{rep.description}</p>
              </div>
              <div className="mt-3 flex gap-2">
                <button
                  type="button"
                  disabled={downloadingKey !== null}
                  onClick={() => void handleDownload(rep.id, 'csv')}
                  className="inline-flex min-h-9 flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-[#0f2744] hover:border-teal-600 disabled:opacity-50"
                >
                  <FileSpreadsheet className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
                  {downloadingKey === `${rep.id}-csv` ? 'Downloading...' : 'CSV'}
                </button>
                <button
                  type="button"
                  disabled={downloadingKey !== null}
                  onClick={() => void handleDownload(rep.id, 'json')}
                  className="inline-flex min-h-9 flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-[#0f2744] hover:border-teal-600 disabled:opacity-50"
                >
                  <FileJson className="h-3.5 w-3.5 text-slate-600" aria-hidden="true" />
                  {downloadingKey === `${rep.id}-json` ? 'Downloading...' : 'JSON'}
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Audit History Section */}
      <search className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="flex flex-col gap-1">
            <label htmlFor={actionSelectId} className="text-xs font-semibold text-slate-700">
              Action Type
            </label>
            <select
              id={actionSelectId}
              value={actionFilter}
              onChange={(e) => setActionFilter(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="">All actions</option>
              <option value="INVENTORY_ADJUSTED">INVENTORY_ADJUSTED</option>
              <option value="TRANSFER_PROPOSED">TRANSFER_PROPOSED</option>
              <option value="TRANSFER_APPROVED">TRANSFER_APPROVED</option>
              <option value="TRANSFER_DISPATCHED">TRANSFER_DISPATCHED</option>
              <option value="TRANSFER_RECEIVED">TRANSFER_RECEIVED</option>
              <option value="TRANSFER_REJECTED">TRANSFER_REJECTED</option>
              <option value="PROCUREMENT_CREATED">PROCUREMENT_CREATED</option>
              <option value="SIMULATED_DATASET_INITIALIZED">SIMULATED_DATASET_INITIALIZED</option>
            </select>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor={entitySelectId} className="text-xs font-semibold text-slate-700">
              Entity Type
            </label>
            <select
              id={entitySelectId}
              value={entityFilter}
              onChange={(e) => setEntityFilter(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="">All entities</option>
              <option value="INVENTORY_BATCH">INVENTORY_BATCH</option>
              <option value="TRANSFER_PROPOSAL">TRANSFER_PROPOSAL</option>
              <option value="PROCUREMENT_ORDER">PROCUREMENT_ORDER</option>
              <option value="NETWORK">NETWORK</option>
            </select>
          </div>

          <div className="flex items-end justify-between gap-2">
            <div className="text-xs text-slate-600">
              Showing <span className="font-semibold text-slate-900">{filteredLogs.length}</span>{' '}
              audit entries
            </div>
            <button
              type="button"
              onClick={() => void loadAudit()}
              className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh
            </button>
          </div>
        </div>
      </search>

      {error && <ErrorAlert message={error} onRetry={() => void loadAudit()} />}

      {loading ? (
        <LoadingState message="Loading audit trail..." />
      ) : filteredLogs.length === 0 ? (
        <EmptyState
          title="No audit events match these filters"
          description="Clear filters or perform a simulated adjustment, transfer, or procurement action."
          actionLabel="Clear Filters"
          onAction={() => {
            setActionFilter('');
            setEntityFilter('');
          }}
        />
      ) : (
        <DataTable
          caption="Audit history of simulated healthcare supply-chain events"
          columns={columns}
          rows={filteredLogs}
          rowKey={(e) => e.id}
        />
      )}
    </div>
  );
}
