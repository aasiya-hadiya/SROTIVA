import { useCallback, useEffect, useId, useMemo, useState, type FormEvent } from 'react';
import { ArrowRight, Plus, RefreshCw } from 'lucide-react';
import {
  approveTransfer,
  dispatchTransfer,
  fetchFacilities,
  fetchInventory,
  fetchRedistributionRecommendations,
  fetchTransfers,
  proposeTransfer,
  receiveTransfer,
  rejectTransfer,
} from '../api/client';
import {
  ConfirmDialog,
  DataTable,
  DonorVsRecipientStockChart,
  EmptyState,
  ErrorAlert,
  LoadingState,
  NativeModal,
  RiskBadge,
  SimulationBanner,
  SuccessBanner,
  TransferStatusBadge,
  TransferStatusDonutChart,
  type TableColumn,
} from '../components';
import type {
  FacilitySummary,
  InventoryBatchView,
  RedistributionRecommendation,
  TransferProposalResponse,
} from '../types/supplyChain';
import { formatDate, formatDateTime, formatInr, formatNumber } from '../utils/formatters';

interface RedistributionPageProps {
  globalSearch: string;
  onDataMutated?: () => void;
}

type PendingAction =
  | { kind: 'approve'; transfer: TransferProposalResponse }
  | { kind: 'reject'; transfer: TransferProposalResponse }
  | { kind: 'dispatch'; transfer: TransferProposalResponse }
  | { kind: 'receive'; transfer: TransferProposalResponse };

