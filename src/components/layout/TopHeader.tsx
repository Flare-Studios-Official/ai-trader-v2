import { Menu, FlaskConical, Radio, History, ShieldAlert } from 'lucide-react';
import { useAppMode } from '../../hooks/useAppMode';
import { cn } from '../../lib/utils';
import { Badge } from '../ui/Badge';
import { StatusDot } from '../ui/StatusDot';
import { ThemeToggle } from './ThemeToggle';

interface TopHeaderProps {
  pageTitle: string;
  onOpenMobileMenu: () => void;
}

export function TopHeader({ pageTitle, onOpenMobileMenu }: TopHeaderProps) {
  const {
    accountMode,
    setAccountMode,
    dataSourceMode,
    isBackendConfigured,
    setPreviewDemoEnabled,
  } = useAppMode();

  const backendDotState =
    dataSourceMode === 'backend' ? 'HEALTHY' : dataSourceMode === 'demo' ? 'DEGRADED' : 'DISCONNECTED';

  return (
    <header className="sticky top-0 z-30 border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] backdrop-blur-xl">
      <div className="flex min-h-[60px] flex-wrap items-center justify-between gap-3 px-4 py-2 sm:px-6">
        {/* Left: menu button + page title */}
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            className="flex h-10 w-10 cursor-pointer items-center justify-center rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-[var(--text-primary)] transition hover:bg-[var(--bg-hover)] lg:hidden"
          >
            <Menu className="h-4.5 w-4.5" />
          </button>
          <div>
            <h1 className="text-base font-semibold tracking-tight text-[var(--text-primary)] sm:text-lg">
              {pageTitle}
            </h1>
          </div>
        </div>

        {/* Right: mode switcher, connection status, theme */}
        <div className="flex flex-wrap items-center gap-2 sm:gap-2.5">
          {/* Unmistakable Account Mode Toggle: Live Paper vs Replay */}
          <div
            role="group"
            aria-label="Account mode"
            className="inline-flex items-center gap-0.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-0.5"
          >
            <button
              type="button"
              onClick={() => setAccountMode('LIVE_PAPER')}
              aria-pressed={accountMode === 'LIVE_PAPER'}
              className={cn(
                'inline-flex min-h-[32px] cursor-pointer items-center gap-1.5 rounded-lg px-2.5 text-xs font-medium transition-all',
                accountMode === 'LIVE_PAPER'
                  ? 'bg-[var(--accent-soft)] text-[var(--accent)] border border-[var(--accent-border)]'
                  : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-transparent'
              )}
            >
              <Radio className="h-3 w-3" aria-hidden="true" />
              <span className="hidden sm:inline">Live Paper</span>
              <span className="sm:hidden">Live</span>
            </button>
            <button
              type="button"
              onClick={() => setAccountMode('REPLAY')}
              aria-pressed={accountMode === 'REPLAY'}
              className={cn(
                'inline-flex min-h-[32px] cursor-pointer items-center gap-1.5 rounded-lg px-2.5 text-xs font-medium transition-all',
                accountMode === 'REPLAY'
                  ? 'bg-[var(--warning-soft)] text-[var(--warning)] border border-[var(--warning-border)]'
                  : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] border border-transparent'
              )}
            >
              <History className="h-3 w-3" aria-hidden="true" />
              <span>Replay</span>
            </button>
          </div>

          {/* Connection status pill */}
          <Badge
            tone={
              dataSourceMode === 'backend'
                ? 'positive'
                : dataSourceMode === 'demo'
                  ? 'warning'
                  : 'negative'
            }
          >
            <StatusDot state={backendDotState} />
            {dataSourceMode === 'backend'
              ? 'Backend URL Configured'
              : dataSourceMode === 'demo'
                ? 'DEMO DATA · PREVIEW'
                : 'Backend Disconnected'}
          </Badge>

          {/* Optional Demo Preview toggle when backend is not configured */}
          {!isBackendConfigured && (
            <button
              type="button"
              onClick={() => setPreviewDemoEnabled(dataSourceMode !== 'demo')}
              className="inline-flex min-h-[34px] cursor-pointer items-center gap-1.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-2.5 text-xs font-medium text-[var(--text-secondary)] transition hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
              title="Toggle static UI preview data (never treated as live backend data)"
            >
              <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden md:inline">
                {dataSourceMode === 'demo' ? 'Exit Preview' : 'Preview Demo'}
              </span>
            </button>
          )}

          <ThemeToggle compact />
        </div>
      </div>

      {/* Persistent transparent banner for Demo Preview or Replay Mode */}
      {dataSourceMode === 'demo' && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--warning-border)] bg-[var(--warning-soft)] px-4 py-1.5 text-xs text-[var(--text-primary)] sm:px-6">
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-[var(--warning)]" aria-hidden="true" />
            <span>
              <strong>DEMO DATA · PREVIEW MODE:</strong> Displaying static sample UI payloads. Not
              connected to Angel One or the backend. Auto Trade and Replay execution are blocked.
            </span>
          </div>
        </div>
      )}
    </header>
  );
}
