import { useNavigate } from 'react-router-dom';
import { RefreshCw, ServerOff } from 'lucide-react';
import { AccountSummaryGrid } from '../components/dashboard/AccountSummaryGrid';
import { ActivePositionPanel } from '../components/dashboard/ActivePositionPanel';
import { MarketOverviewCard } from '../components/dashboard/MarketOverviewCard';
import { RecentActivityList } from '../components/dashboard/RecentActivityList';
import { StatusStrip } from '../components/dashboard/StatusStrip';
import { AutoTradeControl } from '../components/trading/AutoTradeControl';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { ErrorState } from '../components/ui/ErrorState';
import { useAppMode } from '../hooks/useAppMode';
import { useAsyncData } from '../hooks/useAsyncData';
import { MARKET_PRIORITY_ORDER, type AutoTradeStatus } from '../types/api';
import { useState } from 'react';

const DEFAULT_AUTO_TRADE_STATUS: AutoTradeStatus = {
  enabled: false,
  state: 'OFF',
  policy: null,
  activeMarket: null,
  configuredMarkets: [],
  nextEligibleSession: null,
  hasOpenPosition: false,
  priorityOrder: MARKET_PRIORITY_ORDER,
  statusMessage: 'Waiting for backend connection before Auto Trade can be controlled.',
  updatedAt: null,
};

export function DashboardPage() {
  const { provider, accountMode, dataSourceMode, setPreviewDemoEnabled, isBackendConfigured } =
    useAppMode();
  const navigate = useNavigate();
  const [overrideAutoTrade, setOverrideAutoTrade] = useState<AutoTradeStatus | null>(null);

  const dashboardState = useAsyncData(
    () => provider.getDashboard(accountMode),
    [provider, accountMode]
  );

  const dashboard = dashboardState.data;
  const autoTradeStatus = overrideAutoTrade ?? dashboard?.autoTrade ?? DEFAULT_AUTO_TRADE_STATUS;
  const markets = dashboard?.markets ?? [];
  const modeLabel = accountMode === 'REPLAY' ? 'Replay Account' : 'Live Paper';

  return (
    <div className="space-y-5">
      {/* Top status strip */}
      <StatusStrip
        modeLabel={modeLabel}
        apiStatus={dashboard?.systemHealth.apiStatus ?? 'DISCONNECTED'}
        angelOneStatus={dashboard?.systemHealth.angelOneStatus ?? 'UNKNOWN'}
        overallHealth={dashboard?.systemHealth.overall ?? 'DISCONNECTED'}
        sessionState={dashboard?.marketSessionSummary.state ?? 'UNKNOWN'}
        sessionLabel={dashboard?.marketSessionSummary.label ?? 'Waiting for backend'}
        lastUpdatedAt={dashboard?.systemHealth.lastDataSyncAt ?? null}
        freshness={dashboard?.systemHealth.marketDataFreshness ?? 'UNAVAILABLE'}
        autoTrade={autoTradeStatus}
      />

      {/* Disconnected guidance banner (never pretends backend is connected) */}
      {dataSourceMode === 'disconnected' && (
        <Card className="border-[var(--border-strong)]">
          <EmptyState
            compact
            icon={ServerOff}
            title="Waiting for backend connection"
            description="Set VITE_API_BASE_URL in .env.local to connect the AI Trader V2 backend. Until then, no live prices, signals, or P&L values are invented. You can optionally preview the populated UI layout with clearly labeled demo data."
            action={
              !isBackendConfigured ? (
                <div className="flex flex-wrap items-center justify-center gap-2">
                  <Button variant="primary" size="sm" onClick={() => setPreviewDemoEnabled(true)}>
                    Preview Demo Data Layout
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => navigate('/health')}>
                    View System Health
                  </Button>
                </div>
              ) : undefined
            }
          />
        </Card>
      )}

      {dashboardState.error && dataSourceMode === 'backend' && (
        <ErrorState
          error={dashboardState.error}
          title="Could not load dashboard snapshot"
          onRetry={dashboardState.refetch}
        />
      )}

      {/* Account Summary */}
      <section aria-labelledby="account-summary-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2
              id="account-summary-heading"
              className="text-sm font-semibold text-[var(--text-primary)]"
            >
              Account Summary · {modeLabel}
            </h2>
            <p className="text-xs text-[var(--text-secondary)]">
              Live Paper and Replay accounts are strictly separate. Values are returned by the
              backend.
            </p>
          </div>
          <Button variant="ghost" size="sm" onClick={dashboardState.refetch}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </Button>
        </div>

        <AccountSummaryGrid account={dashboard?.account ?? null} loading={dashboardState.loading} />
      </section>

      {/* Market Overview */}
      <section aria-labelledby="market-overview-heading" className="space-y-3">
        <div>
          <h2
            id="market-overview-heading"
            className="text-sm font-semibold text-[var(--text-primary)]"
          >
            Market Overview
          </h2>
          <p className="text-xs text-[var(--text-secondary)]">
            Four supported Indian index option markets. Click a market to inspect it on Live Paper.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
          {MARKET_PRIORITY_ORDER.map((symbol) => (
            <MarketOverviewCard
              key={symbol}
              market={symbol}
              snapshot={markets.find((m) => m.market === symbol) ?? null}
              onSelect={(mkt) => navigate(`/live-paper?market=${mkt}`)}
            />
          ))}
        </div>
      </section>

      {/* Active position + Auto Trade control */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <div className="xl:col-span-7">
          <ActivePositionPanel position={dashboard?.openPosition ?? null} />
        </div>
        <div className="xl:col-span-5">
          <AutoTradeControl
            status={autoTradeStatus}
            markets={markets}
            onStatusUpdated={setOverrideAutoTrade}
          />
        </div>
      </div>

      {/* Recent Activity */}
      <RecentActivityList events={dashboard?.recentActivity ?? []} />
    </div>
  );
}
