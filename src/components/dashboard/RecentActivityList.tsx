import { Bell, CheckCircle2, Info, AlertTriangle, XCircle } from 'lucide-react';
import { formatIstTime } from '../../lib/formatting/formatters';
import type { ActivityEvent } from '../../types/api';
import { Badge } from '../ui/Badge';
import { Card, CardHeader } from '../ui/Card';
import { EmptyState } from '../ui/EmptyState';

const SEVERITY_ICON = {
  INFO: Info,
  SUCCESS: CheckCircle2,
  WARNING: AlertTriangle,
  ERROR: XCircle,
};

const SEVERITY_COLOR = {
  INFO: 'text-[var(--accent)]',
  SUCCESS: 'text-[var(--positive)]',
  WARNING: 'text-[var(--warning)]',
  ERROR: 'text-[var(--negative)]',
};

export function RecentActivityList({ events }: { events: ActivityEvent[] }) {
  return (
    <Card>
      <CardHeader
        title="Recent Activity"
        subtitle="Signals, entries, exits, replay events, and connection alerts"
        action={<Badge tone="neutral">{events.length} items</Badge>}
      />

      {events.length === 0 ? (
        <EmptyState
          compact
          icon={Bell}
          title="No recent activity"
          description="Connect the backend to stream signals, trade completions, replay milestones, and system warnings."
        />
      ) : (
        <ul className="divide-y divide-[var(--border-subtle)]">
          {events.map((event) => {
            const Icon = SEVERITY_ICON[event.severity];
            return (
              <li key={event.id} className="flex items-start gap-3 py-3 first:pt-0 last:pb-0">
                <Icon
                  className={`mt-0.5 h-4 w-4 shrink-0 ${SEVERITY_COLOR[event.severity]}`}
                  aria-hidden="true"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-xs font-medium text-[var(--text-primary)]">{event.title}</p>
                    {event.market && <Badge tone="neutral">{event.market}</Badge>}
                    <Badge tone="neutral">{event.category.replace(/_/g, ' ')}</Badge>
                  </div>
                  {event.detail && (
                    <p className="mt-0.5 text-xs text-[var(--text-secondary)]">{event.detail}</p>
                  )}
                </div>
                <span className="shrink-0 font-mono-num text-[11px] text-[var(--text-muted)]">
                  {formatIstTime(event.timestamp)}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}
