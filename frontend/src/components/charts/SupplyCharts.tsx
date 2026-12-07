import {
  Area,
  AreaChart,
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
  BatchExpiryAssessment,
  ExpiryStatus,
  InventoryBatchView,
  MedicineSummary,
  StockoutPrediction,
  StockoutRiskLevel,
} from '../../types/supplyChain';
import { formatInr, formatNumber } from '../../utils/formatters';
import {
  CATEGORY_SERIES_PALETTE,
  CHART_COLORS,
  ChartCard,
  TOOLTIP_CONTENT_STYLE,
} from './chartTheme';

const RISK_COLORS: Record<StockoutRiskLevel, string> = {
  CRITICAL: CHART_COLORS.red,
  HIGH: CHART_COLORS.amber,
  MODERATE: CHART_COLORS.blue,
  LOW: CHART_COLORS.mint,
};

const EXPIRY_COLORS: Record<ExpiryStatus, string> = {
  EXPIRED: CHART_COLORS.redDark,
  CRITICAL: CHART_COLORS.red,
  WARNING: CHART_COLORS.amber,
  WATCH: CHART_COLORS.blue,
  HEALTHY: CHART_COLORS.mint,
};

export function StockoutRiskChart({
  counts,
}: {
  counts: Record<StockoutRiskLevel, number>;
}) {
  const data = (['CRITICAL', 'HIGH', 'MODERATE', 'LOW'] as StockoutRiskLevel[])
    .map((level) => ({
      name: level,
      value: counts[level] ?? 0,
      color: RISK_COLORS[level],
    }))
    .filter((d) => d.value > 0);

  const total = data.reduce((sum, d) => sum + d.value, 0);

  if (total === 0) return null;

  return (
    <ChartCard
      title="Stockout Risk Distribution"
      subtitle={`${formatNumber(total)} pairs`}
      caption="Share of active facility-medicine pairs by deterministic stockout severity."
    >
      <div className="grid items-center gap-4 sm:grid-cols-[1fr_auto]">
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data}
                dataKey="value"
                nameKey="name"
                innerRadius={56}
                outerRadius={84}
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
                formatter={(val: number, name: string) => [`${formatNumber(val)} pairs`, name]}
                contentStyle={TOOLTIP_CONTENT_STYLE}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <ul className="space-y-2 pr-2 text-xs">
          {(['CRITICAL', 'HIGH', 'MODERATE', 'LOW'] as StockoutRiskLevel[]).map((level) => (
            <li key={level} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-2 font-medium text-slate-700">
                <span
                  className="inline-block h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: RISK_COLORS[level] }}
                  aria-hidden="true"
                />
                {level}
              </span>
              <span className="font-semibold text-slate-900">
                {formatNumber(counts[level] ?? 0)}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </ChartCard>
  );
}

export function ExpiryStatusChart({
  counts,
}: {
  counts: Record<ExpiryStatus, number>;
}) {
  const data = (['EXPIRED', 'CRITICAL', 'WARNING', 'WATCH', 'HEALTHY'] as ExpiryStatus[]).map(
    (status) => ({
      status,
      batches: counts[status] ?? 0,
    }),
  );

  return (
    <ChartCard
      title="Batch Expiry Horizon"
      subtitle="Batches by window"
      caption="Batch counts grouped by remaining shelf-life window from today."
    >
      <div className="h-56 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} vertical={false} />
            <XAxis dataKey="status" tick={{ fill: CHART_COLORS.slateText, fontSize: 11 }} />
            <YAxis allowDecimals={false} tick={{ fill: CHART_COLORS.axisText, fontSize: 12 }} />
            <Tooltip
              formatter={(val: number) => [`${formatNumber(val)} batches`, 'Count']}
              contentStyle={TOOLTIP_CONTENT_STYLE}
            />
            <Bar dataKey="batches" name="Batches" radius={[6, 6, 0, 0]} animationDuration={450}>
              {data.map((entry) => (
                <Cell key={entry.status} fill={EXPIRY_COLORS[entry.status]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function FacilityInventoryComparisonChart({
  batches,
  title = 'Facility-Wise Inventory: Available vs. Reserved',
}: {
  batches: InventoryBatchView[];
  title?: string;
}) {
  const byFacility = new Map<
    string,
    { label: string; facilityName: string; available: number; reserved: number; total: number }
  >();

  for (const b of batches) {
    const existing = byFacility.get(b.facility_code) ?? {
      label: b.facility_code.replace('SIM-', ''),
      facilityName: b.facility_name,
      available: 0,
      reserved: 0,
      total: 0,
    };
    existing.available += b.available_qty;
    existing.reserved += b.reserved_qty;
    existing.total += b.quantity_on_hand;
    byFacility.set(b.facility_code, existing);
  }

  const data = Array.from(byFacility.values())
    .sort((a, b) => b.total - a.total)
    .slice(0, 8);

  if (data.length === 0) return null;

  return (
    <ChartCard
      title={title}
      subtitle="Units (stacked)"
      caption="Compares unreserved available stock against stock reserved for approved transfers across facilities."
    >
      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={data}
            layout="vertical"
            margin={{ top: 4, right: 16, left: 8, bottom: 4 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} horizontal={false} />
            <XAxis type="number" tick={{ fill: CHART_COLORS.axisText, fontSize: 11 }} />
            <YAxis
              type="category"
              dataKey="label"
              width={66}
              tick={{ fill: CHART_COLORS.slateText, fontSize: 11 }}
            />
            <Tooltip
              formatter={(val: number, name: string) => [formatNumber(val), name]}
              labelFormatter={(_label, payload) =>
                payload?.[0]?.payload?.facilityName ?? String(_label)
              }
              contentStyle={TOOLTIP_CONTENT_STYLE}
            />
            <Legend wrapperStyle={{ fontSize: '12px' }} />
            <Bar
              dataKey="available"
              name="Available Units"
              stackId="inv"
              fill={CHART_COLORS.teal}
              radius={[0, 0, 0, 0]}
              animationDuration={450}
            />
            <Bar
              dataKey="reserved"
              name="Reserved Units"
              stackId="inv"
              fill={CHART_COLORS.blueLight}
              radius={[0, 4, 4, 0]}
              animationDuration={450}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function InventoryCategoryDonutChart({
  batches,
  medicines,
}: {
  batches: InventoryBatchView[];
  medicines: MedicineSummary[];
}) {
  const medCategory = new Map<number, string>(medicines.map((m) => [m.id, m.category]));
  const totals = new Map<string, number>();

  for (const b of batches) {
    const cat = medCategory.get(b.medicine_id) ?? 'Other';
    totals.set(cat, (totals.get(cat) ?? 0) + b.quantity_on_hand);
  }

  const data = Array.from(totals.entries())
    .map(([name, value], idx) => ({
      name,
      value,
      color: CATEGORY_SERIES_PALETTE[idx % CATEGORY_SERIES_PALETTE.length],
    }))
    .filter((d) => d.value > 0)
    .sort((a, b) => b.value - a.value);

  if (data.length === 0) return null;

  return (
    <ChartCard
      title="Inventory Composition by Medicine Category"
      subtitle="On-hand units"
      caption="Distribution of simulated on-hand stock units grouped by therapeutic category."
    >
      <div className="grid items-center gap-4 sm:grid-cols-[1fr_auto]">
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={data}
                dataKey="value"
                nameKey="name"
                innerRadius={56}
                outerRadius={86}
                paddingAngle={2}
                stroke="#ffffff"
                strokeWidth={2}
                animationDuration={450}
              >
                {data.map((entry) => (
                  <Cell key={entry.name} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip
                formatter={(val: number, name: string) => [`${formatNumber(val)} units`, name]}
                contentStyle={TOOLTIP_CONTENT_STYLE}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <ul className="max-h-56 space-y-1.5 overflow-auto pr-2 text-xs">
          {data.map((entry) => (
            <li key={entry.name} className="flex items-center justify-between gap-4">
              <span className="flex items-center gap-2 text-slate-700">
                <span
                  className="inline-block h-2.5 w-2.5 shrink-0 rounded-full"
                  style={{ backgroundColor: entry.color }}
                  aria-hidden="true"
                />
                <span className="truncate">{entry.name}</span>
              </span>
              <span className="font-semibold text-slate-900">{formatNumber(entry.value)}</span>
            </li>
          ))}
        </ul>
      </div>
    </ChartCard>
  );
}

export function StockRunwayChart({ items }: { items: StockoutPrediction[] }) {
  const chartItems = items
    .filter((item) => item.has_active_demand && item.days_remaining !== null)
    .slice(0, 8)
    .map((item) => ({
      label: `${item.facility_code.replace('SIM-', '')} · ${item.medicine_sku.replace('SIM-', '')}`,
      fullName: `${item.facility_name} — ${item.medicine_name}`,
      daysRemaining: item.days_remaining ?? 0,
      leadTime: item.lead_time_days,
      risk: item.risk_level,
    }));

  if (chartItems.length === 0) return null;

  return (
    <ChartCard
      title="Estimated Days Remaining vs. Lead Time"
      subtitle="Days"
      caption="Horizontal comparison of predicted days of usable stock remaining against supplier lead time."
    >
      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={chartItems}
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
              formatter={(val: number, name: string) => [`${val} days`, name]}
              labelFormatter={(_label, payload) => payload?.[0]?.payload?.fullName ?? String(_label)}
              contentStyle={TOOLTIP_CONTENT_STYLE}
            />
            <Legend wrapperStyle={{ fontSize: '12px' }} />
            <Bar dataKey="daysRemaining" name="Days Remaining" radius={[0, 4, 4, 0]} animationDuration={450}>
              {chartItems.map((entry) => (
                <Cell key={entry.label} fill={RISK_COLORS[entry.risk]} />
              ))}
            </Bar>
            <Bar
              dataKey="leadTime"
              name="Lead Time (Days)"
              fill={CHART_COLORS.blueLight}
              radius={[0, 4, 4, 0]}
              animationDuration={450}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function StockVsDemandAreaChart({ items }: { items: StockoutPrediction[] }) {
  const chartItems = items
    .filter((item) => item.has_active_demand)
    .slice(0, 10)
    .map((item) => ({
      label: `${item.facility_code.replace('SIM-FAC-', 'F')}-${item.medicine_sku.replace('SIM-MED-', 'M')}`,
      fullName: `${item.facility_name} — ${item.medicine_name}`,
      usableStock: item.usable_stock,
      leadTimeDemand: Math.round(item.avg_daily_consumption * item.lead_time_days),
      recentAdc: item.recent_7d_adc,
      priorAdc: item.prior_23d_adc,
    }));

  if (chartItems.length === 0) return null;

  return (
    <ChartCard
      title="Usable Stock vs. Lead-Time Demand & Daily Consumption"
      subtitle="Units & Units/Day"
      caption="Compares current usable stock against projected lead-time demand (ADC × lead time) across lowest-runway items."
    >
      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartItems} margin={{ top: 8, right: 12, left: -4, bottom: 0 }}>
            <defs>
              <linearGradient id="srotivaTealFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={CHART_COLORS.teal} stopOpacity={0.28} />
                <stop offset="95%" stopColor={CHART_COLORS.teal} stopOpacity={0.03} />
              </linearGradient>
              <linearGradient id="srotivaBlueFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={CHART_COLORS.blue} stopOpacity={0.22} />
                <stop offset="95%" stopColor={CHART_COLORS.blue} stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} vertical={false} />
            <XAxis dataKey="label" tick={{ fill: CHART_COLORS.slateText, fontSize: 11 }} />
            <YAxis tick={{ fill: CHART_COLORS.axisText, fontSize: 11 }} />
            <Tooltip
              formatter={(val: number, name: string) => [formatNumber(val), name]}
              labelFormatter={(_label, payload) => payload?.[0]?.payload?.fullName ?? String(_label)}
              contentStyle={TOOLTIP_CONTENT_STYLE}
            />
            <Legend wrapperStyle={{ fontSize: '12px' }} />
            <Area
              type="monotone"
              dataKey="usableStock"
              name="Usable Stock (Units)"
              stroke={CHART_COLORS.teal}
              strokeWidth={2.25}
              fill="url(#srotivaTealFill)"
              animationDuration={450}
            />
            <Area
              type="monotone"
              dataKey="leadTimeDemand"
              name="Lead-Time Demand (Units)"
              stroke={CHART_COLORS.blue}
              strokeWidth={2}
              fill="url(#srotivaBlueFill)"
              animationDuration={450}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function ConsumptionTrendAreaChart({ items }: { items: StockoutPrediction[] }) {
  const chartItems = items
    .filter((item) => item.has_active_demand)
    .slice(0, 10)
    .map((item) => ({
      label: `${item.facility_code.replace('SIM-FAC-', 'F')}-${item.medicine_sku.replace('SIM-MED-', 'M')}`,
      fullName: `${item.facility_name} — ${item.medicine_name}`,
      recent7d: item.recent_7d_adc,
      prior23d: item.prior_23d_adc,
    }));

  if (chartItems.length === 0) return null;

  return (
    <ChartCard
      title="Recent 7-Day vs. Prior 23-Day Daily Consumption"
      subtitle="Units / Day"
      caption="Highlights demand acceleration where recent 7-day average daily consumption exceeds the prior 23-day baseline."
    >
      <div className="h-60 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartItems} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
            <defs>
              <linearGradient id="srotivaMintFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={CHART_COLORS.teal} stopOpacity={0.25} />
                <stop offset="95%" stopColor={CHART_COLORS.teal} stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} vertical={false} />
            <XAxis dataKey="label" tick={{ fill: CHART_COLORS.slateText, fontSize: 11 }} />
            <YAxis tick={{ fill: CHART_COLORS.axisText, fontSize: 11 }} />
            <Tooltip
              formatter={(val: number, name: string) => [`${val} units/day`, name]}
              labelFormatter={(_label, payload) => payload?.[0]?.payload?.fullName ?? String(_label)}
              contentStyle={TOOLTIP_CONTENT_STYLE}
            />
            <Legend wrapperStyle={{ fontSize: '12px' }} />
            <Area
              type="monotone"
              dataKey="recent7d"
              name="Recent 7d ADC"
              stroke={CHART_COLORS.teal}
              strokeWidth={2.25}
              fill="url(#srotivaMintFill)"
              animationDuration={450}
            />
            <Area
              type="monotone"
              dataKey="prior23d"
              name="Prior 23d ADC"
              stroke={CHART_COLORS.blue}
              strokeWidth={2}
              fillOpacity={0}
              animationDuration={450}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function WastageExposureChart({ items }: { items: BatchExpiryAssessment[] }) {
  const wastageItems = items
    .filter((item) => item.projected_wastage_units > 0)
    .slice(0, 7)
    .map((item) => ({
      batch: item.batch_number,
      fullName: `${item.batch_number} · ${item.medicine_name} (${item.facility_code})`,
      wastageValue: Number(item.projected_wastage_value),
      wastageUnits: item.projected_wastage_units,
      status: item.expiry_status,
    }));

  if (wastageItems.length === 0) return null;

  return (
    <ChartCard
      title="Top Projected Expiry Wastage Value"
      subtitle="INR (FEFO simulation)"
      caption="Estimated INR value of medicine units projected to expire before local consumption."
    >
      <div className="h-60 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={wastageItems}
            layout="vertical"
            margin={{ top: 4, right: 16, left: 16, bottom: 4 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} horizontal={false} />
            <XAxis type="number" tick={{ fill: CHART_COLORS.axisText, fontSize: 11 }} />
            <YAxis
              type="category"
              dataKey="batch"
              width={106}
              tick={{ fill: CHART_COLORS.slateText, fontSize: 11 }}
            />
            <Tooltip
              formatter={(val: number) => [formatInr(val), 'Wastage Value']}
              labelFormatter={(_label, payload) => payload?.[0]?.payload?.fullName ?? String(_label)}
              contentStyle={TOOLTIP_CONTENT_STYLE}
            />
            <Bar dataKey="wastageValue" name="Wastage (INR)" radius={[0, 4, 4, 0]} animationDuration={450}>
              {wastageItems.map((entry) => (
                <Cell key={entry.batch} fill={EXPIRY_COLORS[entry.status]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}

export function UpcomingExpiryTimelineChart({ items }: { items: BatchExpiryAssessment[] }) {
  const buckets = [
    { window: 'Expired', match: (d: number) => d <= 0, consumable: 0, wastage: 0 },
    { window: '1–15d', match: (d: number) => d >= 1 && d <= 15, consumable: 0, wastage: 0 },
    { window: '16–30d', match: (d: number) => d >= 16 && d <= 30, consumable: 0, wastage: 0 },
    { window: '31–60d', match: (d: number) => d >= 31 && d <= 60, consumable: 0, wastage: 0 },
    { window: '61–90d', match: (d: number) => d >= 61 && d <= 90, consumable: 0, wastage: 0 },
    { window: '>90d', match: (d: number) => d > 90, consumable: 0, wastage: 0 },
  ];

  for (const item of items) {
    const bucket = buckets.find((b) => b.match(item.days_to_expiry));
    if (bucket) {
      bucket.consumable += item.projected_consumable_units;
      bucket.wastage += item.projected_wastage_units;
    }
  }

  const data = buckets.map(({ window, consumable, wastage }) => ({
    window,
    consumable,
    wastage,
  }));

  if (items.length === 0) return null;

  return (
    <ChartCard
      title="Upcoming Expiry Timeline: Consumable vs. Wastage Risk"
      subtitle="Units by expiry bucket"
      caption="Aggregates projected consumable stock versus expiry wastage across real batch expiry windows."
    >
      <div className="h-60 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={CHART_COLORS.grid} vertical={false} />
            <XAxis dataKey="window" tick={{ fill: CHART_COLORS.slateText, fontSize: 11 }} />
            <YAxis tick={{ fill: CHART_COLORS.axisText, fontSize: 11 }} />
            <Tooltip
              formatter={(val: number, name: string) => [`${formatNumber(val)} units`, name]}
              contentStyle={TOOLTIP_CONTENT_STYLE}
            />
            <Legend wrapperStyle={{ fontSize: '12px' }} />
            <Bar
              dataKey="consumable"
              name="Consumable Before Expiry"
              stackId="exp"
              fill={CHART_COLORS.mint}
              animationDuration={450}
            />
            <Bar
              dataKey="wastage"
              name="Projected Wastage"
              stackId="exp"
              fill={CHART_COLORS.red}
              radius={[4, 4, 0, 0]}
              animationDuration={450}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  );
}
