import { RefreshCw } from 'lucide-react';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card, CardHeader } from '../components/ui/Card';
import { StatusDot, healthStateLabel, healthStateTone } from '../components/ui/StatusDot';
import { useAppMode } from '../hooks/useAppMode';
import { useAsyncData } from '../hooks/useAsyncData';
import { formatIstDateTime } from '../lib/formatting/formatters';

export function SystemHealthPage() {
  const { provider, apiBaseUrl, dataSourceMode } = useAppMode();
  const healthState = useAsyncData(() => provider.getSystemHealth(), [provider]);
  const h = healthState.data;

  const summaryItems = [
    { label: 'API Availability', status: h?.apiStatus ?? 'DISCONNECTED' },
    { label: 'Database Availability', status: h?.databaseStatus ?? 'UNKNOWN' },
    { label: 'Angel One Connection', status: h?.angelOneStatus ?? 'UNKNOWN' },
    { label: 'WebSocket Connection', status: h?.websocketStatus ?? 'DISCONNECTED' },
    { label: 'Trading Engine', status: h?.tradingEngineStatus ?? 'UNKNOWN' },
    { label: 'Scheduler (7s interval)', status: h?.schedulerStatus ?? 'UNKNOWN' },
    { label: 'Replay Engine', status: h?.replayEngineStatus ?? 'UNKNOWN' },
  ] as const;

  return (
    <div className="space-y-5">
      {/* Overall health */}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2.5">
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                System Health & Diagnostics
              </h2>
              <Badge tone={healthStateTone(h?.overall ?? 'DISCONNECTED')}>
                <StatusDot state={h?.overall ?? 'DISCONNECTED'} pulse />
                {healthStateLabel(h?.overall ?? 'DISCONNECTED')}
              </Badge>
            </div>
            <p className="text-xs text-[var(--text-secondary)]">
              Backend-reported subsystem statuses. Never reports Healthy without a live backend
              response. No secrets or tokens are exposed here.
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={healthState.refetch}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh Status
          </Button>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          <InfoBox label="Configured Data Source" value={dataSourceMode.toUpperCase()} />
          <InfoBox
            label="Backend URL"
            value={apiBaseUrl ? 'Configured (VITE_API_BASE_URL)' : 'Not configured'}
          />
          <InfoBox label="Scheduler Interval" value="7 seconds (locked V2)" />
          <InfoBox label="Market-Data Freshness" value={h?.marketDataFreshness ?? 'UNAVAILABLE'} />
          <InfoBox
            label="Last Scheduler Run"
            value={h?.lastSchedulerRunAt ? formatIstDateTime(h.lastSchedulerRunAt) : '—'}
          />
          <InfoBox
            label="Last Data Sync"
            value={h?.lastDataSyncAt ? formatIstDateTime(h.lastDataSyncAt) : '—'}
          />
          <InfoBox label="App Version" value={h?.version ?? '2.0.0-frontend'} />
          <InfoBox label="Build ID" value={h?.buildId ?? 'local'} />
        </div>
      </Card>

      {/* Subsystem matrix */}
      <Card>
        <CardHeader
          title="Subsystem Status"
          subtitle="Healthy · Degraded · Disconnected · Stopped · Unknown"
        />
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {summaryItems.map((item) => (
            <div
              key={item.label}
              className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-4"
            >
              <span className="text-xs font-medium text-[var(--text-primary)]">{item.label}</span>
              <Badge tone={healthStateTone(item.status)}>
                <StatusDot state={item.status} pulse />
                {healthStateLabel(item.status)}
              </Badge>
            </div>
          ))}
        </div>
      </Card>

      {/* Detailed component checks */}
      {h?.components && h.components.length > 0 && (
        <Card>
          <CardHeader title="Component Diagnostics" />
          <div className="divide-y divide-[var(--border-subtle)]">
            {h.components.map((comp) => (
              <div
                key={comp.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
              >
                <div>
                  <p className="text-xs font-medium text-[var(--text-primary)]">{comp.name}</p>
                  <p className="mt-0.5 text-[11px] text-[var(--text-secondary)]">{comp.detail}</p>
                </div>
                <Badge tone={healthStateTone(comp.status)}>
                  <StatusDot state={comp.status} />
                  {healthStateLabel(comp.status)}
                </Badge>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Latest error / warning */}
      {(h?.latestError || h?.latestWarning) && (
        <Card>
          <CardHeader title="Latest Alerts" />
          <div className="space-y-2.5">
            {h.latestError && (
              <div className="rounded-xl border border-[var(--negative-border)] bg-[var(--negative-soft)] p-3 text-xs text-[var(--text-primary)]">
                <strong className="text-[var(--negative)]">Latest Error:</strong> {h.latestError}
              </div>
            )}
            {h.latestWarning && (
              <div className="rounded-xl border border-[var(--warning-border)] bg-[var(--warning-soft)] p-3 text-xs text-[var(--text-primary)]">
                <strong className="text-[var(--warning)]">Latest Warning:</strong>{' '}
                {h.latestWarning}
              </div>
            )}
          </div>
        </Card>
      )}
    </div>
  );
}

function InfoBox({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
      <p className="text-[11px] text-[var(--text-muted)]">{label}</p>
      <p className="mt-1 truncate font-mono-num text-xs font-semibold text-[var(--text-primary)]">
        {value}
      </p>
    </div>
  );
}
