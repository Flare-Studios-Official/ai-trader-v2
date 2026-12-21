import { Radio } from 'lucide-react';
import { formatIstDateTime } from '../../lib/formatting/formatters';
import type { MarketSymbol, Signal } from '../../types/api';
import { Badge } from '../ui/Badge';
import { Card, CardHeader } from '../ui/Card';
import { EmptyState } from '../ui/EmptyState';

export function SignalDetailsPanel({
  market,
  signal,
}: {
  market: MarketSymbol;
  signal: Signal | null;
}) {
  const tone =
    signal?.action === 'BUY' ? 'positive' : signal?.action === 'SELL' ? 'negative' : 'neutral';

  return (
    <Card>
      <CardHeader
        title={`Signal Details · ${market}`}
        subtitle="ApexPulse V13 (1m) output returned by backend — never calculated in browser"
        action={
          signal ? <Badge tone={tone}>{signal.action}</Badge> : <Badge tone="neutral">NONE</Badge>
        }
      />

      {!signal ? (
        <EmptyState
          compact
          icon={Radio}
          title="No signal available"
          description="Connect the backend to display verified ApexPulse V13 1-minute signals and option mappings."
        />
      ) : (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-2.5">
            <MetaCell label="Market" value={signal.market} />
            <MetaCell
              label="Option Mapping"
              value={
                signal.action === 'BUY'
                  ? 'BUY → CE'
                  : signal.action === 'SELL'
                    ? 'SELL → PE'
                    : 'HOLD (no entry)'
              }
            />
            <MetaCell label="Signal Time" value={formatIstDateTime(signal.signalTime)} />
            <MetaCell label="Candle Time" value={formatIstDateTime(signal.candleTime)} />
            <MetaCell label="Validity / Status" value={signal.validity} />
            <MetaCell label="Strategy" value={signal.strategyName} />
            {signal.qualityLabel && <MetaCell label="Quality" value={signal.qualityLabel} />}
            {signal.qualityScore && <MetaCell label="Score" value={signal.qualityScore} />}
          </div>

          {signal.explanation && (
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
              <p className="text-[11px] font-medium text-[var(--text-muted)]">Backend Explanation</p>
              <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
                {signal.explanation}
              </p>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}

function MetaCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 py-2">
      <p className="text-[10px] font-medium text-[var(--text-muted)]">{label}</p>
      <p className="mt-0.5 truncate font-mono-num text-xs font-medium text-[var(--text-primary)]">
        {value}
      </p>
    </div>
  );
}
