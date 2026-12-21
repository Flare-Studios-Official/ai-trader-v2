import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';
import { CandlestickChart } from '../components/charts/CandlestickChart';
import { ActivePositionPanel } from '../components/dashboard/ActivePositionPanel';
import { AutoTradeControl } from '../components/trading/AutoTradeControl';
import { SignalDetailsPanel } from '../components/trading/SignalDetailsPanel';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card, CardHeader } from '../components/ui/Card';
import { ErrorState } from '../components/ui/ErrorState';
import { Tabs } from '../components/ui/Tabs';
import { useAppMode } from '../hooks/useAppMode';
import { useAsyncData } from '../hooks/useAsyncData';
import { formatInr, getSignTone } from '../lib/formatting/formatters';
import { cn } from '../lib/utils';
import {
  MARKET_PRIORITY_ORDER,
  type AutoTradeStatus,
  type MarketSymbol,
  type Timeframe,
} from '../types/api';

const TIMEFRAMES: Array<{ value: Timeframe; label: string }> = [
  { value: '1m', label: '1m' },
  { value: '5m', label: '5m' },
  { value: '15m', label: '15m' },
];

const FALLBACK_AUTO_TRADE: AutoTradeStatus = {
  enabled: false,
  state: 'OFF',
  policy: null,
  activeMarket: null,
  configuredMarkets: [],
  nextEligibleSession: null,
  hasOpenPosition: false,
  priorityOrder: MARKET_PRIORITY_ORDER,
  statusMessage: 'Backend disconnected. Connect backend to control Auto Trade.',
  updatedAt: null,
};

export function LivePaperPage() {
  const { provider, dataSourceMode } = useAppMode();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialMarket = (searchParams.get('market') ?? 'NIFTY') as MarketSymbol;
  const validInitial: MarketSymbol = MARKET_PRIORITY_ORDER.includes(initialMarket)
    ? initialMarket
    : 'NIFTY';

  const [selectedMarket, setSelectedMarket] = useState<MarketSymbol>(validInitial);
  const [timeframe, setTimeframe] = useState<Timeframe>('1m');
  const [overrideAutoTrade, setOverrideAutoTrade] = useState<AutoTradeStatus | null>(null);

  const handleSelectMarket = (market: MarketSymbol) => {
    setSelectedMarket(market);
    setSearchParams({ market });
  };

  const candlesState = useAsyncData(
    () => provider.getMarketCandles(selectedMarket, timeframe),
    [provider, selectedMarket, timeframe]
  );

  const marketsState = useAsyncData(() => provider.getMarkets(), [provider]);
  const signalsState = useAsyncData(
    () => provider.getSignals(selectedMarket),
    [provider, selectedMarket]
  );
  const autoTradeState = useAsyncData(() => provider.getAutoTradeStatus(), [provider]);
  const positionState = useAsyncData(() => provider.getOpenPosition('LIVE_PAPER'), [provider]);
  const tradesState = useAsyncData(
    () => provider.getTrades({ accountMode: 'LIVE_PAPER', market: 'ALL' }),
    [provider]
  );

  const currentSignal = signalsState.data?.[0] ?? null;
  const autoTradeStatus = overrideAutoTrade ?? autoTradeState.data ?? FALLBACK_AUTO_TRADE;
  const recentTrades = (tradesState.data ?? []).slice(0, 8);

  return (
    <div className="space-y-5">
      {/* Market selector & timeframe bar */}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <p className="text-[11px] font-medium text-[var(--text-muted)]">
              Viewing Market (does not bypass backend Auto Trade selection rules)
            </p>
            <Tabs
              value={selectedMarket}
              onChange={handleSelectMarket}
              options={MARKET_PRIORITY_ORDER.map((m) => ({ value: m, label: m }))}
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Tabs value={timeframe} onChange={setTimeframe} options={TIMEFRAMES} />
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                candlesState.refetch();
                signalsState.refetch();
                marketsState.refetch();
              }}
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh
            </Button>
          </div>
        </div>
      </Card>

      {/* Main Chart + Signal Details */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
        <Card className="xl:col-span-8">
          <CardHeader
            title={`${selectedMarket} · ${timeframe} Candlestick Chart`}
            subtitle="Strategy base input is 1m candles. Higher timeframes (5m, 15m) are reconstructed by the backend."
            action={
              <Badge tone="neutral">
                {candlesState.data?.source ?? 'UNAVAILABLE'}
              </Badge>
            }
          />

          {candlesState.error && dataSourceMode === 'backend' ? (
            <ErrorState
              error={candlesState.error}
              title="Unable to load market candles"
              onRetry={candlesState.refetch}
            />
          ) : (
            <CandlestickChart
              data={candlesState.data}
              position={positionState.data}
              loading={candlesState.loading}
              height={420}
            />
          )}
        </Card>

        <div className="space-y-4 xl:col-span-4">
          <SignalDetailsPanel market={selectedMarket} signal={currentSignal} />
          <AutoTradeControl
            status={autoTradeStatus}
            markets={marketsState.data ?? []}
            onStatusUpdated={setOverrideAutoTrade}
          />
        </div>
      </div>

      {/* Active position */}
      <ActivePositionPanel position={positionState.data} compact />

      {/* Recent Completed Paper Trades */}
      <Card>
        <CardHeader
          title="Recent Live Paper Trades"
          subtitle="Gross P&L, charges, and net P&L are supplied authoritatively by the backend."
          action={<Badge tone="neutral">LIVE PAPER</Badge>}
        />
        {recentTrades.length === 0 ? (
          <p className="rounded-xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-subtle)] px-4 py-8 text-center text-xs text-[var(--text-secondary)]">
            No completed live paper trades yet.
          </p>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-[var(--border-subtle)]">
            <table className="w-full min-w-[700px] text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[11px] font-medium text-[var(--text-muted)]">
                <tr>
                  <th className="px-3.5 py-2.5">Market</th>
                  <th className="px-3.5 py-2.5">Option Contract</th>
                  <th className="px-3.5 py-2.5">Entry</th>
                  <th className="px-3.5 py-2.5">Exit</th>
                  <th className="px-3.5 py-2.5">Gross P&L</th>
                  <th className="px-3.5 py-2.5">Charges</th>
                  <th className="px-3.5 py-2.5">Net P&L</th>
                  <th className="px-3.5 py-2.5">Result</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {recentTrades.map((t) => (
                  <tr key={t.id} className="hover:bg-[var(--bg-subtle)]">
                    <td className="px-3.5 py-2.5 font-medium">{t.market}</td>
                    <td className="px-3.5 py-2.5 font-mono-num">{t.optionSymbol}</td>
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
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
