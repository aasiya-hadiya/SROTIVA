import { useEffect, useId, useRef, useState, type ReactNode } from 'react';
import {
  Bell,
  ChevronLeft,
  ChevronRight,
  Menu,
  Search,
  ShieldAlert,
  X,
} from 'lucide-react';
import type { DashboardOverviewResponse } from '../../types/supplyChain';
import { SimulatedBadge } from '../ui/Badges';
import { NAV_ITEMS, type RouteId } from './navigation';

interface AppShellProps {
  activeRoute: RouteId;
  onNavigate: (route: RouteId) => void;
  globalSearch: string;
  onGlobalSearchChange: (value: string) => void;
  overviewSummary: DashboardOverviewResponse | null;
  children: ReactNode;
}

export function AppShell({
  activeRoute,
  onNavigate,
  globalSearch,
  onGlobalSearchChange,
  overviewSummary,
  children,
}: AppShellProps) {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);

  const headingRef = useRef<HTMLHeadingElement>(null);
  const searchInputId = useId();
  const currentNav = NAV_ITEMS.find((item) => item.id === activeRoute) ?? NAV_ITEMS[0];

  useEffect(() => {
    document.title = `${currentNav.label} | SROTIVA — Keeping Essential Medicines in Motion`;
  }, [currentNav.label]);

  const alertCount = overviewSummary
    ? overviewSummary.stockout_risk_counts.CRITICAL +
      overviewSummary.stockout_risk_counts.HIGH +
      overviewSummary.pending_transfer_proposals
    : 0;

  const handleSelectRoute = (route: RouteId) => {
    onNavigate(route);
    setMobileMenuOpen(false);
    setNotificationsOpen(false);
  };

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      {/* Mobile slide-over backdrop & drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#091a30]/55"
            aria-hidden="true"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-50 flex w-72 flex-col bg-[#0f2744] text-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-white/10 px-4 py-4">
              <div>
                <div className="text-lg font-bold tracking-tight">SROTIVA</div>
                <div className="text-[11px] text-teal-300">Keeping Essential Medicines in Motion.</div>
              </div>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation menu"
                className="inline-flex min-h-10 min-w-10 items-center justify-center rounded-lg text-slate-200 hover:bg-white/10"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <nav aria-label="Mobile Primary" className="flex-1 space-y-1 p-3">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const isActive = item.id === activeRoute;
                return (
                  <a
                    key={item.id}
                    href={`#/${item.id}`}
                    aria-current={isActive ? 'page' : undefined}
                    onClick={(event) => {
                      event.preventDefault();
                      handleSelectRoute(item.id);
                    }}
                    className={`flex min-h-11 items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                      isActive
                        ? 'bg-teal-600 text-white'
                        : 'text-slate-200 hover:bg-white/10 hover:text-white'
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </a>
                );
              })}
            </nav>
          </aside>
        </div>
      )}

      {/* Desktop collapsible sidebar */}
      <aside
        className={`hidden shrink-0 flex-col bg-[#0f2744] text-white transition-all duration-150 lg:flex ${
          sidebarCollapsed ? 'w-20' : 'w-68'
        }`}
      >
        <div className="flex items-center justify-between border-b border-white/10 px-4 py-4">
          {!sidebarCollapsed ? (
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-teal-500 text-sm font-bold text-[#091a30]">
                  SR
                </span>
                <span className="truncate text-lg font-bold tracking-tight">SROTIVA</span>
              </div>
              <p className="mt-1 text-[11px] leading-tight text-teal-200">
                Keeping Essential Medicines in Motion.
              </p>
            </div>
          ) : (
            <span
              className="mx-auto inline-flex h-8 w-8 items-center justify-center rounded-lg bg-teal-500 text-sm font-bold text-[#091a30]"
              aria-label="SROTIVA"
            >
              SR
            </span>
          )}
          <button
            type="button"
            onClick={() => setSidebarCollapsed((prev) => !prev)}
            aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-expanded={!sidebarCollapsed}
            className="hidden min-h-8 min-w-8 items-center justify-center rounded-md text-slate-300 hover:bg-white/10 hover:text-white lg:inline-flex"
          >
            {sidebarCollapsed ? (
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            ) : (
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>

        <nav aria-label="Primary" className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = item.id === activeRoute;
            return (
              <a
                key={item.id}
                href={`#/${item.id}`}
                aria-current={isActive ? 'page' : undefined}
                title={sidebarCollapsed ? item.label : undefined}
                onClick={(event) => {
                  event.preventDefault();
                  handleSelectRoute(item.id);
                }}
                className={`flex min-h-11 items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-teal-600 text-white shadow-xs'
                    : 'text-slate-200 hover:bg-white/10 hover:text-white'
                } ${sidebarCollapsed ? 'justify-center px-2' : ''}`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
              </a>
            );
          })}
        </nav>

        {!sidebarCollapsed && (
          <div className="border-t border-white/10 p-4 text-xs text-slate-300">
            <div className="font-semibold text-white">Simulated Demo Mode</div>
            <p className="mt-1 leading-relaxed text-slate-300">
              INR Costing · Region asia-south1 · Baseline Moving-Average Forecaster
            </p>
          </div>
        )}
      </aside>

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur-xs">
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                aria-label="Open navigation menu"
                className="inline-flex min-h-10 min-w-10 items-center justify-center rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-100 lg:hidden"
              >
                <Menu className="h-5 w-5" aria-hidden="true" />
              </button>
              <div>
                <div className="flex items-center gap-2 text-xs text-slate-500">
                  <span>SROTIVA</span>
                  <span aria-hidden="true">/</span>
                  <span className="font-medium text-teal-700">{currentNav.breadcrumb}</span>
                </div>
                <h1
                  ref={headingRef}
                  tabIndex={-1}
                  className="text-lg font-bold tracking-tight text-[#0f2744] sm:text-xl"
                >
                  {currentNav.pageTitle}
                </h1>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <search className="hidden sm:block">
                <form
                  onSubmit={(event) => event.preventDefault()}
                  className="relative flex items-center"
                >
                  <label htmlFor={searchInputId} className="visually-hidden">
                    Filter current view by facility, medicine, or batch
                  </label>
                  <Search
                    className="pointer-events-none absolute left-3 h-4 w-4 text-slate-400"
                    aria-hidden="true"
                  />
                  <input
                    id={searchInputId}
                    type="search"
                    value={globalSearch}
                    onChange={(event) => onGlobalSearchChange(event.target.value)}
                    placeholder="Filter facility, medicine, SKU..."
                    autoCorrect="off"
                    autoCapitalize="none"
                    spellCheck={false}
                    className="min-h-10 w-60 rounded-lg border border-slate-300 bg-slate-50 pr-3 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:bg-white"
                  />
                </form>
              </search>

              <SimulatedBadge label="Simulated Data" />

              <div className="relative">
                <button
                  type="button"
                  onClick={() => setNotificationsOpen((prev) => !prev)}
                  aria-expanded={notificationsOpen}
                  aria-label={`Supply chain alerts (${alertCount} active items)`}
                  className="relative inline-flex min-h-10 min-w-10 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                >
                  <Bell className="h-4 w-4" aria-hidden="true" />
                  {alertCount > 0 && (
                    <span className="absolute -top-1.5 -right-1.5 inline-flex min-w-5 items-center justify-center rounded-full bg-rose-600 px-1.5 py-0.5 text-[10px] font-bold text-white">
                      {alertCount}
                    </span>
                  )}
                </button>

                {notificationsOpen && (
                  <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-4 shadow-lg">
                    <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                      <span className="flex items-center gap-1.5 text-sm font-semibold text-[#0f2744]">
                        <ShieldAlert className="h-4 w-4 text-rose-600" aria-hidden="true" />
                        Live Alert Summary
                      </span>
                      <button
                        type="button"
                        onClick={() => setNotificationsOpen(false)}
                        className="text-xs font-medium text-slate-500 hover:text-slate-800"
                      >
                        Close
                      </button>
                    </div>
                    {overviewSummary ? (
                      <ul className="mt-3 space-y-2 text-xs text-slate-700">
                        <li className="flex items-center justify-between">
                          <span>Critical stockout pairs</span>
                          <span className="font-semibold text-rose-700">
                            {overviewSummary.stockout_risk_counts.CRITICAL}
                          </span>
                        </li>
                        <li className="flex items-center justify-between">
                          <span>High stockout pairs</span>
                          <span className="font-semibold text-amber-800">
                            {overviewSummary.stockout_risk_counts.HIGH}
                          </span>
                        </li>
                        <li className="flex items-center justify-between">
                          <span>Expiring / expired batches</span>
                          <span className="font-semibold text-rose-700">
                            {overviewSummary.expiry_status_counts.EXPIRED +
                              overviewSummary.expiry_status_counts.CRITICAL}
                          </span>
                        </li>
                        <li className="flex items-center justify-between">
                          <span>Pending transfer approvals</span>
                          <span className="font-semibold text-teal-700">
                            {overviewSummary.pending_transfer_proposals}
                          </span>
                        </li>
                        <li className="pt-2">
                          <button
                            type="button"
                            onClick={() => handleSelectRoute('stockouts')}
                            className="w-full rounded-lg bg-[#0f2744] px-3 py-2 text-center font-semibold text-white hover:bg-[#091a30]"
                          >
                            Review Stockout Alerts
                          </button>
                        </li>
                      </ul>
                    ) : (
                      <p className="mt-3 text-xs text-slate-500">Alert counts unavailable.</p>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Mobile global search bar */}
          <div className="border-t border-slate-100 px-4 py-2 sm:hidden">
            <search>
              <form onSubmit={(event) => event.preventDefault()} className="relative flex items-center">
                <label htmlFor={`${searchInputId}-mobile`} className="visually-hidden">
                  Filter current view
                </label>
                <Search
                  className="pointer-events-none absolute left-3 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id={`${searchInputId}-mobile`}
                  type="search"
                  value={globalSearch}
                  onChange={(event) => onGlobalSearchChange(event.target.value)}
                  placeholder="Filter facility, medicine, SKU..."
                  className="min-h-10 w-full rounded-lg border border-slate-300 bg-slate-50 pr-3 pl-9 text-sm"
                />
              </form>
            </search>
          </div>
        </header>

        <main id="main-content" className="flex-1 space-y-6 p-4 sm:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
