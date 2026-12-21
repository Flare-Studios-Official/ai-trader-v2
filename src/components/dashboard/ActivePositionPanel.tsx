import { Briefcase } from 'lucide-react';
import { formatInr, formatIstDateTime, getSignTone } from '../../lib/formatting/formatters';
import { cn } from '../../lib/utils';
import type { Position } from '../../types/api';
import { Badge } from '../ui/Badge';
import { Card, CardHeader } from '../ui/Card';
import { EmptyState } from '../ui/EmptyState';

interface ActivePositionPanelProps {
  position: Position | null;
  compact?: boolean;
}

export function ActivePositionPanel({ position, compact = false }: ActivePositionPanelProps) {
  return (
    <Card>
      <CardHeader
        title="Active Paper Position"
        subtitle="System-wide limit: maximum 1 open position across all four markets"
        action={<Badge tone={position ? 'accent' : 'neutral'}>{position ? '1 / 1 OPEN' : '0 / 1 OPEN'}</Badge>}
      />

      {!position ? (
        <EmptyState
          compact={compact}
          icon={Briefcase}
          title="No active position"
          description="There is currently no open paper position. The backend enforces a strict limit of one open position system-wide at any time."
        />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--accent-border)] bg-[var(--accent-soft)] p-3.5">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-semibold text-[var(--text-primary)]">
                  {position.optionSymbol}
                </span>
                <Badge tone="accent">{position.optionType}</Badge>
                <Badge tone="neutral">{position.market}</Badge>
              </div>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                Strike {position.strikePrice} · Expiry {position.expiryDate} · {position.lots} lot
                {position.lots === 1 ? '' : 's'} ({position.quantity} qty @ {position.lotSize}/lot)
              </p>
            </div>
            <div className="text-left sm:text-right">
              <p className="text-[11px] text-[var(--text-muted)]">Unrealized P&L</p>
              <p
                className={cn(
                  'font-mono-num text-lg font-semibold',
                  getSignTone(position.unrealizedPnl) === 'positive' && 'text-[var(--positive)]',
                  getSignTone(position.unrealizedPnl) === 'negative' && 'text-[var(--negative)]',
                  getSignTone(position.unrealizedPnl) === 'neutral' && 'text-[var(--text-primary)]'
                )}
              >
                {formatInr(position.unrealizedPnl, { showSign: true })}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            <DetailCell label="Entry Price" value={formatInr(position.entryPrice)} />
            <DetailCell label="Current Price" value={formatInr(position.currentPrice)} />
            <DetailCell label="Stop-Loss" value={position.stopLoss ? formatInr(position.stopLoss) : '—'} />
            <DetailCell
              label="Target / Exit Info"
              value={position.targetPrice ? formatInr(position.targetPrice) : position.exitInfo ?? '—'}
            />
            <DetailCell label="Charges" value={formatInr(position.charges)} />
            <DetailCell label="Status" value={position.status} />
            <DetailCell label="Entry Time" value={formatIstDateTime(position.entryTime)} />
            <DetailCell label="Quantity" value={`${position.quantity} (${position.lots}×${position.lotSize})`} />
          </div>
        </div>
      )}
    </Card>
  );
}

function DetailCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 py-2.5">
      <p className="text-[11px] text-[var(--text-muted)]">{label}</p>
      <p className="mt-0.5 font-mono-num text-xs font-medium text-[var(--text-primary)]">{value}</p>
    </div>
  );
}
