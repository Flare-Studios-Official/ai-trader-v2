import { formatInr, formatPercent, getSignTone } from '../../lib/formatting/formatters';
import { cn } from '../../lib/utils';
import type { AccountSummary } from '../../types/api';
import { Skeleton } from '../ui/Skeleton';

interface AccountSummaryGridProps {
  account: AccountSummary | null;
  loading?: boolean;
}

interface StatMetric {
  label: string;
  value: string;
  hint?: string;
  tone?: 'positive' | 'negative' | 'neutral' | 'accent';
}

export function AccountSummaryGrid({ account, loading = false }: AccountSummaryGridProps) {
  if (loading) {
    return (
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6">
        {Array.from({ length: 12 }).map((_, i) => (
          <div key={i} className="surface-glass rounded-2xl p-4">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="mt-3 h-6 w-28" />
          </div>
        ))}
      </div>
    );
  }

  const metrics: StatMetric[] = [
    {
      label: 'Starting Virtual Capital',
      value: account ? formatInr(account.startingCapital, { compactDecimals: true }) : '—',
      hint: 'Initial V2 design: ₹30,000',
    },
    {
      label: 'Current Virtual Balance',
      value: account ? formatInr(account.currentBalance) : '—',
      tone: 'accent',
    },
    {
      label: 'Available Capital',
      value: account ? formatInr(account.availableCapital) : '—',
      hint: 'Whole-lot sizing (backend)',
    },
    {
      label: 'Reserved Capital',
      value: account ? formatInr(account.reservedCapital, { compactDecimals: true }) : '—',
      hint: 'Initial V2 design: ₹5,000',
    },
    {
      label: 'Realized P&L',
      value: account ? formatInr(account.realizedPnl, { showSign: true }) : '—',
      tone: account ? getSignTone(account.realizedPnl) : 'neutral',
    },
    {
      label: 'Unrealized P&L',
      value: account ? formatInr(account.unrealizedPnl, { showSign: true }) : '—',
      tone: account ? getSignTone(account.unrealizedPnl) : 'neutral',
    },
    {
      label: "Today's P&L",
      value: account ? formatInr(account.todayPnl, { showSign: true }) : '—',
      tone: account ? getSignTone(account.todayPnl) : 'neutral',
    },
    {
      label: 'Total Charges',
      value: account ? formatInr(account.totalCharges) : '—',
    },
    {
      label: 'Winning Trades',
      value: account ? String(account.winningTrades) : '—',
      tone: account && account.winningTrades > 0 ? 'positive' : 'neutral',
    },
    {
      label: 'Losing Trades',
      value: account ? String(account.losingTrades) : '—',
      tone: account && account.losingTrades > 0 ? 'negative' : 'neutral',
    },
    {
      label: 'Win Rate',
      value: account ? formatPercent(account.winRatePercent) : '—',
    },
    {
      label: 'Total Trades',
      value: account ? String(account.totalTrades) : '—',
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-6">
      {metrics.map((metric) => (
        <div
          key={metric.label}
          className="surface-glass flex flex-col justify-between rounded-2xl p-3.5 transition-colors hover:border-[var(--border-strong)] sm:p-4"
        >
          <p className="text-[11px] font-medium text-[var(--text-secondary)]">{metric.label}</p>
          <p
            className={cn(
              'mt-2 font-mono-num text-base font-semibold tracking-tight sm:text-lg',
              metric.tone === 'positive' && 'text-[var(--positive)]',
              metric.tone === 'negative' && 'text-[var(--negative)]',
              metric.tone === 'accent' && 'text-[var(--accent)]',
              (!metric.tone || metric.tone === 'neutral') && 'text-[var(--text-primary)]'
            )}
          >
            {metric.value}
          </p>
          {metric.hint && (
            <p className="mt-1 text-[10px] text-[var(--text-muted)]">{metric.hint}</p>
          )}
        </div>
      ))}
    </div>
  );
}
