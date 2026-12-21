import { Activity, Clock, Database, Radio, Server, Wifi } from 'lucide-react';
import { formatIstTime, formatRelativeAge } from '../../lib/formatting/formatters';
import type { AutoTradeStatus, DataFreshness, HealthState, MarketSessionState } from '../../types/api';
import { Badge } from '../ui/Badge';
import { StatusDot, healthStateLabel, healthStateTone } from '../ui/StatusDot';

interface StatusStripProps {
  modeLabel: string;
  apiStatus: HealthState;
  angelOneStatus: HealthState;
  overallHealth: HealthState;
  sessionState: MarketSessionState;
  sessionLabel: string;
  lastUpdatedAt: string | null;
  freshness: DataFreshness;
  autoTrade: AutoTradeStatus;
}

function freshnessTone(freshness: DataFreshness) {
  if (freshness === 'FRESH') return 'positive';
  if (freshness === 'DELAYED' || freshness === 'STALE') return 'warning';
  return 'neutral';
}

export function StatusStrip({
  modeLabel,
  apiStatus,
  angelOneStatus,
  overallHealth,
  sessionState,
  sessionLabel,
  lastUpdatedAt,
  freshness,
  autoTrade,
}: StatusStripProps) {
  return (
    <div className="surface-glass rounded-2xl p-3 sm:p-4">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-8">
        <StatusItem
          icon={Radio}
          label="Mode"
          value={<Badge tone={modeLabel.includes('Replay') ? 'warning' : 'accent'}>{modeLabel}</Badge>}
        />
        <StatusItem
          icon={Server}
          label="Backend API"
          value={
            <Badge tone={healthStateTone(apiStatus)}>
              <StatusDot state={apiStatus} pulse />
              {healthStateLabel(apiStatus)}
            </Badge>
          }
        />
        <StatusItem
          icon={Wifi}
          label="Angel One Feed"
          value={
            <Badge tone={healthStateTone(angelOneStatus)}>
              <StatusDot state={angelOneStatus} pulse />
              {healthStateLabel(angelOneStatus)}
            </Badge>
          }
        />
        <StatusItem
          icon={Activity}
          label="System Health"
          value={
            <Badge tone={healthStateTone(overallHealth)}>
              <StatusDot state={overallHealth} pulse />
              {healthStateLabel(overallHealth)}
            </Badge>
          }
        />
        <StatusItem
          icon={Clock}
          label="Market Session"
          value={
            <Badge
              tone={
                sessionState === 'OPEN'
                  ? 'positive'
                  : sessionState === 'PRE_OPEN'
                    ? 'warning'
                    : 'neutral'
              }
            >
              {sessionLabel}
            </Badge>
          }
        />
        <StatusItem
          icon={Clock}
          label="Last Data Update"
          value={
            <span className="font-mono-num text-xs font-medium text-[var(--text-primary)]">
              {lastUpdatedAt ? formatIstTime(lastUpdatedAt) : '—'}
            </span>
          }
        />
        <StatusItem
          icon={Database}
          label="Freshness"
          value={
            <Badge tone={freshnessTone(freshness)}>
              {freshness}
              {lastUpdatedAt ? ` · ${formatRelativeAge(lastUpdatedAt)}` : ''}
            </Badge>
          }
        />
        <StatusItem
          icon={Activity}
          label="Auto Trade"
          value={
            <Badge tone={autoTrade.enabled ? 'positive' : 'neutral'}>
              {autoTrade.enabled ? 'ON' : 'OFF'}
            </Badge>
          }
        />
      </div>
    </div>
  );
}

function StatusItem({
  icon: Icon,
  label,
  value,
}: {
  icon: typeof Activity;
  label: string;
  value: React.ReactNode;
}) {
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[var(--text-muted)]">
        <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
        <span className="truncate">{label}</span>
      </span>
      <div className="flex min-h-[24px] items-center">{value}</div>
    </div>
  );
}
