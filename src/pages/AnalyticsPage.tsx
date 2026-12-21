import { useState } from 'react';
import { AnalyticsCharts } from '../components/charts/AnalyticsCharts';
import { Badge } from '../components/ui/Badge';
import { Card } from '../components/ui/Card';
import { ErrorState } from '../components/ui/ErrorState';
import { Tabs } from '../components/ui/Tabs';
import { useAppMode } from '../hooks/useAppMode';
import { useAsyncData } from '../hooks/useAsyncData';
import { formatInr } from '../lib/formatting/formatters';

type RangeKey = '7D' | '30D' | '90D' | 'ALL';

const RANGE_OPTIONS: Array<{ value: RangeKey; label: string }> = [
  { value: '7D', label: '7D' },
  { value: '30D', label: '30D' },
  { value: '90D', label: '90D' },
  { value: 'ALL', label: 'All' },
];

export function AnalyticsPage() {
  const { provider, accountMode, dataSourceMode } = useAppMode();
  const [range, setRange] = useState<RangeKey>('30D');

  const analyticsState = useAsyncData(
    () => provider.getAnalytics(accountMode, range),
    [provider, accountMode, range]
  );

  const data = analyticsState.data;
  const modeLabel = accountMode === 'REPLAY' ? 'Replay Account' : 'Live Paper Account';

  return (
    <div className="space-y-5">
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Performance Analytics
              </h2>
              <Badge tone={accountMode === 'REPLAY' ? 'warning' : 'accent'}>{modeLabel}</Badge>
            </div>
            <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
              Live Paper and Replay accounts are strictly separated. Switch mode in the top bar to
              compare.
            </p>
          </div>
          <Tabs value={range} onChange={setRange} options={RANGE_OPTIONS} />
        </div>

        {data && (
          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
              <p className="text-[11px] text-[var(--text-muted)]">Average Win</p>
              <p className="mt-1 font-mono-num text-sm font-semibold text-[var(--positive)]">
                {data.averageWin ? formatInr(data.averageWin, { showSign: true }) : '—'}
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
              <p className="text-[11px] text-[var(--text-muted)]">Average Loss</p>
              <p className="mt-1 font-mono-num text-sm font-semibold text-[var(--negative)]">
                {data.averageLoss ? formatInr(data.averageLoss) : '—'}
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
              <p className="text-[11px] text-[var(--text-muted)]">Total Trades in Range</p>
              <p className="mt-1 font-mono-num text-sm font-semibold text-[var(--text-primary)]">
                {data.totalTrades}
              </p>
            </div>
          </div>
        )}
      </Card>

      {analyticsState.error && dataSourceMode === 'backend' ? (
        <ErrorState
          error={analyticsState.error}
          title="Could not load analytics"
          onRetry={analyticsState.refetch}
        />
      ) : (
        <AnalyticsCharts data={data} loading={analyticsState.loading} />
      )}
    </div>
  );
}
