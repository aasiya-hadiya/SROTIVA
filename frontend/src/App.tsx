import { useCallback, useEffect, useState } from 'react';
import { fetchDashboardOverview } from './api/client';
import { AppShell, parseRouteFromHash, type RouteId } from './components';
import {
  AiAssistantPage,
  AuditReportsPage,
  ExpiryPage,
  InventoryPage,
  OverviewPage,
  ProcurementPage,
  RedistributionPage,
  StockoutPage,
} from './pages';
import type { DashboardOverviewResponse } from './types/supplyChain';

export function App() {
  const [activeRoute, setActiveRoute] = useState<RouteId>(() =>
    parseRouteFromHash(window.location.hash),
  );
  const [globalSearch, setGlobalSearch] = useState('');
  const [overviewSummary, setOverviewSummary] = useState<DashboardOverviewResponse | null>(null);

  const refreshOverviewSummary = useCallback(() => {
    fetchDashboardOverview()
      .then((data) => setOverviewSummary(data))
      .catch(() => {
        // Individual pages display their own explicit ErrorAlert states.
      });
  }, []);

  useEffect(() => {
    refreshOverviewSummary();
  }, [refreshOverviewSummary]);

  useEffect(() => {
    const onHashChange = () => {
      setActiveRoute(parseRouteFromHash(window.location.hash));
    };
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  const handleNavigate = (route: RouteId) => {
    setActiveRoute(route);
    const targetHash = `#/${route}`;
    if (window.location.hash !== targetHash) {
      window.location.hash = targetHash;
    }
  };

  return (
    <AppShell
      activeRoute={activeRoute}
      onNavigate={handleNavigate}
      globalSearch={globalSearch}
      onGlobalSearchChange={setGlobalSearch}
      overviewSummary={overviewSummary}
    >
      {activeRoute === 'overview' && (
        <OverviewPage onNavigate={handleNavigate} onOverviewLoaded={setOverviewSummary} />
      )}
      {activeRoute === 'inventory' && (
        <InventoryPage globalSearch={globalSearch} onDataMutated={refreshOverviewSummary} />
      )}
      {activeRoute === 'stockouts' && <StockoutPage globalSearch={globalSearch} />}
      {activeRoute === 'expiry' && <ExpiryPage globalSearch={globalSearch} />}
      {activeRoute === 'redistribution' && (
        <RedistributionPage globalSearch={globalSearch} onDataMutated={refreshOverviewSummary} />
      )}
      {activeRoute === 'procurement' && (
        <ProcurementPage globalSearch={globalSearch} onDataMutated={refreshOverviewSummary} />
      )}
      {activeRoute === 'ai-assistant' && <AiAssistantPage />}
      {activeRoute === 'audit-reports' && <AuditReportsPage globalSearch={globalSearch} />}
    </AppShell>
  );
}

export default App;