export function RedistributionPage({ globalSearch, onDataMutated }: RedistributionPageProps) {
  const [recommendations, setRecommendations] = useState<RedistributionRecommendation[]>([]);
  const [transfers, setTransfers] = useState<TransferProposalResponse[]>([]);
  const [facilities, setFacilities] = useState<FacilitySummary[]>([]);
  const [batches, setBatches] = useState<InventoryBatchView[]>([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Confirmation modal state for APPROVE / REJECT / DISPATCH / RECEIVE
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);
  const [actionActor, setActionActor] = useState('Dr. Ananya Kulkarni');
  const [actionNote, setActionNote] = useState('');
  const [actionBusy, setActionBusy] = useState(false);

  // Proposal creation modal state
  const [proposeOpen, setProposeOpen] = useState(false);
  const [srcFacId, setSrcFacId] = useState<string>('');
  const [srcBatchId, setSrcBatchId] = useState<string>('');
  const [destFacId, setDestFacId] = useState<string>('');
  const [proposeQty, setProposeQty] = useState<string>('25');
  const [transitHours, setTransitHours] = useState<string>('4.0');
  const [proposeActor, setProposeActor] = useState('Dr. Ananya Kulkarni');
  const [proposeReason, setProposeReason] = useState('Simulated stockout mitigation transfer');
  const [proposeError, setProposeError] = useState<string | null>(null);
  const [proposeBusy, setProposeBusy] = useState(false);

  const statusSelectId = useId();
  const confirmActorId = useId();
  const confirmNoteId = useId();

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [recData, trData, facData, invData] = await Promise.all([
        fetchRedistributionRecommendations({}, signal),
        fetchTransfers(undefined, signal),
        fetchFacilities(signal),
        fetchInventory({}, signal),
      ]);
      setRecommendations(recData);
      setTransfers(trData);
      setFacilities(facData);
      setBatches(invData.filter((b) => b.available_qty > 0 && b.days_to_expiry > 0));
    } catch (err) {
      if ((err as { name?: string }).name === 'AbortError') return;
      setError(err instanceof Error ? err.message : 'Unable to load redistribution data.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadData(controller.signal);
    return () => controller.abort();
  }, [loadData]);

  const filteredRecs = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    if (!q) return recommendations;
    return recommendations.filter((r) =>
      `${r.source_facility_name} ${r.destination_facility_name} ${r.medicine_name} ${r.source_batch_number}`
        .toLowerCase()
        .includes(q),
    );
  }, [recommendations, globalSearch]);

  const filteredTransfers = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    return transfers.filter((t) => {
      if (statusFilter && t.status !== statusFilter) return false;
      if (q) {
        const hay = `${t.proposal_code} ${t.source_facility_name} ${t.destination_facility_name} ${t.medicine_name}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [transfers, statusFilter, globalSearch]);

  const sourceBatchesForFacility = useMemo(
    () => batches.filter((b) => String(b.facility_id) === srcFacId),
    [batches, srcFacId],
  );

  const openProposeFromRecommendation = (rec: RedistributionRecommendation) => {
    setSrcFacId(String(rec.source_facility_id));
    setSrcBatchId(String(rec.source_batch_id));
    setDestFacId(String(rec.destination_facility_id));
    setProposeQty(String(rec.feasible_qty));
    setTransitHours(String(rec.estimated_transit_hours));
    setProposeReason(
      `Mitigate ${rec.recipient_risk_level} risk at ${rec.destination_facility_code} (${rec.recipient_days_remaining_before}d remaining)`,
    );
    setProposeError(null);
    setProposeOpen(true);
  };

  const openBlankProposal = () => {
    const firstBatch = batches[0];
    setSrcFacId(firstBatch ? String(firstBatch.facility_id) : '');
    setSrcBatchId(firstBatch ? String(firstBatch.id) : '');
    const firstDest = facilities.find((f) => f.id !== firstBatch?.facility_id);
    setDestFacId(firstDest ? String(firstDest.id) : '');
    setProposeQty('25');
    setTransitHours('4.0');
    setProposeReason('Manual simulated transfer proposal');
    setProposeError(null);
    setProposeOpen(true);
  };

  const handleSubmitProposal = async (event: FormEvent) => {
    event.preventDefault();
    const chosenBatch = batches.find((b) => String(b.id) === srcBatchId);
    if (!chosenBatch) {
      setProposeError('Please select a valid unreserved source batch.');
      return;
    }
    if (!destFacId || srcFacId === destFacId) {
      setProposeError('Please select a destination facility different from the source facility.');
      return;
    }
    const qtyNum = Number(proposeQty);
    const transitNum = Number(transitHours);
    if (!Number.isInteger(qtyNum) || qtyNum <= 0) {
      setProposeError('Proposed quantity must be a positive whole number.');
      return;
    }
    if (Number.isNaN(transitNum) || transitNum <= 0 || transitNum > 72) {
      setProposeError('Estimated transit hours must be between 0.1 and 72.');
      return;
    }

    setProposeBusy(true);
    setProposeError(null);
    try {
      const created = await proposeTransfer({
        source_facility_id: Number(srcFacId),
        destination_facility_id: Number(destFacId),
        medicine_id: chosenBatch.medicine_id,
        source_batch_id: chosenBatch.id,
        proposed_qty: qtyNum,
        created_by: proposeActor.trim(),
        estimated_transit_hours: transitNum,
        reason: proposeReason.trim(),
      });
      setProposeOpen(false);
      setSuccessMsg(
        `Created simulated proposal ${created.proposal_code} (PROPOSED). No inventory has been reserved or moved.`,
      );
      await loadData();
      onDataMutated?.();
    } catch (err) {
      setProposeError(err instanceof Error ? err.message : 'Unable to create transfer proposal.');
    } finally {
      setProposeBusy(false);
    }
  };

  const openConfirmAction = (kind: PendingAction['kind'], transfer: TransferProposalResponse) => {
    setActionError(null);
    setActionNote(
      kind === 'approve'
        ? 'Approved after reviewing donor safety stock.'
        : kind === 'reject'
          ? 'Proposal declined by coordinator.'
          : kind === 'dispatch'
            ? 'Simulated dispatch initiated.'
            : 'Simulated delivery verified at destination.',
    );
    setPendingAction({ kind, transfer });
  };

  const handleConfirmAction = async () => {
    if (!pendingAction) return;
    if (actionActor.trim().length < 2) {
      setActionError('Please enter an authorized staff name (at least 2 characters).');
      return;
    }
    setActionBusy(true);
    setActionError(null);
    const { kind, transfer } = pendingAction;

    try {
      let updated: TransferProposalResponse;
      if (kind === 'approve') {
        updated = await approveTransfer(transfer.id, {
          actor_name: actionActor.trim(),
          decision_note: actionNote.trim(),
        });
      } else if (kind === 'reject') {
        updated = await rejectTransfer(transfer.id, {
          actor_name: actionActor.trim(),
          decision_note: actionNote.trim(),
        });
      } else if (kind === 'dispatch') {
        updated = await dispatchTransfer(transfer.id, {
          actor_name: actionActor.trim(),
          dispatch_note: actionNote.trim(),
        });
      } else {
        updated = await receiveTransfer(transfer.id, {
          actor_name: actionActor.trim(),
          receipt_note: actionNote.trim(),
        });
      }
      setPendingAction(null);
      setSuccessMsg(
        `Simulated transfer ${updated.proposal_code} transitioned to ${updated.status}.`,
      );
      await loadData();
      onDataMutated?.();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Transfer transition failed.');
    } finally {
      setActionBusy(false);
    }
  };

  const transferColumns: TableColumn<TransferProposalResponse>[] = [
    {
      key: 'code',
      header: 'Proposal',
      isRowHeader: true,
      render: (t) => (
        <div>
          <div className="font-mono text-xs font-bold text-[#0f2744]">{t.proposal_code}</div>
          <div className="text-xs text-slate-500">By {t.created_by}</div>
          <div className="text-[11px] text-slate-400">{formatDateTime(t.created_at)}</div>
        </div>
      ),
    },
    {
      key: 'route',
      header: 'Route & Medicine',
      render: (t) => (
        <div>
          <div className="font-semibold text-slate-900">
            {t.medicine_name} · {formatNumber(t.proposed_qty)} {t.unit}
          </div>
          <div className="flex flex-wrap items-center gap-1 text-xs text-slate-600">
            <span>{t.source_facility_name}</span>
            <ArrowRight className="h-3 w-3 text-teal-700" aria-hidden="true" />
            <span>{t.destination_facility_name}</span>
          </div>
          <div className="text-[11px] text-slate-500">
            Batch {t.source_batch_number} · Approx. {t.estimated_transit_hours}h transit
          </div>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (t) => (
        <div className="space-y-1">
          <TransferStatusBadge status={t.status} />
          {t.decision_note && <p className="max-w-xs text-[11px] text-slate-500">{t.decision_note}</p>}
        </div>
      ),
    },
    {
      key: 'actions',
      header: 'Workflow Actions',
      align: 'right',
      render: (t) => (
        <div className="flex flex-wrap justify-end gap-2">
          {t.status === 'PROPOSED' && (
            <>
              <button
                type="button"
                onClick={() => openConfirmAction('approve', t)}
                className="min-h-9 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800"
              >
                Approve
              </button>
              <button
                type="button"
                onClick={() => openConfirmAction('reject', t)}
                className="min-h-9 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50"
              >
                Reject
              </button>
            </>
          )}
          {t.status === 'APPROVED' && (
            <>
              <button
                type="button"
                onClick={() => openConfirmAction('dispatch', t)}
                className="min-h-9 rounded-lg bg-[#0f2744] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#091a30]"
              >
                Simulate Dispatch
              </button>
              <button
                type="button"
                onClick={() => openConfirmAction('reject', t)}
                className="min-h-9 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50"
              >
                Reject
              </button>
            </>
          )}
          {t.status === 'DISPATCHED' && (
            <button
              type="button"
              onClick={() => openConfirmAction('receive', t)}
              className="min-h-9 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
            >
              Confirm Receipt
            </button>
          )}
          {(t.status === 'RECEIVED' || t.status === 'REJECTED' || t.status === 'CANCELLED') && (
            <span className="text-xs font-medium text-slate-400">Completed</span>
          )}
        </div>
      ),
    },
  ];

  const confirmTitle = pendingAction
    ? pendingAction.kind === 'approve'
      ? `Approve ${pendingAction.transfer.proposal_code}?`
      : pendingAction.kind === 'reject'
        ? `Reject ${pendingAction.transfer.proposal_code}?`
        : pendingAction.kind === 'dispatch'
          ? `Simulate Dispatch for ${pendingAction.transfer.proposal_code}?`
          : `Confirm Simulated Receipt for ${pendingAction.transfer.proposal_code}?`
    : '';

  const confirmDescription = pendingAction
    ? pendingAction.kind === 'approve'
      ? `Approving will revalidate donor safety stock and reserve ${pendingAction.transfer.proposed_qty} ${pendingAction.transfer.unit} on donor batch ${pendingAction.transfer.source_batch_number}. No physical movement occurs.`
      : pendingAction.kind === 'reject'
        ? `Rejecting will mark this proposal REJECTED and release any reserved stock if previously approved.`
        : pendingAction.kind === 'dispatch'
          ? `Simulating dispatch will deduct ${pendingAction.transfer.proposed_qty} ${pendingAction.transfer.unit} from donor on-hand stock and clear the reservation.`
          : `Confirming simulated receipt will credit ${pendingAction.transfer.proposed_qty} ${pendingAction.transfer.unit} into ${pendingAction.transfer.destination_facility_name}'s inventory.`
    : '';

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <SimulationBanner notice="Proposals never alter inventory. Approvals reserve donor stock after safety-stock checks; dispatch and receipt are separate simulated stages." />
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={openBlankProposal}
            className="inline-flex min-h-10 items-center gap-1.5 rounded-lg bg-[#0f2744] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#091a30]"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            New Proposal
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

      {successMsg && <SuccessBanner message={successMsg} onDismiss={() => setSuccessMsg(null)} />}
      {error && <ErrorAlert message={error} onRetry={() => void loadData()} />}

      {loading ? (
        <LoadingState message="Evaluating redistribution constraints and proposals..." />
      ) : (
        <>
          {(filteredRecs.length > 0 || transfers.length > 0) && (
            <section className="grid gap-6 lg:grid-cols-2">
              <DonorVsRecipientStockChart recommendations={filteredRecs} />
              <TransferStatusDonutChart transfers={transfers} />
            </section>
          )}

          {/* Recommended Donor-Recipient Matches */}
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-[#0f2744]">
                Recommended Donor-Recipient Matches ({filteredRecs.length})
              </h2>
              <span className="text-xs text-slate-500">
                Read-only optimization · Transit hours are approximate road estimates
              </span>
            </div>

            {filteredRecs.length === 0 ? (
              <EmptyState
                title="No feasible redistribution matches"
                description="No donor facility currently holds surplus above safety stock within transit and shelf-life constraints for active shortages."
              />
            ) : (
              <div className="grid gap-4 lg:grid-cols-2">
                {filteredRecs.map((rec) => (
                  <article
                    key={`${rec.source_batch_id}-${rec.destination_facility_id}`}
                    className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
                  >
                    <div>
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="text-sm font-bold text-[#0f2744]">{rec.medicine_name}</div>
                          <div className="text-xs text-slate-500">
                            Batch {rec.source_batch_number} · Expires {formatDate(rec.source_batch_expiry_date)} (
                            {rec.source_batch_days_to_expiry}d)
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="rounded-md bg-teal-50 px-2 py-0.5 text-xs font-bold text-teal-800">
                            Score {rec.priority_score}
                          </span>
                          <RiskBadge level={rec.recipient_risk_level} />
                        </div>
                      </div>

                      <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg bg-slate-50 p-3 text-xs">
                        <div>
                          <span className="text-slate-500">Donor:</span>{' '}
                          <strong className="text-slate-900">{rec.source_facility_name}</strong>
                        </div>
                        <ArrowRight className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
                        <div>
                          <span className="text-slate-500">Recipient:</span>{' '}
                          <strong className="text-slate-900">{rec.destination_facility_name}</strong>
                        </div>
                      </div>

                      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-xs sm:grid-cols-3">
                        <div>
                          <dt className="text-slate-500">Suggested Qty</dt>
                          <dd className="font-bold text-teal-800">
                            {formatNumber(rec.feasible_qty)} {rec.unit}
                          </dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Donor Safety Stock</dt>
                          <dd className="font-semibold text-slate-900">
                            {formatNumber(rec.donor_safety_stock)} (leaves {formatNumber(rec.donor_remaining_after)})
                          </dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Recipient Shortfall</dt>
                          <dd className="font-semibold text-rose-800">
                            {formatNumber(rec.recipient_shortfall)} ({rec.recipient_days_remaining_before}d left)
                          </dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Approx. Transit Est.</dt>
                          <dd className="font-medium text-slate-800">
                            ~{rec.estimated_transit_hours}h ({rec.distance_km} km)
                          </dd>
                        </div>
                        <div>
                          <dt className="text-slate-500">Est. Value</dt>
                          <dd className="font-medium text-slate-800">
                            {formatInr(rec.estimated_transfer_value)}
                          </dd>
                        </div>
                      </dl>

                      <p className="mt-3 text-xs leading-relaxed text-slate-600">{rec.rationale}</p>
                    </div>

                    <div className="mt-4 flex justify-end border-t border-slate-100 pt-3">
                      <button
                        type="button"
                        onClick={() => openProposeFromRecommendation(rec)}
                        className="min-h-10 rounded-lg bg-[#0f2744] px-4 py-2 text-xs font-semibold text-white hover:bg-[#091a30]"
                      >
                        Create Transfer Proposal
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>

          {/* Transfer Proposal Governance Queue */}
          <section className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-base font-semibold text-[#0f2744]">
                Simulated Transfer Proposals ({filteredTransfers.length})
              </h2>
              <div className="flex items-center gap-2">
                <label htmlFor={statusSelectId} className="text-xs font-semibold text-slate-700">
                  Filter Status:
                </label>
                <select
                  id={statusSelectId}
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="min-h-9 rounded-lg border border-slate-300 bg-white px-3 text-xs"
                >
                  <option value="">All statuses</option>
                  <option value="PROPOSED">PROPOSED</option>
                  <option value="APPROVED">APPROVED</option>
                  <option value="DISPATCHED">DISPATCHED</option>
                  <option value="RECEIVED">RECEIVED</option>
                  <option value="REJECTED">REJECTED</option>
                </select>
              </div>
            </div>

            {filteredTransfers.length === 0 ? (
              <EmptyState
                title="No transfer proposals in this filter"
                description="Create a proposal from a recommended match or clear your status filter."
              />
            ) : (
              <DataTable
                caption="Simulated transfer proposal governance queue"
                columns={transferColumns}
                rows={filteredTransfers}
                rowKey={(t) => t.id}
              />
            )}
          </section>
        </>
      )}

      {/* Proposal Creation Modal */}
      <NativeModal
        open={proposeOpen}
        title="Create Simulated Transfer Proposal"
        onClose={() => setProposeOpen(false)}
      >
        <form onSubmit={(e) => void handleSubmitProposal(e)} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="flex flex-col gap-1">
              <label htmlFor="prop-src" className="text-xs font-semibold text-slate-700">
                Source Facility
              </label>
              <select
                id="prop-src"
                value={srcFacId}
                onChange={(e) => {
                  const nextFac = e.target.value;
                  setSrcFacId(nextFac);
                  const firstB = batches.find((b) => String(b.facility_id) === nextFac);
                  setSrcBatchId(firstB ? String(firstB.id) : '');
                }}
                className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">Select source facility</option>
                {facilities.map((f) => (
                  <option key={f.id} value={String(f.id)}>
                    {f.code} — {f.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor="prop-dst" className="text-xs font-semibold text-slate-700">
                Destination Facility
              </label>
              <select
                id="prop-dst"
                value={destFacId}
                onChange={(e) => setDestFacId(e.target.value)}
                className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">Select destination facility</option>
                {facilities.map((f) => (
                  <option key={f.id} value={String(f.id)}>
                    {f.code} — {f.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="prop-batch" className="text-xs font-semibold text-slate-700">
              Source Batch (Unexpired &amp; Available)
            </label>
            <select
              id="prop-batch"
              value={srcBatchId}
              onChange={(e) => setSrcBatchId(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="">Select batch</option>
              {sourceBatchesForFacility.map((b) => (
                <option key={b.id} value={String(b.id)}>
                  {b.batch_number} · {b.medicine_name} ({b.available_qty} {b.unit} avail, exp{' '}
                  {b.days_to_expiry}d)
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="flex flex-col gap-1">
              <label htmlFor="prop-qty" className="text-xs font-semibold text-slate-700">
                Proposed Quantity
              </label>
              <input
                id="prop-qty"
                type="number"
                min={1}
                step={1}
                required
                value={proposeQty}
                onChange={(e) => setProposeQty(e.target.value)}
                className="min-h-10 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor="prop-transit" className="text-xs font-semibold text-slate-700">
                Approx. Transit Estimate (hours)
              </label>
              <input
                id="prop-transit"
                type="number"
                min={0.5}
                max={72}
                step={0.5}
                required
                value={transitHours}
                onChange={(e) => setTransitHours(e.target.value)}
                className="min-h-10 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="prop-actor" className="text-xs font-semibold text-slate-700">
              Proposed By
            </label>
            <input
              id="prop-actor"
              type="text"
              required
              minLength={2}
              value={proposeActor}
              onChange={(e) => setProposeActor(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 px-3 text-sm"
            />
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="prop-reason" className="text-xs font-semibold text-slate-700">
              Justification
            </label>
            <textarea
              id="prop-reason"
              rows={2}
              required
              minLength={3}
              value={proposeReason}
              onChange={(e) => setProposeReason(e.target.value)}
              className="rounded-lg border border-slate-300 p-3 text-sm"
            />
          </div>

          {proposeError && <ErrorAlert message={proposeError} />}

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={() => setProposeOpen(false)}
              disabled={proposeBusy}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={proposeBusy}
              className="min-h-10 rounded-lg bg-[#0f2744] px-4 py-2 text-sm font-semibold text-white hover:bg-[#091a30] disabled:opacity-50"
            >
              {proposeBusy ? 'Submitting...' : 'Submit Proposal (No Stock Moved)'}
            </button>
          </div>
        </form>
      </NativeModal>

      {/* Confirmation Dialog for Approve / Reject / Dispatch / Receive */}
      <ConfirmDialog
        open={pendingAction !== null}
        title={confirmTitle}
        description={confirmDescription}
        confirmLabel={
          pendingAction?.kind === 'approve'
            ? 'Approve & Reserve'
            : pendingAction?.kind === 'reject'
              ? 'Confirm Rejection'
              : pendingAction?.kind === 'dispatch'
                ? 'Confirm Simulated Dispatch'
                : 'Confirm Simulated Receipt'
        }
        confirmTone={pendingAction?.kind === 'reject' ? 'rose' : 'teal'}
        busy={actionBusy}
        onCancel={() => setPendingAction(null)}
        onConfirm={() => void handleConfirmAction()}
      >
        <div className="space-y-3">
          <div className="flex flex-col gap-1">
            <label htmlFor={confirmActorId} className="text-xs font-semibold text-slate-700">
              Authorized Staff Name
            </label>
            <input
              id={confirmActorId}
              type="text"
              required
              minLength={2}
              value={actionActor}
              onChange={(e) => setActionActor(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 px-3 text-sm"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor={confirmNoteId} className="text-xs font-semibold text-slate-700">
              Audit Note
            </label>
            <input
              id={confirmNoteId}
              type="text"
              value={actionNote}
              onChange={(e) => setActionNote(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 px-3 text-sm"
            />
          </div>
          {actionError && <ErrorAlert message={actionError} />}
        </div>
      </ConfirmDialog>
    </div>
  );
}
