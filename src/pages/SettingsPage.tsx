import { Lock, ShieldOff } from 'lucide-react';
import { ThemeToggle } from '../components/layout/ThemeToggle';
import { Badge } from '../components/ui/Badge';
import { Card, CardHeader } from '../components/ui/Card';
import { StatusDot, healthStateLabel, healthStateTone } from '../components/ui/StatusDot';
import { useAppMode } from '../hooks/useAppMode';
import { useAsyncData } from '../hooks/useAsyncData';
import { formatInr, formatIstDateTime } from '../lib/formatting/formatters';

export function SettingsPage() {
  const { provider, preferredDashboardView, setPreferredDashboardView } = useAppMode();
  const settingsState = useAsyncData(() => provider.getSettings(), [provider]);
  const s = settingsState.data;

  return (
    <div className="space-y-5">
      {/* General Preferences */}
      <Card>
        <CardHeader
          title="General Preferences"
          subtitle="Client-side display preferences stored locally in your browser."
        />
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-4">
            <p className="text-xs font-medium text-[var(--text-primary)]">Appearance Theme</p>
            <p className="mt-0.5 mb-3 text-[11px] text-[var(--text-muted)]">
              Applies across every page in the application.
            </p>
            <ThemeToggle />
          </div>

          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-4">
            <p className="text-xs font-medium text-[var(--text-primary)]">Display Timezone</p>
            <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
              Backend sends ISO 8601 UTC timestamps; UI formats in IST.
            </p>
            <p className="mt-3 font-mono-num text-sm font-semibold text-[var(--text-primary)]">
              Asia/Kolkata (IST)
            </p>
          </div>

          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-4">
            <p className="text-xs font-medium text-[var(--text-primary)]">Preferred Dashboard View</p>
            <p className="mt-0.5 mb-3 text-[11px] text-[var(--text-muted)]">
              Choose default card density.
            </p>
            <div className="inline-flex rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface-solid)] p-0.5">
              {(['overview', 'compact'] as const).map((view) => (
                <button
                  key={view}
                  type="button"
                  onClick={() => setPreferredDashboardView(view)}
                  className={`min-h-[32px] cursor-pointer rounded-lg px-3 text-xs font-medium capitalize transition ${
                    preferredDashboardView === view
                      ? 'bg-[var(--accent-soft)] text-[var(--accent)]'
                      : 'text-[var(--text-muted)] hover:text-[var(--text-primary)]'
                  }`}
                >
                  {view}
                </button>
              ))}
            </div>
          </div>
        </div>
      </Card>

      {/* Trading Configuration (read-only backend-managed) */}
      <Card>
        <CardHeader
          title="Trading Configuration (Backend-Managed)"
          subtitle="Locked V2 requirements displayed from the backend contract. Protected parameters cannot be modified from the browser."
          action={
            <Badge tone="neutral">
              <Lock className="h-3 w-3" aria-hidden="true" />
              Read-Only
            </Badge>
          }
        />

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <SettingRow
            label="Starting Virtual Capital"
            value={s ? formatInr(s.startingVirtualCapital, { compactDecimals: true }) : '₹30,000'}
          />
          <SettingRow
            label="Reserved Capital"
            value={s ? formatInr(s.reservedCapital, { compactDecimals: true }) : '₹5,000'}
          />
          <SettingRow label="Maximum Open Positions" value="1 (system-wide)" />
          <SettingRow label="Lot Sizing" value="Whole-lot sizing only" />
          <SettingRow
            label="Compounding"
            value={s ? (s.compoundingEnabled ? 'Enabled (realized profits)' : 'Disabled') : 'Enabled'}
          />
          <SettingRow label="Force-Close Time" value="3:20 PM IST (no overnight)" />
          <SettingRow
            label="Backend Scheduler Interval"
            value="7 seconds (locked V2)"
            hint="Replaces legacy 5s interval. Runs server-side only."
          />
          <SettingRow
            label="Market Priority Policy"
            value={(s?.marketPriorityOrder ?? ['NIFTY', 'SENSEX', 'BANKNIFTY', 'BANKEX']).join(
              ' > '
            )}
          />
          <SettingRow label="Strategy" value={s?.strategyName ?? 'ApexPulse V13 (1m)'} />
          <SettingRow label="Daily Loss Limit" value="None configured (per V2 spec)" />
          <SettingRow label="Max Trades Per Day" value="None configured (per V2 spec)" />
          <SettingRow label="Intended Replay Schedule" value="~6:00 PM IST (calendar-aware)" />
        </div>
      </Card>

      {/* Market Data Provider Status */}
      <Card>
        <CardHeader
          title="Market Data Provider"
          subtitle="Angel One SmartAPI credentials (API key, PIN, TOTP secret) belong exclusively on the backend and are NEVER stored or requested in the browser."
          action={
            <Badge tone={healthStateTone(s?.providerConnectionState ?? 'DISCONNECTED')}>
              <StatusDot state={s?.providerConnectionState ?? 'DISCONNECTED'} />
              {healthStateLabel(s?.providerConnectionState ?? 'DISCONNECTED')}
            </Badge>
          }
        />

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <SettingRow label="Provider" value={s?.marketDataProvider ?? 'Angel One SmartAPI'} />
          <SettingRow
            label="Last Data Update"
            value={s?.lastDataUpdateAt ? formatIstDateTime(s.lastDataUpdateAt) : '—'}
          />
          <SettingRow label="Feed Freshness" value={s?.dataFreshness ?? 'UNAVAILABLE'} />
          <SettingRow
            label="Historical Data"
            value={
              s?.historicalDataAvailable === true
                ? 'Available'
                : s?.historicalDataAvailable === false
                  ? 'Unavailable'
                  : 'Unknown'
            }
          />
        </div>

        {s?.dataErrors && s.dataErrors.length > 0 && (
          <div className="mt-4 rounded-xl border border-[var(--warning-border)] bg-[var(--warning-soft)] p-3 text-xs text-[var(--text-secondary)]">
            <p className="font-medium text-[var(--warning)]">Provider Messages</p>
            <ul className="mt-1 list-disc pl-5">
              {s.dataErrors.map((err, i) => (
                <li key={i}>{err}</li>
              ))}
            </ul>
          </div>
        )}
      </Card>

      {/* Account & Safety */}
      <Card>
        <CardHeader
          title="Account & Safety"
          subtitle="AI Trader V2 is strictly a paper-trading application."
          action={<Badge tone="neutral">REAL TRADING DISABLED</Badge>}
        />
        <div className="flex items-start gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-4">
          <ShieldOff className="mt-0.5 h-5 w-5 shrink-0 text-[var(--text-muted)]" aria-hidden="true" />
          <div className="text-xs leading-relaxed text-[var(--text-secondary)]">
            <p className="font-medium text-[var(--text-primary)]">
              Real-money order execution is permanently DISABLED in V2.
            </p>
            <p className="mt-1">
              This frontend contains no broker order-placement controls, no real trading API calls,
              and no client-side storage for Angel One credentials, PINs, or TOTP secrets.
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}

function SettingRow({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3.5">
      <p className="text-[11px] text-[var(--text-muted)]">{label}</p>
      <p className="mt-1 font-mono-num text-xs font-semibold text-[var(--text-primary)]">{value}</p>
      {hint && <p className="mt-1 text-[10px] text-[var(--text-muted)]">{hint}</p>}
    </div>
  );
}
