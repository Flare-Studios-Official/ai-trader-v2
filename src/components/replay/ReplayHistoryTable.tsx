import { History } from 'lucide-react';
import {
  formatInr,
  formatIstDate,
  formatIstDateTime,
  getSignTone,
} from '../../lib/formatting/formatters';
import { cn } from '../../lib/utils';
import type { ReplayHistoryItem } from '../../types/api';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { Card, CardHeader } from '../ui/Card';
import { EmptyState } from '../ui/EmptyState';
import { dataQualityTone, replayStateTone } from './ReplayProgressView';

export function ReplayHistoryTable({
  items,
  selectedId,
  onSelect,
}: {
  items: ReplayHistoryItem[];
  selectedId: string | null;
  onSelect: (sessionId: string) => void;
}) {
  return (
    <Card>
      <CardHeader
        title="Replay History"
        subtitle="Latest 15 consolidated Previous Trading Day Replay sessions"
        action={<Badge tone="neutral">{items.length} / 15</Badge>}
      />

      {items.length === 0 ? (
        <EmptyState
          compact
          icon={History}
          title="No replay sessions yet"
          description="Once the backend executes Full Replay sessions, up to the latest 15 sessions will appear here for inspection."
        />
      ) : (
        <div className="overflow-x-auto rounded-xl border border-[var(--border-subtle)]">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[11px] font-medium text-[var(--text-muted)]">
              <tr>
                <th className="px-3.5 py-2.5">Trading Date</th>
                <th className="px-3.5 py-2.5">Status</th>
                <th className="px-3.5 py-2.5">Total Trades</th>
                <th className="px-3.5 py-2.5">Net P&L</th>
                <th className="px-3.5 py-2.5">Data Quality</th>
                <th className="px-3.5 py-2.5">Completed</th>
                <th className="px-3.5 py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {items.map((item) => (
                <tr
                  key={item.id}
                  className={cn(
                    'transition hover:bg-[var(--bg-subtle)]',
                    selectedId === item.id && 'bg-[var(--accent-soft)]'
                  )}
                >
                  <td className="px-3.5 py-2.5 font-medium text-[var(--text-primary)]">
                    {formatIstDate(item.tradingDate)}
                  </td>
                  <td className="px-3.5 py-2.5">
                    <Badge tone={replayStateTone(item.state)}>{item.state.replace(/_/g, ' ')}</Badge>
                  </td>
                  <td className="px-3.5 py-2.5 font-mono-num">{item.totalTrades ?? '—'}</td>
                  <td
                    className={cn(
                      'px-3.5 py-2.5 font-mono-num font-medium',
                      getSignTone(item.netPnl) === 'positive' && 'text-[var(--positive)]',
                      getSignTone(item.netPnl) === 'negative' && 'text-[var(--negative)]'
                    )}
                  >
                    {item.netPnl ? formatInr(item.netPnl, { showSign: true }) : '—'}
                  </td>
                  <td className="px-3.5 py-2.5">
                    <Badge tone={dataQualityTone(item.dataQualityStatus)}>
                      {item.dataQualityStatus.replace(/_/g, ' ')}
                    </Badge>
                  </td>
                  <td className="px-3.5 py-2.5 font-mono-num text-[var(--text-secondary)]">
                    {formatIstDateTime(item.completedAt)}
                  </td>
                  <td className="px-3.5 py-2.5 text-right">
                    <Button size="sm" variant="secondary" onClick={() => onSelect(item.id)}>
                      Inspect
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
