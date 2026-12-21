import type { HTMLAttributes, ReactNode } from 'react';
import { cn } from '../../lib/utils';

export type BadgeTone = 'neutral' | 'accent' | 'positive' | 'negative' | 'warning';

const TONE_MAP: Record<BadgeTone, string> = {
  neutral:
    'bg-[var(--neutral-soft)] text-[var(--text-secondary)] border-[var(--neutral-border)]',
  accent: 'bg-[var(--accent-soft)] text-[var(--accent)] border-[var(--accent-border)]',
  positive: 'bg-[var(--positive-soft)] text-[var(--positive)] border-[var(--positive-border)]',
  negative: 'bg-[var(--negative-soft)] text-[var(--negative)] border-[var(--negative-border)]',
  warning: 'bg-[var(--warning-soft)] text-[var(--warning)] border-[var(--warning-border)]',
};

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
  children: ReactNode;
}

export function Badge({ tone = 'neutral', className, children, ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium tracking-wide whitespace-nowrap',
        TONE_MAP[tone],
        className
      )}
      {...props}
    >
      {children}
    </span>
  );
}
