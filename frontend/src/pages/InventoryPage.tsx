import { useCallback, useEffect, useId, useMemo, useState, type FormEvent } from 'react';
import { RefreshCw, SlidersHorizontal } from 'lucide-react';
import {
  adjustInventory,
  fetchFacilities,
  fetchInventory,
  fetchMedicines,
} from '../api/client';
import {
  DataTable,
  EmptyState,
  ErrorAlert,
  ExpiryBadge,
  FacilityInventoryComparisonChart,
  InventoryCategoryDonutChart,
  LoadingState,
  NativeModal,
  SimulationBanner,
  SuccessBanner,
  type TableColumn,
} from '../components';
import type {
  FacilitySummary,
  InventoryAdjustAction,
  InventoryBatchView,
  MedicineSummary,
} from '../types/supplyChain';
import { formatDate, formatInr, formatNumber } from '../utils/formatters';

interface InventoryPageProps {
  globalSearch: string;
  onDataMutated?: () => void;
}

export function InventoryPage({ globalSearch, onDataMutated }: InventoryPageProps) {
  const [batches, setBatches] = useState<InventoryBatchView[]>([]);
  const [facilities, setFacilities] = useState<FacilitySummary[]>([]);
  const [medicines, setMedicines] = useState<MedicineSummary[]>([]);
  const [facilityFilter, setFacilityFilter] = useState<string>('');
  const [medicineFilter, setMedicineFilter] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Adjustment modal state
  const [selectedBatch, setSelectedBatch] = useState<InventoryBatchView | null>(null);
  const [action, setAction] = useState<InventoryAdjustAction>('CONSUME');
  const [quantity, setQuantity] = useState<string>('10');
  const [actorName, setActorName] = useState<string>('Dr. Priya Deshmukh');
  const [reason, setReason] = useState<string>('Simulated ward dispensing reconciliation');
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const facSelectId = useId();
  const medSelectId = useId();
  const statusSelectId = useId();
  const qtyInputId = useId();
  const actorInputId = useId();
  const reasonInputId = useId();

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [invData, facData, medData] = await Promise.all([
        fetchInventory({}, signal),
        fetchFacilities(signal),
        fetchMedicines(signal),
      ]);
      setBatches(invData);
      setFacilities(facData);
      setMedicines(medData);
    } catch (err) {
      if ((err as { name?: string }).name === 'AbortError') return;
      setError(err instanceof Error ? err.message : 'Unable to load inventory.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadData(controller.signal);
    return () => controller.abort();
  }, [loadData]);

  const filteredBatches = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    return batches.filter((b) => {
      if (facilityFilter && String(b.facility_id) !== facilityFilter) return false;
      if (medicineFilter && String(b.medicine_id) !== medicineFilter) return false;
      if (statusFilter && b.expiry_status !== statusFilter) return false;
      if (q) {
        const hay = `${b.facility_name} ${b.facility_code} ${b.medicine_name} ${b.medicine_sku} ${b.batch_number}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [batches, facilityFilter, medicineFilter, statusFilter, globalSearch]);

  const openAdjustModal = (batch: InventoryBatchView) => {
    setSelectedBatch(batch);
    const isExpired = batch.days_to_expiry <= 0;
    const defaultAction: InventoryAdjustAction = isExpired ? 'DISPOSE_EXPIRED' : 'CONSUME';
    setAction(defaultAction);
    setQuantity(defaultAction === 'DISPOSE_EXPIRED' ? '0' : '10');
    setReason(
      isExpired
        ? 'Quarantined and disposed simulated expired stock'
        : 'Simulated daily dispensing adjustment',
    );
    setFormError(null);
  };

  const handleActionChange = (nextAction: InventoryAdjustAction) => {
    setAction(nextAction);
    setFormError(null);
    if (nextAction === 'DISPOSE_EXPIRED') {
      setQuantity('0');
    } else if (nextAction === 'CORRECTION' && selectedBatch) {
      setQuantity(String(selectedBatch.quantity_on_hand));
    } else if (quantity === '0') {
      setQuantity('10');
    }
  };

  const handleSubmitAdjustment = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedBatch) return;

    const parsedQty = Number(quantity);
    if (!Number.isInteger(parsedQty) || parsedQty < 0) {
      setFormError('Quantity must be a whole number (0 or greater).');
      return;
    }
    if ((action === 'CONSUME' || action === 'RESTOCK') && parsedQty <= 0) {
      setFormError(`${action} quantity must be greater than 0.`);
      return;
    }
    if (action === 'CONSUME') {
      if (selectedBatch.days_to_expiry <= 0) {
        setFormError('Cannot consume an expired batch; select DISPOSE_EXPIRED instead.');
        return;
      }
      if (parsedQty > selectedBatch.available_qty) {
        setFormError(
          `Cannot consume ${parsedQty} units: only ${selectedBatch.available_qty} unreserved units are available (${selectedBatch.reserved_qty} reserved).`,
        );
        return;
      }
    }
    if (action === 'DISPOSE_EXPIRED') {
      if (selectedBatch.days_to_expiry > 0) {
        setFormError('DISPOSE_EXPIRED is only allowed for expired batches.');
        return;
      }
      if (selectedBatch.reserved_qty > 0) {
        setFormError('Cannot dispose a batch that has active transfer reservations.');
        return;
      }
    }
    if (action === 'CORRECTION' && parsedQty < selectedBatch.reserved_qty) {
      setFormError(
        `Corrected on-hand quantity (${parsedQty}) cannot be lower than reserved quantity (${selectedBatch.reserved_qty}).`,
      );
      return;
    }
    if (actorName.trim().length < 2) {
      setFormError('Actor name must be at least 2 characters.');
      return;
    }
    if (reason.trim().length < 3) {
      setFormError('Please provide an adjustment reason (at least 3 characters).');
      return;
    }

    setSubmitting(true);
    setFormError(null);
    try {
      const result = await adjustInventory({
        batch_id: selectedBatch.id,
        action,
        quantity: parsedQty,
        actor_name: actorName.trim(),
        actor_role: 'Inventory Manager',
        reason: reason.trim(),
      });
      setSuccessMsg(
        `Updated simulated batch ${result.batch.batch_number} (${result.action}): ${result.previous_quantity_on_hand} -> ${result.new_quantity_on_hand} units.`,
      );
      setSelectedBatch(null);
      await loadData();
      onDataMutated?.();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Inventory adjustment failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const columns: TableColumn<InventoryBatchView>[] = [
    {
      key: 'batch',
      header: 'Batch',
      isRowHeader: true,
      render: (b) => (
        <div>
          <div className="font-mono text-xs font-semibold text-[#0f2744]">{b.batch_number}</div>
          <div className="text-xs text-slate-500">Recv {formatDate(b.received_date)}</div>
        </div>
      ),
    },
    {
      key: 'facility',
      header: 'Facility',
      render: (b) => (
        <div>
          <div className="font-medium text-slate-900">{b.facility_name}</div>
          <div className="text-xs text-slate-500">{b.facility_code}</div>
        </div>
      ),
    },
    {
      key: 'medicine',
      header: 'Medicine',
      render: (b) => (
        <div>
          <div className="font-medium text-slate-900">{b.medicine_name}</div>
          <div className="text-xs text-slate-500">
            {b.medicine_sku} · {formatInr(b.unit_cost)}/{b.unit}
          </div>
        </div>
      ),
    },
    {
      key: 'onHand',
      header: 'On Hand',
      align: 'right',
      render: (b) => (
        <span className="font-semibold text-slate-900">
          {formatNumber(b.quantity_on_hand)} {b.unit}
        </span>
      ),
    },
    {
      key: 'reserved',
      header: 'Reserved',
      align: 'right',
      render: (b) => (
        <span className={b.reserved_qty > 0 ? 'font-semibold text-amber-800' : 'text-slate-500'}>
          {formatNumber(b.reserved_qty)}
        </span>
      ),
    },
    {
      key: 'available',
      header: 'Available',
      align: 'right',
      render: (b) => (
        <span className={b.available_qty === 0 ? 'font-semibold text-rose-700' : 'font-semibold text-teal-800'}>
          {formatNumber(b.available_qty)}
        </span>
      ),
    },
    {
      key: 'expiry',
      header: 'Expiry',
      render: (b) => (
        <div className="flex flex-col gap-1">
          <span className="text-xs font-medium text-slate-800">{formatDate(b.expiry_date)}</span>
          <ExpiryBadge status={b.expiry_status} />
        </div>
      ),
    },
    {
      key: 'actions',
      header: 'Action',
      align: 'right',
      render: (b) => (
        <button
          type="button"
          onClick={() => openAdjustModal(b)}
          className="inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-[#0f2744] hover:border-teal-600 hover:text-teal-800"
        >
          <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
          Adjust
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <SimulationBanner />
      {successMsg && <SuccessBanner message={successMsg} onDismiss={() => setSuccessMsg(null)} />}
      {error && <ErrorAlert message={error} onRetry={() => void loadData()} />}

      {/* Filter Bar */}
      <search className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="flex flex-col gap-1">
            <label htmlFor={facSelectId} className="text-xs font-semibold text-slate-700">
              Facility
            </label>
            <select
              id={facSelectId}
              value={facilityFilter}
              onChange={(e) => setFacilityFilter(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="">All facilities ({facilities.length})</option>
              {facilities.map((f) => (
                <option key={f.id} value={String(f.id)}>
                  {f.code} — {f.name}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor={medSelectId} className="text-xs font-semibold text-slate-700">
              Medicine
            </label>
            <select
              id={medSelectId}
              value={medicineFilter}
              onChange={(e) => setMedicineFilter(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="">All medicines ({medicines.length})</option>
              {medicines.map((m) => (
                <option key={m.id} value={String(m.id)}>
                  {m.sku} — {m.name}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor={statusSelectId} className="text-xs font-semibold text-slate-700">
              Batch Expiry Status
            </label>
            <select
              id={statusSelectId}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="">All statuses</option>
              <option value="EXPIRED">EXPIRED</option>
              <option value="CRITICAL">CRITICAL (&le;30d)</option>
              <option value="WARNING">WARNING (31–60d)</option>
              <option value="WATCH">WATCH (61–90d)</option>
              <option value="HEALTHY">HEALTHY (&gt;90d)</option>
            </select>
          </div>

          <div className="flex items-end justify-between gap-2">
            <div className="text-xs text-slate-600">
              Showing <span className="font-semibold text-slate-900">{filteredBatches.length}</span>{' '}
              of {batches.length} batches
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
        <LoadingState message="Loading batch inventory..." />
      ) : filteredBatches.length === 0 ? (
        <EmptyState
          title="No matching batches found"
          description="Try clearing your facility, medicine, or search filters."
          actionLabel="Clear Filters"
          onAction={() => {
            setFacilityFilter('');
            setMedicineFilter('');
            setStatusFilter('');
          }}
        />
      ) : (
        <>
          <section className="grid gap-6 lg:grid-cols-2">
            <FacilityInventoryComparisonChart batches={filteredBatches} />
            <InventoryCategoryDonutChart batches={filteredBatches} medicines={medicines} />
          </section>
          <DataTable
            caption="Simulated batch inventory across healthcare facilities"
            columns={columns}
            rows={filteredBatches}
            rowKey={(b) => b.id}
          />
        </>
      )}

      {/* Inventory Adjustment Modal */}
      <NativeModal
        open={selectedBatch !== null}
        title={selectedBatch ? `Adjust Batch ${selectedBatch.batch_number}` : 'Adjust Batch'}
        onClose={() => setSelectedBatch(null)}
      >
        {selectedBatch && (
          <form onSubmit={(e) => void handleSubmitAdjustment(e)} className="space-y-4">
            <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
              <div className="font-semibold text-slate-900">
                {selectedBatch.medicine_name} · {selectedBatch.facility_name}
              </div>
              <div className="mt-1">
                On Hand: <strong>{selectedBatch.quantity_on_hand}</strong> · Reserved:{' '}
                <strong>{selectedBatch.reserved_qty}</strong> · Unreserved Available:{' '}
                <strong className="text-teal-800">{selectedBatch.available_qty}</strong>{' '}
                {selectedBatch.unit}
              </div>
            </div>

            <fieldset className="space-y-2">
              <legend className="text-xs font-semibold text-slate-700">Adjustment Action</legend>
              <div className="grid grid-cols-2 gap-2">
                {(['CONSUME', 'RESTOCK', 'DISPOSE_EXPIRED', 'CORRECTION'] as InventoryAdjustAction[]).map(
                  (opt) => (
                    <label
                      key={opt}
                      className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium ${
                        action === opt
                          ? 'border-teal-600 bg-teal-50 text-teal-900'
                          : 'border-slate-200 bg-white text-slate-700'
                      }`}
                    >
                      <input
                        type="radio"
                        name="adjust-action"
                        value={opt}
                        checked={action === opt}
                        onChange={() => handleActionChange(opt)}
                        className="accent-teal-700"
                      />
                      <span>{opt}</span>
                    </label>
                  ),
                )}
              </div>
            </fieldset>

            <div className="flex flex-col gap-1">
              <label htmlFor={qtyInputId} className="text-xs font-semibold text-slate-700">
                {action === 'CORRECTION'
                  ? `New Total On-Hand Quantity (min ${selectedBatch.reserved_qty} reserved)`
                  : action === 'DISPOSE_EXPIRED'
                    ? 'Disposal Confirmation Quantity (set to 0)'
                    : `Quantity (${selectedBatch.unit})`}
              </label>
              <input
                id={qtyInputId}
                type="number"
                min={0}
                step={1}
                required
                readOnly={action === 'DISPOSE_EXPIRED'}
                value={quantity}
                onChange={(e) => {
                  setQuantity(e.target.value);
                  setFormError(null);
                }}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm read-only:bg-slate-100"
              />
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor={actorInputId} className="text-xs font-semibold text-slate-700">
                Authorized Staff Name
              </label>
              <input
                id={actorInputId}
                type="text"
                required
                minLength={2}
                maxLength={80}
                value={actorName}
                onChange={(e) => {
                  setActorName(e.target.value);
                  setFormError(null);
                }}
                className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor={reasonInputId} className="text-xs font-semibold text-slate-700">
                Audit Reason
              </label>
              <textarea
                id={reasonInputId}
                rows={2}
                required
                minLength={3}
                maxLength={240}
                value={reason}
                onChange={(e) => {
                  setReason(e.target.value);
                  setFormError(null);
                }}
                className="rounded-lg border border-slate-300 p-3 text-sm"
              />
            </div>

            {formError && <ErrorAlert message={formError} />}

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setSelectedBatch(null)}
                disabled={submitting}
                className="min-h-10 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="min-h-10 rounded-lg bg-[#0f2744] px-4 py-2 text-sm font-semibold text-white hover:bg-[#091a30] disabled:opacity-50"
              >
                {submitting ? 'Saving...' : 'Confirm Simulated Adjustment'}
              </button>
            </div>
          </form>
        )}
      </NativeModal>
    </div>
  );
}
