import { useCallback, useEffect, useId, useMemo, useState } from 'react';
import { RefreshCw, ShoppingCart } from 'lucide-react';
import {
  createProcurementOrder,
  fetchProcurementOrders,
  fetchProcurementPlan,
} from '../api/client';
import {
  ConfirmDialog,
  DataTable,
  EmptyState,
  ErrorAlert,
  LoadingState,
  ProcurementBudgetChart,
  ProcurementUrgencyDonutChart,
  SimulationBanner,
  SuccessBanner,
  UrgencyBadge,
  type TableColumn,
} from '../components';
import type { ProcurementOrderResponse, ProcurementPlanItem } from '../types/supplyChain';
import { formatDate, formatDateTime, formatInr, formatNumber } from '../utils/formatters';

interface ProcurementPageProps {
  globalSearch: string;
  onDataMutated?: () => void;
}

export function ProcurementPage({ globalSearch, onDataMutated }: ProcurementPageProps) {
  const [plan, setPlan] = useState<ProcurementPlanItem[]>([]);
  const [orders, setOrders] = useState<ProcurementOrderResponse[]>([]);
  const [urgencyFilter, setUrgencyFilter] = useState('');
  const [actionableOnly, setActionableOnly] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Order creation modal state
  const [selectedItem, setSelectedItem] = useState<ProcurementPlanItem | null>(null);
  const [orderedQty, setOrderedQty] = useState('');
  const [orderStatus, setOrderStatus] = useState<'SUBMITTED' | 'DRAFT'>('SUBMITTED');
  const [createdBy, setCreatedBy] = useState('Procurement Officer Rao');
  const [orderError, setOrderError] = useState<string | null>(null);
  const [orderBusy, setOrderBusy] = useState(false);

  const urgencySelectId = useId();
  const actionableCheckId = useId();
  const orderQtyId = useId();
  const orderActorId = useId();

  const loadData = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [planData, orderData] = await Promise.all([
        fetchProcurementPlan({ only_actionable: actionableOnly }, signal),
        fetchProcurementOrders({}, signal),
      ]);
      setPlan(planData);
      setOrders(orderData);
    } catch (err) {
      if ((err as { name?: string }).name === 'AbortError') return;
      setError(err instanceof Error ? err.message : 'Unable to load procurement planning.');
    } finally {
      setLoading(false);
    }
  }, [actionableOnly]);

  useEffect(() => {
    const controller = new AbortController();
    void loadData(controller.signal);
    return () => controller.abort();
  }, [loadData]);

  const filteredPlan = useMemo(() => {
    const q = globalSearch.trim().toLowerCase();
    return plan.filter((item) => {
      if (urgencyFilter && item.urgency !== urgencyFilter) return false;
      if (q) {
        const hay = `${item.facility_name} ${item.medicine_name} ${item.medicine_sku}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [plan, urgencyFilter, globalSearch]);

  const openOrderModal = (item: ProcurementPlanItem) => {
    setSelectedItem(item);
    setOrderedQty(String(Math.max(item.recommended_order_qty, 1)));
    setOrderStatus('SUBMITTED');
    setOrderError(null);
  };

  const handleConfirmOrder = async () => {
    if (!selectedItem) return;
    const qtyNum = Number(orderedQty);
    if (!Number.isInteger(qtyNum) || qtyNum <= 0) {
      setOrderError('Order quantity must be a positive whole number.');
      return;
    }
    if (createdBy.trim().length < 2) {
      setOrderError('Officer name must be at least 2 characters.');
      return;
    }

    setOrderBusy(true);
    setOrderError(null);
    try {
      const created = await createProcurementOrder({
        facility_id: selectedItem.facility_id,
        medicine_id: selectedItem.medicine_id,
        ordered_qty: qtyNum,
        status: orderStatus,
        created_by: createdBy.trim(),
      });
      setSelectedItem(null);
      setSuccessMsg(
        `Created simulated procurement order ${created.order_code} (${created.status}) for ${formatNumber(created.ordered_qty)} ${created.unit} (${formatInr(created.estimated_total_cost)}). No real-world purchase was placed.`,
      );
      await loadData();
      onDataMutated?.();
    } catch (err) {
      setOrderError(err instanceof Error ? err.message : 'Failed to create procurement order.');
    } finally {
      setOrderBusy(false);
    }
  };

  const planColumns: TableColumn<ProcurementPlanItem>[] = [
    {
      key: 'item',
      header: 'Medicine & Facility',
      isRowHeader: true,
      render: (p) => (
        <div>
          <div className="font-semibold text-slate-900">{p.medicine_name}</div>
          <div className="text-xs text-slate-600">
            {p.facility_name} ({p.facility_code})
          </div>
        </div>
      ),
    },
    {
      key: 'effective',
      header: 'Effective Stock',
      align: 'right',
      render: (p) => (
        <div>
          <div className="font-semibold text-slate-900">
            {formatNumber(p.effective_stock)} {p.unit}
          </div>
          <div className="text-[11px] text-slate-500">
            {p.usable_stock} usable + {p.inbound_po_qty} PO + {p.approved_inbound_transfer_qty} trf
          </div>
        </div>
      ),
    },
    {
      key: 'rop',
      header: 'ROP / Lead Time',
      align: 'right',
      render: (p) => (
        <div>
          <div className="font-medium text-slate-900">ROP {formatNumber(p.reorder_point)}</div>
          <div className="text-[11px] text-slate-500">
            LT {p.lead_time_days}d · SS {p.safety_stock}
          </div>
        </div>
      ),
    },
    {
      key: 'recQty',
      header: 'Recommended Order',
      align: 'right',
      render: (p) => (
        <div>
          <div className="font-bold text-[#0f2744]">
            {formatNumber(p.recommended_order_qty)} {p.unit}
          </div>
          <div className="text-[11px] text-slate-500">ETA {formatDate(p.estimated_delivery_date)}</div>
        </div>
      ),
    },
    {
      key: 'cost',
      header: 'Est. Cost (INR)',
      align: 'right',
      render: (p) => (
        <span className="font-semibold text-slate-900">{formatInr(p.estimated_total_cost)}</span>
      ),
    },
    {
      key: 'urgency',
      header: 'Urgency',
      render: (p) => <UrgencyBadge urgency={p.urgency} />,
    },
    {
      key: 'action',
      header: 'Action',
      align: 'right',
      render: (p) => (
        <button
          type="button"
          onClick={() => openOrderModal(p)}
          className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-[#0f2744] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#091a30]"
        >
          <ShoppingCart className="h-3.5 w-3.5" aria-hidden="true" />
          Create PO
        </button>
      ),
    },
  ];

  const orderColumns: TableColumn<ProcurementOrderResponse>[] = [
    {
      key: 'code',
      header: 'Order Code',
      isRowHeader: true,
      render: (o) => (
        <div>
          <div className="font-mono text-xs font-bold text-[#0f2744]">{o.order_code}</div>
          <div className="text-[11px] text-slate-500">{formatDateTime(o.created_at)}</div>
        </div>
      ),
    },
    {
      key: 'med',
      header: 'Facility & Medicine',
      render: (o) => (
        <div>
          <div className="font-semibold text-slate-900">{o.medicine_name}</div>
          <div className="text-xs text-slate-600">{o.facility_name}</div>
        </div>
      ),
    },
    {
      key: 'qty',
      header: 'Ordered Qty',
      align: 'right',
      render: (o) => (
        <span className="font-semibold text-slate-900">
          {formatNumber(o.ordered_qty)} {o.unit}
        </span>
      ),
    },
    {
      key: 'eta',
      header: 'Expected Delivery',
      render: (o) => (
        <div className="text-xs text-slate-700">
          {formatDate(o.expected_delivery_date)} ({o.estimated_lead_time_days}d)
        </div>
      ),
    },
    {
      key: 'cost',
      header: 'Est. Total (INR)',
      align: 'right',
      render: (o) => (
        <span className="font-semibold text-slate-900">{formatInr(o.estimated_total_cost)}</span>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (o) => (
        <div className="flex items-center gap-1.5">
          <UrgencyBadge urgency={o.urgency} />
          <span className="rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-800">
            {o.status}
          </span>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <SimulationBanner notice="Recommended orders do not place real purchases. Creating a procurement order records a simulated inbound purchase order and logs an audit entry." />

      {successMsg && <SuccessBanner message={successMsg} onDismiss={() => setSuccessMsg(null)} />}
      {error && <ErrorAlert message={error} onRetry={() => void loadData()} />}

      <search className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-wrap items-end gap-4">
            <div className="flex flex-col gap-1">
              <label htmlFor={urgencySelectId} className="text-xs font-semibold text-slate-700">
                Urgency
              </label>
              <select
                id={urgencySelectId}
                value={urgencyFilter}
                onChange={(e) => setUrgencyFilter(e.target.value)}
                className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"
              >
                <option value="">All urgencies</option>
                <option value="URGENT">URGENT</option>
                <option value="STANDARD">STANDARD</option>
                <option value="NOT_NEEDED">COVERED</option>
              </select>
            </div>

            <label
              htmlFor={actionableCheckId}
              className="flex min-h-10 cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 text-xs font-semibold text-slate-800"
            >
              <input
                id={actionableCheckId}
                type="checkbox"
                checked={actionableOnly}
                onChange={(e) => setActionableOnly(e.target.checked)}
                className="h-4 w-4 accent-teal-700"
              />
              <span>Show only items at/below Reorder Point</span>
            </label>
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
      </search>

      {loading ? (
        <LoadingState message="Calculating reorder points and procurement budgets..." />
      ) : (
        <>
          {filteredPlan.length === 0 ? (
            <EmptyState
              title="No procurement recommendations match filters"
              description="Uncheck 'Show only items at/below Reorder Point' or clear urgency filters to inspect all items."
            />
          ) : (
            <>
              <section className="grid gap-6 lg:grid-cols-2">
                <ProcurementBudgetChart items={filteredPlan} />
                <ProcurementUrgencyDonutChart items={filteredPlan} />
              </section>
              <section className="space-y-2">
                <h2 className="text-base font-semibold text-[#0f2744]">
                  Reorder Recommendations ({filteredPlan.length})
                </h2>
                <DataTable
                  caption="Procurement reorder point recommendations"
                  columns={planColumns}
                  rows={filteredPlan}
                  rowKey={(p) => `${p.facility_id}-${p.medicine_id}`}
                />
              </section>
            </>
          )}

          <section className="space-y-3">
            <h2 className="text-base font-semibold text-[#0f2744]">
              Simulated Procurement Orders ({orders.length})
            </h2>
            {orders.length === 0 ? (
              <EmptyState
                title="No simulated procurement orders created yet"
                description="Use 'Create PO' on any recommendation above to record a simulated inbound purchase order."
              />
            ) : (
              <DataTable
                caption="Created simulated procurement orders"
                columns={orderColumns}
                rows={orders}
                rowKey={(o) => o.id}
              />
            )}
          </section>
        </>
      )}

      <ConfirmDialog
        open={selectedItem !== null}
        title={selectedItem ? `Create Simulated PO: ${selectedItem.medicine_name}` : 'Create Simulated PO'}
        description={
          selectedItem
            ? `Creates a simulated procurement order for ${selectedItem.facility_name}. This demonstration action updates inbound procurement tracking and audit history, and does NOT place a real-world purchase.`
            : ''
        }
        confirmLabel="Create Simulated Order"
        confirmTone="navy"
        busy={orderBusy}
        onCancel={() => setSelectedItem(null)}
        onConfirm={() => void handleConfirmOrder()}
      >
        {selectedItem && (
          <div className="space-y-3">
            <div className="rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
              ROP: <strong>{selectedItem.reorder_point}</strong> · Effective Stock:{' '}
              <strong>{selectedItem.effective_stock}</strong> · Recommended Qty:{' '}
              <strong>{selectedItem.recommended_order_qty}</strong> {selectedItem.unit} · Unit Cost:{' '}
              <strong>{formatInr(selectedItem.unit_cost)}</strong>
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor={orderQtyId} className="text-xs font-semibold text-slate-700">
                Order Quantity ({selectedItem.unit})
              </label>
              <input
                id={orderQtyId}
                type="number"
                min={1}
                step={1}
                required
                value={orderedQty}
                onChange={(e) => setOrderedQty(e.target.value)}
                className="min-h-10 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>

            <fieldset className="space-y-1">
              <legend className="text-xs font-semibold text-slate-700">Simulated Order Status</legend>
              <div className="flex gap-3 text-xs">
                {(['SUBMITTED', 'DRAFT'] as const).map((st) => (
                  <label key={st} className="flex items-center gap-1.5 font-medium">
                    <input
                      type="radio"
                      name="po-status"
                      value={st}
                      checked={orderStatus === st}
                      onChange={() => setOrderStatus(st)}
                      className="accent-teal-700"
                    />
                    <span>{st}</span>
                  </label>
                ))}
              </div>
            </fieldset>

            <div className="flex flex-col gap-1">
              <label htmlFor={orderActorId} className="text-xs font-semibold text-slate-700">
                Procurement Officer Name
              </label>
              <input
                id={orderActorId}
                type="text"
                required
                minLength={2}
                value={createdBy}
                onChange={(e) => setCreatedBy(e.target.value)}
                className="min-h-10 rounded-lg border border-slate-300 px-3 text-sm"
              />
            </div>

            {orderError && <ErrorAlert message={orderError} />}
          </div>
        )}
      </ConfirmDialog>
    </div>
  );
}
