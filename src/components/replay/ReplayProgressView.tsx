import { AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react';
import { formatIstDate, formatIstDateTime } from '../../lib/formatting/formatters';
import type { DataQualityStatus, ReplayJobState, ReplaySession } from '../../types/api';
import { Badge } from '../ui/Badge';
import { Card, CardHeader } from '../ui/Card';

export function replayStateTone(state: ReplayJobState) {
  if (state === 'COMPLETED') return 'positive';
  if (state === 'INCOMPLETE' || state === 'BLOCKED') return 'warning';
  if (state === 'FAILED') return 'negative';
  if (state === 'IDLE') return 'neutral';
  return 'accent';
}

export function dataQualityTone(status: DataQualityStatus) {
  if (status === 'VERIFIED_ACTUAL') return 'positive';
  if (
    status === 'INDEX_ONLY' ||
    status === 'PARTIAL_COVERAGE' ||
    status === 'MISSING_OPTION_DATA' ||
    status === 'BLOCKED_MISSING_DATA'
  ) {
    return 'warning';
  }
  if (status === 'RATE_LIMITED' || status === 'PROVIDER_ERROR') return 'negative';
  return 'neutral';
}

export function ReplayProgressView({ session }: { session: ReplaySession }) {
  return (
    <Card>
      <CardHeader
        title={`Consolidated Replay Session · ${formatIstDate(session.tradingDate)}`}
        subtitle={`Scheduled target: ~${session.scheduledForIst} IST · Latest completed exchange trading day (backend-determined)`}
        action={
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={replayStateTone(session.state)}>{session.state.replace(/_/g, ' ')}</Badge>
            <Badge tone={dataQualityTone(session.overallDataQuality.status)}>
              {session.overallDataQuality.status.replace(/_/g, ' ')}
            </Badge>
          </div>
        }
      />

      {/* Overall progress bar */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-xs">
          <span className="text-[var(--text-secondary)]">Overall Session Progress</span>
          <span className="font-mono-num font-medium text-[var(--text-primary)]">
            {session.progressPercent}%
          </span>
        </div>
        <div className="h-2.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
          <div
            className="h-full rounded-full bg-[var(--accent)] transition-all duration-300"
            style={{ width: `${Math.min(100, Math.max(0, session.progressPercent))}%` }}
          />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--text-muted)]">
          <span>Started: {formatIstDateTime(session.startedAt)}</span>
          <span>Completed: {formatIstDateTime(session.completedAt)}</span>
        </div>
      </div>

      {/* Integrity warnings */}
      {(session.warnings.length > 0 || session.overallDataQuality.warnings.length > 0) && (
        <div className="mt-4 rounded-xl border border-[var(--warning-border)] bg-[var(--warning-soft)] p-3.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-[var(--warning)]">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            Data Integrity Warnings
          </div>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-xs text-[var(--text-secondary)]">
            {[...session.warnings, ...session.overallDataQuality.warnings].map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {session.errors.length > 0 && (
        <div className="mt-3 rounded-xl border border-[var(--negative-border)] bg-[var(--negative-soft)] p-3.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-[var(--negative)]">
            <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
            Replay Errors
          </div>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-xs text-[var(--text-secondary)]">
            {session.errors.map((err, i) => (
              <li key={i}>{err}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Market-by-market progress inside single consolidated session */}
      <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2">
        {session.markets.map((m) => (
          <div
            key={m.market}
            className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3.5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold text-[var(--text-primary)]">{m.market}</span>
                <Badge tone={replayStateTone(m.state)}>{m.state.replace(/_/g, ' ')}</Badge>
              </div>
              <Badge tone={dataQualityTone(m.dataQuality.status)}>
                {m.dataQuality.status.replace(/_/g, ' ')}
              </Badge>
            </div>

            <div className="mt-2.5 flex items-center justify-between text-[11px] text-[var(--text-secondary)]">
              <span>
                Candles: {m.candlesProcessed ?? '—'} / {m.candlesExpected ?? '—'}
              </span>
              <span>Trades: {m.tradesCount ?? '—'}</span>
            </div>

            <div className="mt-2 flex flex-wrap gap-3 text-[11px]">
              <span className="inline-flex items-center gap-1 text-[var(--text-secondary)]">
                {m.dataQuality.underlyingDataVerified ? (
                  <CheckCircle2 className="h-3 w-3 text-[var(--positive)]" />
                ) : (
                  <AlertTriangle className="h-3 w-3 text-[var(--warning)]" />
                )}
                Index {m.dataQuality.underlyingDataVerified ? 'Verified' : 'Unverified'}
              </span>
              <span className="inline-flex items-center gap-1 text-[var(--text-secondary)]">
                {m.dataQuality.optionDataVerified ? (
                  <CheckCircle2 className="h-3 w-3 text-[var(--positive)]" />
                ) : (
                  <AlertTriangle className="h-3 w-3 text-[var(--warning)]" />
                )}
                Options {m.dataQuality.optionDataVerified ? 'Verified' : 'Missing/Incomplete'}
              </span>
            </div>

            {m.dataQuality.missingContracts.length > 0 && (
              <p className="mt-2 text-[11px] text-[var(--warning)]">
                Missing contracts: {m.dataQuality.missingContracts.join(', ')}
              </p>
            )}
            {m.message && <p className="mt-1.5 text-[11px] text-[var(--text-muted)]">{m.message}</p>}
          </div>
        ))}
      </div>
    </Card>
  );
}
