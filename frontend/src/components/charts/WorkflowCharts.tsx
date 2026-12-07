import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type {
  ProcurementPlanItem,
  ProcurementUrgency,
  RedistributionRecommendation,
  TransferProposalResponse,
  TransferStatus,
} from '../../types/supplyChain';
import { formatInr, formatNumber } from '../../utils/formatters';
import { CHART_COLORS, ChartCard, TOOLTIP_CONTENT_STYLE } from './chartTheme';

const TRANSFER_STATUS_COLORS: Record<TransferStatus, string> = {
  PROPOSED: CHART_COLORS.amber,
  APPROVED: CHART_COLORS.blue,
  DISPATCHED: CHART_COLORS.teal,
  RECEIVED: CHART_COLORS.mint,
  REJECTED: CHART_COLORS.red,
  CANCELLED: CHART_COLORS.axisText,
};

const URGENCY_COLORS: Record<ProcurementUrgency, string> = {
  URGENT: CHART_COLORS.red,
  STANDARD: CHART_COLORS.blue,
  NOT_NEEDED: CHART_COLORS.mint,
};

export function DonorVsRecipientStockChart({
  recommendations,
}: {
  recommendations: RedistributionRecommendation[];
}) {
  const data = recommendations.slice(0, 6).map((r) => ({
    route: `${r.source_facility_code.replace('SIM-FAC-', 'F')}→${r.destination_facility_code.replace('SIM-FAC-', 'F')} (${r.medicine_sku.replace('SIM-MED-', 'M')})`,
    fullName: `${r.source_facility_name} → ${r.destination_facility_name} (${r.medicine_name})`,
    donorAvailable: r.donor_available_before,
    feasibleTransfer: r.feasible_qty,
    recipientStock: r.recipient_usable_before,
  }));

  if (data.length === 0) return null;

  return (
    <ChartCard
      title="Donor vs. Recipient Stock & Feasible Transfer"
      subtitle="Units"
      caption="Compares donor available stock, safety-stock-compliant transfer quantity, and recipient usable stock."
    >
      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={data}
            layout="vertical"
            margin={{ top: 4, right: 16, left: 16, bottom: 4 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} horizontal={false} />
            <XAxis type="number" tick={{ fill: CHART_COLORS.axisText, fontSize: 11 }} />
            <YAxis
              type="category"
              dataKey="route"
              width={110}
              tick={{ fill: CHART_COLORS.slateText, fontSize: 11 }}
            />
            <Tooltip
              formatter={(val: number, name: string) => [`${formatNumber(val)} units`, name]}
              labelFormatter={(_label, payload) => payload?.[0]?.payload?.fullName ?? String(_label)}
              contentStyle={TOOLTIP_CONTENT_STYLE}
            />
            <Legend wrapperStyle={{ fontSize: '12px' }} />
            <Bar
              dataKey="donorAvailable"
              name="Donor Available"
              fill={CHART_COLORS.teal}
              radius={[0, 4, 4, 0]}
              animationDuration={450}
            />
            <Bar
              dataKey="feasibleTransfer"
              name="Feasible Transfer"
              fill={CHART_COLORS.mint}
              radius={[0, 4, 4, 0]}
              animationDuration={450}
            />
            <Bar
              dataKey="recipientStock"
              name="Recipient Usable"
              fill={CHART_COLORS.blue}
              radius={[0, 4, 4, 0]}
              animationDuration={450}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function TransferStatusDonutChart({
  transfers,
}: {
  transfers: TransferProposalResponse[];
}) {
  const counts = new Map<TransferStatus, number>();
  for (const t of transfers) {
    counts.set(t.status, (counts.get(t.status) ?? 0) + 1);
  }

  const orderedStatuses: TransferStatus[] = [
    'PROPOSED',
    'APPROVED',
    'DISPATCHED',
    'RECEIVED',
    'REJECTED',
  ];
  const data = orderedStatuses
    .map((status) => ({
      name: status,
      value: counts.get(status) ?? 0,
      color: TRANSFER_STATUS_COLORS[status],
    }))
    .filter((d) => d.value > 0);

  if (data.length === 0) return null;

  return (
    <ChartCard
      title="Transfer Proposal Lifecycle Status"
      subtitle={`${transfers.length} proposals`}
      caption="Breakdown of simulated redistribution proposals across governance stages."
    >
      <div className="grid items-center gap-4 sm:grid-cols-[1fr_auto]">
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data}
                dataKey="value"
                nameKey="name"
                innerRadius={54}
                outerRadius={82}
                paddingAngle={3}
                stroke="#ffffff"
                strokeWidth={2}
                animationDuration={450}
              >
                {data.map((entry) => (
                  <Cell key={entry.name} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip
                formatter={(val: number, name: string) => [`${formatNumber(val)} proposals`, name]}
                contentStyle={TOOLTIP_CONTENT_STYLE}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <ul className="space-y-2 pr-2 text-xs">
          {orderedStatuses.map((status) => (
            <li key={status} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-2 font-medium text-slate-700">
                <span
                  className="inline-block h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: TRANSFER_STATUS_COLORS[status] }}
                  aria-hidden="true"
                />
                {status}
              </span>
              <span className="font-semibold text-slate-900">
                {formatNumber(counts.get(status) ?? 0)}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </ChartCard>
  );
}

export function ProcurementBudgetChart({ items }: { items: ProcurementPlanItem[] }) {
  const actionable = items
    .filter((item) => item.needs_procurement)
    .slice(0, 7)
    .map((item) => ({
      label: `${item.facility_code.replace('SIM-', '')} · ${item.medicine_sku.replace('SIM-', '')}`,
      fullName: `${item.facility_name} — ${item.medicine_name} (${item.recommended_order_qty} ${item.unit})`,
      cost: Number(item.estimated_total_cost),
      qty: item.recommended_order_qty,
      urgency: item.urgency,
    }));

  if (actionable.length === 0) return null;

  return (
    <ChartCard
      title="Priority Procurement Expenditure"
      subtitle="INR (Actionable ROP orders)"
      caption="Estimated INR expenditure for recommended replenishment orders colored by urgency."
    >
      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={actionable}
            layout="vertical"
            margin={{ top: 4, right: 16, left: 16, bottom: 4 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} horizontal={false} />
            <XAxis type="number" tick={{ fill: CHART_COLORS.axisText, fontSize: 11 }} />
            <YAxis
              type="category"
              dataKey="label"
              width={106}
              tick={{ fill: CHART_COLORS.slateText, fontSize: 11 }}
            />
            <Tooltip
              formatter={(val: number) => [formatInr(val), 'Est. Cost (INR)']}
              labelFormatter={(_label, payload) => payload?.[0]?.payload?.fullName ?? String(_label)}
              contentStyle={TOOLTIP_CONTENT_STYLE}
            />
            <Bar dataKey="cost" name="Est. Cost (INR)" radius={[0, 4, 4, 0]} animationDuration={450}>
              {actionable.map((entry) => (
                <Cell
                  key={entry.label}
                  fill={entry.urgency === 'URGENT' ? CHART_COLORS.red : CHART_COLORS.teal}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function ProcurementUrgencyDonutChart({ items }: { items: ProcurementPlanItem[] }) {
  const counts = new Map<ProcurementUrgency, number>();
  for (const item of items) {
    counts.set(item.urgency, (counts.get(item.urgency) ?? 0) + 1);
  }

  const ordered: ProcurementUrgency[] = ['URGENT', 'STANDARD', 'NOT_NEEDED'];
  const data = ordered
    .map((u) => ({
      name: u === 'NOT_NEEDED' ? 'COVERED' : u,
      value: counts.get(u) ?? 0,
      color: URGENCY_COLORS[u],
    }))
    .filter((d) => d.value > 0);

  if (data.length === 0) return null;

  return (
    <ChartCard
      title="Reorder Urgency Distribution"
      subtitle={`${items.length} evaluated pairs`}
      caption="Proportion of evaluated facility-medicine pairs requiring urgent vs. standard procurement."
    >
      <div className="grid items-center gap-4 sm:grid-cols-[1fr_auto]">
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data}
                dataKey="value"
                nameKey="name"
                innerRadius={54}
                outerRadius={82}
                paddingAngle={3}
                stroke="#ffffff"
                strokeWidth={2}
                animationDuration={450}
              >
                {data.map((entry) => (
                  <Cell key={entry.name} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip
                formatter={(val: number, name: string) => [`${formatNumber(val)} items`, name]}
                contentStyle={TOOLTIP_CONTENT_STYLE}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <ul className="space-y-2 pr-2 text-xs">
          {ordered.map((u) => (
            <li key={u} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-2 font-medium text-slate-700">
                <span
                  className="inline-block h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: URGENCY_COLORS[u] }}
                  aria-hidden="true"
                />
                {u === 'NOT_NEEDED' ? 'COVERED' : u}
              </span>
              <span className="font-semibold text-slate-900">
                {formatNumber(counts.get(u) ?? 0)}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </ChartCard>
  );
}
