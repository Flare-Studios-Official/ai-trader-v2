import {
  formatInr,
  formatIstDate,
  formatIstDateTime,
  formatPercent,
  getSignTone,
} from '../../lib/formatting/formatters';
import { cn } from '../../lib/utils';
import type { ReplayReport } from '../../types/api';
import { Badge } from '../ui/Badge';
import { Card, CardHeader } from '../ui/Card';
import { dataQualityTone, replayStateTone } from './ReplayProgressView';

export function ReplayReportView({ report }: { report: ReplayReport }) {
  return (
    <Card>
      <CardHeader
        title={`Consolidated Replay Report · ${formatIstDate(report.tradingDate)}`}
        subtitle={`${report.overallResultLabel} · Generated ${formatIstDateTime(report.generatedAt)}`}
        action={
          <div className="flex flex-wrap gap-2">
            <Badge tone={replayStateTone(report.state)}>{report.state.replace(/_/g, ' ')}</Badge>
            <Badge tone={dataQualityTone(report.dataQuality.status)}>
              {report.dataQuality.status.replace(/_/g, ' ')}
            </Badge>
          </div>
        }
      />

      {/* Summary metrics */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        <Metric label="Starting Capital" value={formatInr(report.startingCapital, { compactDecimals: true })} />
        <Metric label="Ending Capital" value={formatInr(report.endingCapital)} />
        <Metric
          label="Net P&L"
          value={formatInr(report.netPnl, { showSign: true })}
          tone={getSignTone(report.netPnl)}
        />
        <Metric
          label="Gross P&L"
          value={formatInr(report.grossPnl, { showSign: true })}
          tone={getSignTone(report.grossPnl)}
        />
        <Metric label="Total Charges" value={formatInr(report.totalCharges)} />
        <Metric label="Total Trades" value={String(report.totalTrades)} />
        <Metric label="Winning Trades" value={String(report.winningTrades)} tone="positive" />
        <Metric label="Losing Trades" value={String(report.losingTrades)} tone="negative" />
        <Metric label="Win Rate" value={formatPercent(report.winRatePercent)} />
        <Metric
          label="Max Drawdown"
          value={report.maxDrawdown ? formatInr(report.maxDrawdown) : '—'}
          tone="negative"
        />
      </div>

      {/* Market-wise table */}
      <div className="mt-5">
        <h4 className="mb-2 text-xs font-semibold tracking-wide text-[var(--text-secondary)] uppercase">
          Market-Wise Results
        </h4>
        <div className="overflow-x-auto rounded-xl border border-[var(--border-subtle)]">
          <table className="w-full min-w-[600px] text-left text-xs">
            <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[11px] font-medium text-[var(--text-muted)]">
              <tr>
                <th className="px-3.5 py-2.5">Market</th>
                <th className="px-3.5 py-2.5">Trades</th>
                <th className="px-3.5 py-2.5">Win / Loss</th>
                <th className="px-3.5 py-2.5">Win Rate</th>
                <th className="px-3.5 py-2.5">Gross P&L</th>
                <th className="px-3.5 py-2.5">Charges</th>
                <th className="px-3.5 py-2.5">Net P&L</th>
                <th className="px-3.5 py-2.5">Data Quality</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {report.marketResults.map((row) => (
                <tr key={row.market} className="hover:bg-[var(--bg-subtle)]">
                  <td className="px-3.5 py-2.5 font-semibold text-[var(--text-primary)]">
                    {row.market}
                  </td>
                  <td className="px-3.5 py-2.5 font-mono-num">{row.trades}</td>
                  <td className="px-3.5 py-2.5 font-mono-num">
                    {row.winningTrades} / {row.losingTrades}
                  </td>
                  <td className="px-3.5 py-2.5 font-mono-num">
                    {formatPercent(row.winRatePercent)}
                  </td>
                  <td className="px-3.5 py-2.5 font-mono-num">
                    {formatInr(row.grossPnl, { showSign: true })}
                  </td>
                  <td className="px-3.5 py-2.5 font-mono-num">{formatInr(row.charges)}</td>
                  <td
                    className={cn(
                      'px-3.5 py-2.5 font-mono-num font-medium',
                      getSignTone(row.netPnl) === 'positive' && 'text-[var(--positive)]',
                      getSignTone(row.netPnl) === 'negative' && 'text-[var(--negative)]'
                    )}
                  >
                    {formatInr(row.netPnl, { showSign: true })}
                  </td>
                  <td className="px-3.5 py-2.5">
                    <Badge tone={dataQualityTone(row.dataQuality.status)}>
                      {row.dataQuality.status.replace(/_/g, ' ')}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Trade-by-trade details */}
      {report.trades.length > 0 && (
        <div className="mt-5">
          <h4 className="mb-2 text-xs font-semibold tracking-wide text-[var(--text-secondary)] uppercase">
            Replay Trades
          </h4>
          <div className="overflow-x-auto rounded-xl border border-[var(--border-subtle)]">
            <table className="w-full min-w-[680px] text-left text-xs">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[11px] font-medium text-[var(--text-muted)]">
                <tr>
                  <th className="px-3.5 py-2.5">Market</th>
                  <th className="px-3.5 py-2.5">Option Contract</th>
                  <th className="px-3.5 py-2.5">Type</th>
                  <th className="px-3.5 py-2.5">Entry</th>
                  <th className="px-3.5 py-2.5">Exit</th>
                  <th className="px-3.5 py-2.5">Charges</th>
                  <th className="px-3.5 py-2.5">Net P&L</th>
                  <th className="px-3.5 py-2.5">Result</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {report.trades.map((t) => (
                  <tr key={t.id} className="hover:bg-[var(--bg-subtle)]">
                    <td className="px-3.5 py-2.5 font-medium">{t.market}</td>
                    <td className="px-3.5 py-2.5 font-mono-num">{t.optionSymbol}</td>
                    <td className="px-3.5 py-2.5">
                      <Badge tone="accent">{t.optionType}</Badge>
                    </td>
                    <td className="px-3.5 py-2.5 font-mono-num">{formatInr(t.entryPrice)}</td>
                    <td className="px-3.5 py-2.5 font-mono-num">{formatInr(t.exitPrice)}</td>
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
        </div>
      )}

      {/* Execution assumptions */}
      {report.executionAssumptions.length > 0 && (
        <div className="mt-5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3.5">
          <h4 className="text-xs font-semibold text-[var(--text-primary)]">Execution Assumptions</h4>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-xs text-[var(--text-secondary)]">
            {report.executionAssumptions.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}

function Metric({
  label,
  value,
  tone = 'neutral',
}: {
  label: string;
  value: string;
  tone?: 'positive' | 'negative' | 'neutral';
}) {
  return (
    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
      <p className="text-[11px] text-[var(--text-muted)]">{label}</p>
      <p
        className={cn(
          'mt-1 font-mono-num text-sm font-semibold',
          tone === 'positive' && 'text-[var(--positive)]',
          tone === 'negative' && 'text-[var(--negative)]',
          tone === 'neutral' && 'text-[var(--text-primary)]'
        )}
      >
        {value}
      </p>
    </div>
  );
}
