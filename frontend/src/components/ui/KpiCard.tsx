import type { LucideIcon } from 'lucide-react';
import { ArrowRight } from 'lucide-react';

interface KpiCardProps {
  label: string;
  value: string | number;
  subtext?: string;
  icon: LucideIcon;
  tone?: 'navy' | 'teal' | 'rose' | 'amber' | 'emerald';
  actionLabel?: string;
  onAction?: () => void;
}

const TONE_MAP: Record<NonNullable<KpiCardProps['tone']>, string> = {
  navy: 'bg-[#0f2744]/10 text-[#0f2744]',
  teal: 'bg-teal-50 text-teal-700',
  rose: 'bg-rose-50 text-rose-700',
  amber: 'bg-amber-50 text-amber-800',
  emerald: 'bg-emerald-50 text-emerald-700',
};

export function KpiCard({
  label,
  value,
  subtext,
  icon: Icon,
  tone = 'navy',
  actionLabel,
  onAction,
}: KpiCardProps) {
  return (
    <article className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold tracking-wide text-slate-500 uppercase">{label}</p>
          <p className="mt-2 text-2xl font-bold tracking-tight text-slate-900">{value}</p>
        </div>
        <div className={`rounded-lg p-2.5 ${TONE_MAP[tone]}`}>
          <Icon className="h-5 w-5" aria-hidden="true" />
        </div>
      </div>
      {(subtext || actionLabel) && (
        <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs">
          <span className="text-slate-600">{subtext}</span>
          {actionLabel && onAction && (
            <button
              type="button"
              onClick={onAction}
              className="inline-flex shrink-0 items-center gap-1 font-semibold text-teal-700 hover:text-teal-900"
            >
              <span>{actionLabel}</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          )}
        </div>
      )}
    </article>
  );
}
