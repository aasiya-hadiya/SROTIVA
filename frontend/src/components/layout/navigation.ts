import type { LucideIcon } from 'lucide-react';
import {
  Activity,
  ArrowLeftRight,
  Boxes,
  ClockAlert,
  FileSpreadsheet,
  LayoutDashboard,
  ShoppingCart,
  Sparkles,
} from 'lucide-react';

export type RouteId =
  | 'overview'
  | 'inventory'
  | 'stockouts'
  | 'expiry'
  | 'redistribution'
  | 'procurement'
  | 'ai-assistant'
  | 'audit-reports';

export interface NavItem {
  id: RouteId;
  label: string;
  pageTitle: string;
  breadcrumb: string;
  icon: LucideIcon;
}

export const NAV_ITEMS: NavItem[] = [
  {
    id: 'overview',
    label: 'Overview',
    pageTitle: 'Executive Supply-Chain Overview',
    breadcrumb: 'Overview',
    icon: LayoutDashboard,
  },
  {
    id: 'inventory',
    label: 'Inventory',
    pageTitle: 'Facility Inventory Management',
    breadcrumb: 'Inventory',
    icon: Boxes,
  },
  {
    id: 'stockouts',
    label: 'Stockout Intelligence',
    pageTitle: 'Predictive Stockout Intelligence',
    breadcrumb: 'Stockout Intelligence',
    icon: Activity,
  },
  {
    id: 'expiry',
    label: 'Expiry Intelligence',
    pageTitle: 'Medicine Expiry Intelligence',
    breadcrumb: 'Expiry Intelligence',
    icon: ClockAlert,
  },
  {
    id: 'redistribution',
    label: 'Redistribution',
    pageTitle: 'Smart Redistribution Centre',
    breadcrumb: 'Redistribution',
    icon: ArrowLeftRight,
  },
  {
    id: 'procurement',
    label: 'Procurement',
    pageTitle: 'Intelligent Procurement Centre',
    breadcrumb: 'Procurement',
    icon: ShoppingCart,
  },
  {
    id: 'ai-assistant',
    label: 'AI Decision Assistant',
    pageTitle: 'AI Decision Intelligence Assistant',
    breadcrumb: 'AI Decision Assistant',
    icon: Sparkles,
  },
  {
    id: 'audit-reports',
    label: 'Audit & Reports',
    pageTitle: 'Audit History & Report Exports',
    breadcrumb: 'Audit & Reports',
    icon: FileSpreadsheet,
  },
];

export function parseRouteFromHash(hash: string): RouteId {
  const cleaned = hash.replace(/^#\/?/, '').trim();
  const match = NAV_ITEMS.find((item) => item.id === cleaned);
  return match ? match.id : 'overview';
}
