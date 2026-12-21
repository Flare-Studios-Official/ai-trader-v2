import {
  Activity,
  BarChart3,
  History,
  LayoutDashboard,
  ListOrdered,
  PlayCircle,
  Settings,
  ShieldOff,
  X,
} from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { cn } from '../../lib/utils';
import { Badge } from '../ui/Badge';

export const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, shortLabel: 'Home' },
  { to: '/live-paper', label: 'Live Paper', icon: Activity, shortLabel: 'Live' },
  { to: '/replay', label: 'Full Replay', icon: History, shortLabel: 'Replay' },
  { to: '/positions', label: 'Positions & Trades', icon: ListOrdered, shortLabel: 'Trades' },
  { to: '/analytics', label: 'Analytics', icon: BarChart3, shortLabel: 'Analytics' },
  { to: '/settings', label: 'Settings', icon: Settings, shortLabel: 'Settings' },
  { to: '/health', label: 'System Health', icon: PlayCircle, shortLabel: 'Health' },
] as const;

export function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col">
      {/* Brand */}
      <div className="flex items-center justify-between px-4 py-5">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--accent)] text-[var(--accent-fg)] shadow-sm">
            <Activity className="h-4.5 w-4.5" aria-hidden="true" />
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight text-[var(--text-primary)]">
              AI Trader <span className="text-[var(--accent)]">V2</span>
            </p>
            <p className="text-[11px] text-[var(--text-muted)]">Paper Trading Terminal</p>
          </div>
        </div>
        {onNavigate && (
          <button
            type="button"
            onClick={onNavigate}
            aria-label="Close navigation menu"
            className="flex h-9 w-9 cursor-pointer items-center justify-center rounded-lg text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)] lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* Navigation */}
      <nav aria-label="Main navigation" className="flex-1 space-y-1 px-3 py-2">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                'flex min-h-[42px] items-center gap-3 rounded-xl px-3 text-sm font-medium transition-all',
                isActive
                  ? 'border border-[var(--accent-border)] bg-[var(--accent-soft)] text-[var(--accent)]'
                  : 'border border-transparent text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]'
              )
            }
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span className="truncate">{label}</span>
          </NavLink>
        ))}
      </nav>

      {/* Safety footer */}
      <div className="mt-auto border-t border-[var(--border-subtle)] p-3.5">
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[var(--text-secondary)]">
              <ShieldOff className="h-3.5 w-3.5 text-[var(--text-muted)]" aria-hidden="true" />
              Real Trading
            </span>
            <Badge tone="neutral">DISABLED</Badge>
          </div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-[var(--text-muted)]">
            Paper trading only. Scheduler interval locked to 7s (backend-managed).
          </p>
        </div>
      </div>
    </div>
  );
}
