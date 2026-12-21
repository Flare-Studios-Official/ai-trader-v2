import { ArrowDownRight, ArrowUpRight, Minus, Radio } from 'lucide-react';
import {
  formatIndexPoints,
  formatIstTime,
  formatPercent,
  getSignTone,
} from '../../lib/formatting/formatters';
import { cn } from '../../lib/utils';
import type { MarketSnapshot, MarketSymbol } from '../../types/api';
import { Badge } from '../ui/Badge';

interface MarketOverviewCardProps {
  market: MarketSymbol;
  snapshot: MarketSnapshot | null;
  onSelect?: (market: MarketSymbol) => void;
}

export function MarketOverviewCard({ market, snapshot, onSelect }: MarketOverviewCardProps) {
  const changeTone = snapshot ? getSignTone(snapshot.absoluteChange) : 'neutral';
  const signalAction = snapshot?.currentSignal?.action ?? null;

  const signalTone =
    signalAction === 'BUY' ? 'positive' : signalAction === 'SELL' ? 'negative' : 'neutral';

  const ChangeIcon =
    changeTone === 'positive' ? ArrowUpRight : changeTone === 'negative' ? ArrowDownRight : Minus;

  const exchange = snapshot?.exchange ?? (market === 'NIFTY' || market === 'BANKNIFTY' ? 'NSE' : 'BSE');

  return (
    <div
      onClick={onSelect ? () => onSelect(market) : undefined}
      role={onSelect ? 'button' : undefined}
      tabIndex={onSelect ? 0 : undefined}
      onKeyDown={
        onSelect
          ? (e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                onSelect(market);
              }
            }
          : undefined
      }
      className={cn(
        'surface-glass flex flex-col justify-between rounded-2xl p-4 transition-all',
        onSelect && 'cursor-pointer hover:border-[var(--accent-border)]'
      )}
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-sm font-semibold tracking-tight text-[var(--text-primary)]">
              {market}
            </h3>
            <span className="rounded-md bg-[var(--bg-subtle)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--text-muted)]">
              {exchange}
            </span>
          </div>
          <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
            {snapshot?.session.state === 'HOLIDAY' && snapshot.session.holidayName
              ? `Holiday · ${snapshot.session.holidayName}`
              : snapshot?.session.state ?? 'Session unavailable'}
          </p>
        </div>

        <Badge
          tone={
            snapshot?.session.state === 'OPEN'
              ? 'positive'
              : snapshot?.session.state === 'PRE_OPEN'
                ? 'warning'
                : 'neutral'
          }
        >
          <Radio className="h-2.5 w-2.5" aria-hidden="true" />
          {snapshot?.session.state ?? 'OFFLINE'}
        </Badge>
      </div>

      {/* Price */}
      <div className="mt-4">
        <p className="font-mono-num text-xl font-semibold tracking-tight text-[var(--text-primary)]">
          {snapshot?.lastPrice ? formatIndexPoints(snapshot.lastPrice) : '—'}
        </p>
        <div
          className={cn(
            'mt-1 inline-flex items-center gap-1 font-mono-num text-xs font-medium',
            changeTone === 'positive' && 'text-[var(--positive)]',
            changeTone === 'negative' && 'text-[var(--negative)]',
            changeTone === 'neutral' && 'text-[var(--text-muted)]'
          )}
        >
          <ChangeIcon className="h-3.5 w-3.5" aria-hidden="true" />
          <span>
            {snapshot?.absoluteChange
              ? formatIndexPoints(snapshot.absoluteChange, { showSign: true })
              : '—'}
          </span>
          <span className="opacity-80">
            ({snapshot?.percentChange ? formatPercent(snapshot.percentChange, { showSign: true }) : '—'})
          </span>
        </div>
      </div>

      {/* Signal & meta */}
      <div className="mt-4 space-y-2 border-t border-[var(--border-subtle)] pt-3">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] text-[var(--text-muted)]">Signal</span>
          <div className="flex items-center gap-1.5">
            {signalAction ? (
              <Badge tone={signalTone}>{signalAction}</Badge>
            ) : (
              <span className="text-xs text-[var(--text-muted)]">No signal</span>
            )}
            {snapshot?.optionDirection && (
              <Badge tone="accent">{snapshot.optionDirection}</Badge>
            )}
          </div>
        </div>

        <div className="flex items-center justify-between gap-2 text-[11px]">
          <span className="text-[var(--text-muted)]">Signal Time</span>
          <span className="font-mono-num text-[var(--text-secondary)]">
            {snapshot?.currentSignal?.signalTime
              ? formatIstTime(snapshot.currentSignal.signalTime)
              : '—'}
          </span>
        </div>

        <div className="flex items-center justify-between gap-2 text-[11px]">
          <span className="text-[var(--text-muted)]">Data Freshness</span>
          <span className="text-[var(--text-secondary)]">
            {snapshot?.freshness ?? 'UNAVAILABLE'}
          </span>
        </div>

        {snapshot?.atmStrike !== null && snapshot?.atmStrike !== undefined && (
          <div className="flex items-center justify-between gap-2 text-[11px]">
            <span className="text-[var(--text-muted)]">ATM Strike</span>
            <span className="font-mono-num text-[var(--text-secondary)]">{snapshot.atmStrike}</span>
          </div>
        )}
      </div>
    </div>
  );
}
