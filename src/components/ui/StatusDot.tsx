import type { HealthState } from '../../types/api';
import { cn } from '../../lib/utils';

const HEALTH_DOT_COLOR: Record<HealthState, string> = {
  HEALTHY: 'bg-[var(--positive)]',
  DEGRADED: 'bg-[var(--warning)]',
  DISCONNECTED: 'bg-[var(--negative)]',
  STOPPED: 'bg-[var(--negative)]',
  UNKNOWN: 'bg-[var(--neutral)]',
};

export function StatusDot({
  state,
  pulse = false,
  className,
}: {
  state: HealthState;
  pulse?: boolean;
  className?: string;
}) {
  return (
    <span className={cn('relative inline-flex h-2 w-2 shrink-0', className)} aria-hidden="true">
      {pulse && state === 'HEALTHY' && (
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[var(--positive)] opacity-60" />
      )}
      <span className={cn('relative inline-flex h-2 w-2 rounded-full', HEALTH_DOT_COLOR[state])} />
    </span>
  );
}

export function healthStateLabel(state: HealthState): string {
  switch (state) {
    case 'HEALTHY':
      return 'Healthy';
    case 'DEGRADED':
      return 'Degraded';
    case 'DISCONNECTED':
      return 'Disconnected';
    case 'STOPPED':
      return 'Stopped';
    default:
      return 'Unknown';
  }
}

export function healthStateTone(
  state: HealthState
): 'positive' | 'warning' | 'negative' | 'neutral' {
  switch (state) {
    case 'HEALTHY':
      return 'positive';
    case 'DEGRADED':
      return 'warning';
    case 'DISCONNECTED':
    case 'STOPPED':
      return 'negative';
    default:
      return 'neutral';
  }
}
