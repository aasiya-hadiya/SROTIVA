import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Info,
  ShieldCheck,
  Truck,
  XCircle,
} from 'lucide-react';
import type {
  ExpiryStatus,
  ProcurementUrgency,
  StockoutRiskLevel,
  TransferStatus,
} from '../../types/supplyChain';

const RISK_STYLES: Record<StockoutRiskLevel, string> = {
  CRITICAL: 'border-rose-300 bg-rose-50 text-rose-800',
  HIGH: 'border-amber-300 bg-amber-50 text-amber-900',
  MODERATE: 'border-sky-300 bg-sky-50 text-sky-900',
  LOW: 'border-emerald-300 bg-emerald-50 text-emerald-800',
};

export function RiskBadge({ level }: { level: StockoutRiskLevel | string }) {
  const key = (level in RISK_STYLES ? level : 'LOW') as StockoutRiskLevel;
  const Icon = key === 'CRITICAL' ? AlertOctagon : key === 'HIGH' ? AlertTriangle : key === 'MODERATE' ? Info : CheckCircle2;
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${RISK_STYLES[key]}`}>
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{level}</span>
    </span>
  );
}

const EXPIRY_STYLES: Record<ExpiryStatus, string> = {
  EXPIRED: 'border-rose-400 bg-rose-100 text-rose-900',
  CRITICAL: 'border-rose-300 bg-rose-50 text-rose-800',
  WARNING: 'border-amber-300 bg-amber-50 text-amber-900',
  WATCH: 'border-sky-300 bg-sky-50 text-sky-900',
  HEALTHY: 'border-emerald-300 bg-emerald-50 text-emerald-800',
};

export function ExpiryBadge({ status }: { status: ExpiryStatus | string }) {
  const key = (status in EXPIRY_STYLES ? status : 'HEALTHY') as ExpiryStatus;
  const Icon = key === 'EXPIRED' || key === 'CRITICAL' ? AlertOctagon : key === 'WARNING' ? AlertTriangle : key === 'WATCH' ? Clock : CheckCircle2;
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${EXPIRY_STYLES[key]}`}>
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{status}</span>
    </span>
  );
}

const TRANSFER_STYLES: Record<TransferStatus, string> = {
  PROPOSED: 'border-amber-300 bg-amber-50 text-amber-900',
  APPROVED: 'border-sky-300 bg-sky-50 text-sky-900',
  DISPATCHED: 'border-indigo-300 bg-indigo-50 text-indigo-900',
  RECEIVED: 'border-emerald-300 bg-emerald-50 text-emerald-800',
  REJECTED: 'border-rose-300 bg-rose-50 text-rose-800',
  CANCELLED: 'border-slate-300 bg-slate-100 text-slate-700',
};

export function TransferStatusBadge({ status }: { status: TransferStatus | string }) {
  const key = (status in TRANSFER_STYLES ? status : 'PROPOSED') as TransferStatus;
  const Icon =
    key === 'RECEIVED'
      ? CheckCircle2
      : key === 'DISPATCHED'
        ? Truck
        : key === 'APPROVED'
          ? ShieldCheck
          : key === 'REJECTED' || key === 'CANCELLED'
            ? XCircle
            : Clock;
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${TRANSFER_STYLES[key]}`}>
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{status}</span>
    </span>
  );
}

const URGENCY_STYLES: Record<ProcurementUrgency, string> = {
  URGENT: 'border-rose-300 bg-rose-50 text-rose-800',
  STANDARD: 'border-amber-300 bg-amber-50 text-amber-900',
  NOT_NEEDED: 'border-emerald-300 bg-emerald-50 text-emerald-800',
};

export function UrgencyBadge({ urgency }: { urgency: ProcurementUrgency | string }) {
  const key = (urgency in URGENCY_STYLES ? urgency : 'STANDARD') as ProcurementUrgency;
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${URGENCY_STYLES[key]}`}>
      <span>{urgency === 'NOT_NEEDED' ? 'COVERED' : urgency}</span>
    </span>
  );
}

export function SimulatedBadge({ label = 'Simulated' }: { label?: string }) {
  return (
    <span className="inline-flex items-center rounded-md border border-teal-200 bg-teal-50 px-2 py-0.5 text-[11px] font-medium text-teal-800">
      {label}
    </span>
  );
}
