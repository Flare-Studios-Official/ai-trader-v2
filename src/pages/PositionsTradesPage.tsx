import { useState } from 'react';
import { ListOrdered, ReceiptText } from 'lucide-react';
import { ActivePositionPanel } from '../components/dashboard/ActivePositionPanel';
import { Badge } from '../components/ui/Badge';
import { Card, CardHeader } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { Tabs } from '../components/ui/Tabs';
import { useAppMode } from '../hooks/useAppMode';
import { useAsyncData } from '../hooks/useAsyncData';
import { formatInr, formatIstDateTime, getSignTone } from '../lib/formatting/formatters';
import { cn } from '../lib/utils';
import { MARKET_PRIORITY_ORDER, type AccountMode, type MarketSymbol } from '../types/api';

type SectionTab = 'open' | 'trades' | 'ledger';

export function PositionsTradesPage() {
  const { provider, accountMode } = useAppMode();
  const [tab, setTab] = useState<SectionTab>('trades');
  const [marketFilter, setMarketFilter] = useState<MarketSymbol | 'ALL'>('ALL');
  const [modeFilter, setModeFilter] = useState<AccountMode | 'ALL'>(accountMode);
  const [resultFilter, setResultFilter] = useState<'ALL' | 'WIN' | 'LOSS' | 'BREAKEVEN'>('ALL');
  const [statusFilter, setStatusFilter] = useState<
    'ALL' | 'COMPLETED' | 'OPEN' | 'FORCE_CLOSED' | 'CANCELLED'
  >('ALL');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  const positionState = useAsyncData(() => provider.getOpenPosition(accountMode), [provider, accountMode]);
  const tradesState = useAsyncData(
    () =>
      provider.getTrades({
        accountMode: modeFilter,
        market: marketFilter,
        result: resultFilter,
        status: statusFilter,
        dateFrom: dateFrom || undefined,
        dateTo: dateTo || undefined,
      }),
    [provider, modeFilter, marketFilter, resultFilter, statusFilter, dateFrom, dateTo]
  );
  const txnsState = useAsyncData(
    () => provider.getTransactions(modeFilter === 'ALL' ? accountMode : modeFilter),
    [provider, modeFilter, accountMode]
  );

  const trades = tradesState.data ?? [];
  const transactions = txnsState.data ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs
          value={tab}
          onChange={setTab}
          options={[
            { value: 'open', label: 'Open Position', count: positionState.data ? 1 : 0 },
            { value: 'trades', label: 'Trade History', count: trades.length },
            { value: 'ledger', label: 'Ledger Events', count: transactions.length },
          ]}
        />
      </div>

      {tab === 'open' && <ActivePositionPanel position={positionState.data} />}

      {tab === 'trades' && (
        <Card>
          <CardHeader
            title="Completed & Historical Trades"
            subtitle="Authoritative backend records. Live Paper and Replay ledgers remain clearly separated."
          />

          {/* Filters */}
          <div className="mb-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-6">
            <select
              aria-label="Filter by mode"
              value={modeFilter}
              onChange={(e) => setModeFilter(e.target.value as AccountMode | 'ALL')}
              className="min-h-[38px] rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 text-xs text-[var(--text-primary)]"
            >
              <option value="ALL">All Modes</option>
              <option value="LIVE_PAPER">Live Paper</option>
              <option value="REPLAY">Replay</option>
            </select>
            <select
              aria-label="Filter by market"
              value={marketFilter}
              onChange={(e) => setMarketFilter(e.target.value as MarketSymbol | 'ALL')}
              className="min-h-[38px] rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 text-xs text-[var(--text-primary)]"
            >
              <option value="ALL">All Markets</option>
              {MARKET_PRIORITY_ORDER.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by result"
              value={resultFilter}
              onChange={(e) =>
                setResultFilter(e.target.value as 'ALL' | 'WIN' | 'LOSS' | 'BREAKEVEN')
              }
              className="min-h-[38px] rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 text-xs text-[var(--text-primary)]"
            >
              <option value="ALL">All Results</option>
              <option value="WIN">Winning</option>
              <option value="LOSS">Losing</option>
              <option value="BREAKEVEN">Breakeven</option>
            </select>
            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) =>
                setStatusFilter(
                  e.target.value as 'ALL' | 'COMPLETED' | 'OPEN' | 'FORCE_CLOSED' | 'CANCELLED'
                )
              }
              className="min-h-[38px] rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 text-xs text-[var(--text-primary)]"
            >
              <option value="ALL">All Statuses</option>
              <option value="COMPLETED">Completed</option>
              <option value="OPEN">Open</option>
              <option value="FORCE_CLOSED">Force Closed (15:20)</option>
              <option value="CANCELLED">Cancelled</option>
            </select>
            <input
              type="date"
              aria-label="Date from"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="min-h-[38px] rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 text-xs text-[var(--text-primary)]"
            />
            <input
              type="date"
              aria-label="Date to"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="min-h-[38px] rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 text-xs text-[var(--text-primary)]"
            />
          </div>

          {trades.length === 0 ? (
            <EmptyState
              icon={ListOrdered}
              title="No trades match these filters"
              description="Connect the backend to load paper-trading history. No fabricated trade rows are generated in the frontend."
            />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-[var(--border-subtle)]">
              <table className="w-full min-w-[920px] text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[11px] font-medium text-[var(--text-muted)]">
                  <tr>
                    <th className="px-3.5 py-2.5">Date / Time</th>
                    <th className="px-3.5 py-2.5">Market</th>
                    <th className="px-3.5 py-2.5">Option Contract</th>
                    <th className="px-3.5 py-2.5">CE/PE</th>
                    <th className="px-3.5 py-2.5">Qty</th>
                    <th className="px-3.5 py-2.5">Entry</th>
                    <th className="px-3.5 py-2.5">Exit</th>
                    <th className="px-3.5 py-2.5">Gross P&L</th>
                    <th className="px-3.5 py-2.5">Charges</th>
                    <th className="px-3.5 py-2.5">Net P&L</th>
                    <th className="px-3.5 py-2.5">Result</th>
                    <th className="px-3.5 py-2.5">Mode</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {trades.map((t) => (
                    <tr key={t.id} className="hover:bg-[var(--bg-subtle)]">
                      <td className="px-3.5 py-2.5 font-mono-num text-[11px] text-[var(--text-secondary)]">
                        {formatIstDateTime(t.entryTime)}
                      </td>
                      <td className="px-3.5 py-2.5 font-medium">{t.market}</td>
                      <td className="px-3.5 py-2.5 font-mono-num">{t.optionSymbol}</td>
                      <td className="px-3.5 py-2.5">
                        <Badge tone="accent">{t.optionType}</Badge>
                      </td>
                      <td className="px-3.5 py-2.5 font-mono-num">{t.quantity}</td>
                      <td className="px-3.5 py-2.5 font-mono-num">{formatInr(t.entryPrice)}</td>
                      <td className="px-3.5 py-2.5 font-mono-num">{formatInr(t.exitPrice)}</td>
                      <td className="px-3.5 py-2.5 font-mono-num">
                        {formatInr(t.grossPnl, { showSign: true })}
                      </td>
                      <td className="px-3.5 py-2.5 font-mono-num">{formatInr(t.charges)}</td>
                      <td
                        className={cn(
                          'px-3.5 py-2.5 font-mono-num font-medium',
                          getSignTone(t.netPnl) === 'positive' && 'text-[var(--positive)]',
                          getSignTone(t.netPnl) === 'negative' && 'text-[var(--negative)]'
                        )}
                      >
                        {formatInr(t.netPnl, { showSign: true })}
                      </td>
                      <td className="px-3.5 py-2.5">
                        <Badge
                          tone={
                            t.result === 'WIN'
                              ? 'positive'
                              : t.result === 'LOSS'
                                ? 'negative'
                                : 'neutral'
                          }
                        >
                          {t.result}
                        </Badge>
                      </td>
                      <td className="px-3.5 py-2.5">
                        <Badge tone={t.accountMode === 'REPLAY' ? 'warning' : 'accent'}>
                          {t.accountMode === 'REPLAY' ? 'Replay' : 'Live Paper'}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {tab === 'ledger' && (
        <Card>
          <CardHeader
            title="Account Ledger / Transactions"
            subtitle={`Showing ${modeFilter === 'ALL' ? accountMode : modeFilter} ledger events supplied by backend.`}
          />
          {transactions.length === 0 ? (
            <EmptyState
              icon={ReceiptText}
              title="No ledger events available"
              description="Connect the backend to inspect virtual capital allocations, trade P&L settlements, and charges."
            />
          ) : (
            <div className="overflow-x-auto rounded-xl border border-[var(--border-subtle)]">
              <table className="w-full min-w-[680px] text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[11px] font-medium text-[var(--text-muted)]">
                  <tr>
                    <th className="px-3.5 py-2.5">Timestamp</th>
                    <th className="px-3.5 py-2.5">Type</th>
                    <th className="px-3.5 py-2.5">Description</th>
                    <th className="px-3.5 py-2.5">Amount</th>
                    <th className="px-3.5 py-2.5">Balance After</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {transactions.map((txn) => (
                    <tr key={txn.id} className="hover:bg-[var(--bg-subtle)]">
                      <td className="px-3.5 py-2.5 font-mono-num text-[11px] text-[var(--text-secondary)]">
                        {formatIstDateTime(txn.timestamp)}
                      </td>
                      <td className="px-3.5 py-2.5">
                        <Badge tone="neutral">{txn.type.replace(/_/g, ' ')}</Badge>
                      </td>
                      <td className="px-3.5 py-2.5 text-[var(--text-primary)]">{txn.description}</td>
                      <td
                        className={cn(
                          'px-3.5 py-2.5 font-mono-num font-medium',
                          getSignTone(txn.amount) === 'positive' && 'text-[var(--positive)]',
                          getSignTone(txn.amount) === 'negative' && 'text-[var(--negative)]'
                        )}
                      >
                        {formatInr(txn.amount, { showSign: true })}
                      </td>
                      <td className="px-3.5 py-2.5 font-mono-num">
                        {formatInr(txn.balanceAfter)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
