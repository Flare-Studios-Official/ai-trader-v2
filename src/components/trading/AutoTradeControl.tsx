import { useState } from 'react';
import { Power, PowerOff, ShieldCheck } from 'lucide-react';
import { useAppMode } from '../../hooks/useAppMode';
import { useToast } from '../../hooks/useToast';
import { ApiClientError } from '../../lib/api/provider';
import { formatIstDateTime } from '../../lib/formatting/formatters';
import type { AutoTradeConfig, AutoTradeStatus, MarketSnapshot } from '../../types/api';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { Card, CardHeader } from '../ui/Card';
import { Modal } from '../ui/Modal';
import { AutoTradeMenu } from './AutoTradeMenu';

interface AutoTradeControlProps {
  status: AutoTradeStatus;
  markets: MarketSnapshot[];
  onStatusUpdated?: (next: AutoTradeStatus) => void;
}

function policyLabel(status: AutoTradeStatus): string {
  switch (status.policy) {
    case 'SINGLE_MARKET':
      return `Single Market (${status.configuredMarkets.join(', ') || status.activeMarket || '—'})`;
    case 'CHOOSE_BEST':
      return 'Choose the best (backend automatic)';
    case 'AUTO_SELECT_ON_OPEN':
      return 'Trade when market is open with auto select';
    case 'SELECTED_MARKETS_ON_OPEN':
      return `Trade when market open (${status.configuredMarkets.join(', ') || '—'})`;
    default:
      return 'None selected';
  }
}

function stateBadgeTone(state: AutoTradeStatus['state']) {
  if (state === 'ACTIVE') return 'positive';
  if (state === 'ARMED_WAITING_OPEN' || state === 'DISABLED_WITH_OPEN_POSITION') return 'warning';
  if (state === 'ERROR' || state === 'MARKET_UNAVAILABLE') return 'negative';
  return 'neutral';
}

export function AutoTradeControl({ status, markets, onStatusUpdated }: AutoTradeControlProps) {
  const { provider } = useAppMode();
  const { pushToast } = useToast();

  const [menuOpen, setMenuOpen] = useState(false);
  const [confirmOffOpen, setConfirmOffOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const handleEnableConfig = async (config: AutoTradeConfig) => {
    if (submitting) return;
    setSubmitting(true);
    setActionError(null);
    try {
      const response = await provider.enableAutoTrade(config);
      if (response.ok) {
        onStatusUpdated?.(response.status);
        setMenuOpen(false);
        pushToast({
          title: 'Auto Trade updated',
          description: response.message,
          tone: 'success',
        });
      } else {
        setActionError(response.message || 'Backend did not confirm Auto Trade activation.');
      }
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.apiError.message
          : 'Unable to communicate with backend.';
      setActionError(msg);
      pushToast({
        title: 'Auto Trade not enabled',
        description: msg,
        tone: 'warning',
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleDisable = async () => {
    if (submitting) return;
    setSubmitting(true);
    setActionError(null);
    try {
      const response = await provider.disableAutoTrade();
      if (response.ok) {
        onStatusUpdated?.(response.status);
        setConfirmOffOpen(false);
        pushToast({
          title: 'Auto Trade turned OFF',
          description:
            'New entries are stopped. Any existing open position remains managed by the backend.',
          tone: 'info',
        });
      } else {
        setActionError(response.message || 'Backend did not confirm turning Auto Trade OFF.');
      }
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.apiError.message
          : 'Unable to communicate with backend.';
      setActionError(msg);
      pushToast({
        title: 'Unable to turn OFF Auto Trade',
        description: msg,
        tone: 'warning',
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <Card>
        <CardHeader
          title="Auto Trade Control"
          subtitle="Backend-executed entries only. Turning OFF stops new entries without closing an open position."
          action={<Badge tone={stateBadgeTone(status.state)}>{status.state.replace(/_/g, ' ')}</Badge>}
        />

        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
              <p className="text-[11px] text-[var(--text-muted)]">Selected Policy</p>
              <p className="mt-0.5 text-xs font-medium text-[var(--text-primary)]">
                {policyLabel(status)}
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
              <p className="text-[11px] text-[var(--text-muted)]">Active Market</p>
              <p className="mt-0.5 text-xs font-medium text-[var(--text-primary)]">
                {status.activeMarket ?? 'None selected'}
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
              <p className="text-[11px] text-[var(--text-muted)]">Next Eligible Session</p>
              <p className="mt-0.5 font-mono-num text-xs font-medium text-[var(--text-primary)]">
                {status.nextEligibleSession ? formatIstDateTime(status.nextEligibleSession) : '—'}
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] p-3">
              <p className="text-[11px] text-[var(--text-muted)]">Simultaneous Priority</p>
              <p className="mt-0.5 text-xs font-medium text-[var(--text-primary)]">
                {status.priorityOrder.join(' > ')}
              </p>
            </div>
          </div>

          <p className="flex items-start gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-subtle)] px-3 py-2.5 text-xs text-[var(--text-secondary)]">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" aria-hidden="true" />
            <span>{status.statusMessage}</span>
          </p>

          <div className="flex flex-wrap items-center gap-2.5">
            <Button
              variant="primary"
              size="md"
              onClick={() => {
                setActionError(null);
                setMenuOpen(true);
              }}
            >
              <Power className="h-4 w-4" aria-hidden="true" />
              Turn on Auto Trade
            </Button>

            <Button
              variant="outline"
              size="md"
              onClick={() => {
                setActionError(null);
                setConfirmOffOpen(true);
              }}
            >
              <PowerOff className="h-4 w-4" aria-hidden="true" />
              Turn OFF
            </Button>
          </div>
        </div>
      </Card>

      <AutoTradeMenu
        open={menuOpen}
        onClose={() => setMenuOpen(false)}
        markets={markets}
        submitting={submitting}
        errorMessage={actionError}
        onConfirmConfig={handleEnableConfig}
      />

      <Modal
        open={confirmOffOpen}
        onClose={() => {
          if (!submitting) setConfirmOffOpen(false);
        }}
        title="Turn OFF Auto Trade?"
        subtitle="New paper-trade entries will be prevented. Any existing open position will NOT be closed automatically and will continue to be managed by the backend."
        maxWidthClass="max-w-sm"
        footer={
          <>
            <Button variant="ghost" size="sm" onClick={() => setConfirmOffOpen(false)} disabled={submitting}>
              Cancel
            </Button>
            <Button variant="danger" size="sm" loading={submitting} onClick={handleDisable}>
              Confirm Turn OFF
            </Button>
          </>
        }
      >
        <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
          This sends <code className="font-mono-num">POST /api/v1/auto-trade/disable</code> to the
          backend. State updates only after backend confirmation.
        </p>
        {actionError && (
          <div
            role="alert"
            className="mt-3 rounded-xl border border-[var(--negative-border)] bg-[var(--negative-soft)] px-3 py-2.5 text-xs text-[var(--text-primary)]"
          >
            {actionError}
          </div>
        )}
      </Modal>
    </>
  );
}
