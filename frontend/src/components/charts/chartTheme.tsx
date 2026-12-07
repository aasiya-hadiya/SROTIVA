import type { ReactNode } from 'react';

export const CHART_COLORS = {
  teal: '#0D9488',
  tealDark: '#0F766E',
  tealSoft: '#5EEAD4',
  tealPale: '#99F6E4',
  blue: '#2563EB',
  blueMedium: '#3B82F6',
  blueLight: '#93C5FD',
  mint: '#10B981',
  mintSoft: '#34D399',
  amber: '#D97706',
  red: '#DC2626',
  redDark: '#991B1B',
  grid: '#E2E8F0',
  axisText: '#64748B',
  slateText: '#334155',
} as const;

export const CATEGORY_SERIES_PALETTE = [
  CHART_COLORS.teal,
  CHART_COLORS.blue,
  CHART_COLORS.mint,
  CHART_COLORS.blueMedium,
  CHART_COLORS.tealSoft,
  CHART_COLORS.blueLight,
  CHART_COLORS.tealDark,
  CHART_COLORS.mintSoft,
];

export const TOOLTIP_CONTENT_STYLE = {
  backgroundColor: '#FFFFFF',
  borderRadius: '10px',
  borderColor: '#CBD5E1',
  boxShadow: '0 8px 20px -4px rgba(15, 39, 68, 0.12)',
  fontSize: '12px',
  color: '#0F172A',
};

interface ChartCardProps {
  title: string;
  subtitle?: string;
  caption: string;
  children: ReactNode;
}

export function ChartCard({ title, subtitle, caption, children }: ChartCardProps) {
  return (
    <figure className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-[#0f2744]">{title}</h2>
        {subtitle && (
          <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
            {subtitle}
          </span>
        )}
      </div>
      <div className="mt-4 w-full">{children}</div>
      <figcaption className="mt-3 border-t border-slate-100 pt-2.5 text-xs text-slate-500">
        {caption}
      </figcaption>
    </figure>
  );
}
