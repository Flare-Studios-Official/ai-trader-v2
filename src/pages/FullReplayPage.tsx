import { useState } from 'react';
import { History, Play, ShieldAlert } from 'lucide-react';
import { ReplayHistoryTable } from '../components/replay/ReplayHistoryTable';
import { ReplayProgressView } from '../components/replay/ReplayProgressView';
import { ReplayReportView } from '../components/replay/ReplayReportView';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card } from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';
import { useAppMode } from '../hooks/useAppMode';
import { useAsyncData } from '../hooks/useAsyncData';
import { useToast } from '../hooks/useToast';
import { ApiClientError } from '../lib/api/provider';

export function FullReplayPage() {
  const { provider } = useAppMode();
  const { pushToast } = useToast();
  const [starting, setStarting] = useState(false);
  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null);
  const [startError, setStartError] = useState<string | null>(null);

  const currentReplayState = useAsyncData(() => provider.getCurrentReplay(), [provider]);
  const historyState = useAsyncData(() => provider.getReplayHistory(), [provider]);

  const activeSessionId =
    selectedSessionId ?? currentReplayState.data?.id ?? historyState.data?.[0]?.id ?? null;

  const reportState = useAsyncData(
    () => (activeSessionId ? provider.getReplayReport(activeSessionId) : Promise.resolve(null)),
    [provider, activeSessionId]
  );

  const handleRunFullReplay = async () => {
    if (starting) return;
    setStarting(true);
    setStartError(null);
    try {
      const session = await provider.startFullReplay();
      setSelectedSessionId(session.id);
      currentReplayState.refetch();
      historyState.refetch();
      pushToast({
        title: 'Full Replay started',
        description: `Replay session ${session.id} queued for ${session.tradingDate}.`,
        tone: 'success',
      });
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.apiError.message
          : 'Unable to start Full Replay on backend.';
      setStartError(msg);
      pushToast({
        title: 'Full Replay not started',
        description: msg,
        tone: 'warning',
      });
    } finally {
      setStarting(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Header control card */}
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Previous Trading Day Full Replay
              </h2>
              <Badge tone="warning">SEPARATE REPLAY ACCOUNT</Badge>
            </div>
            <p className="max-w-2xl text-xs leading-relaxed text-[var(--text-secondary)]">
              Runs one consolidated full-session replay covering{' '}
              <strong>NIFTY, SENSEX, BANKNIFTY, and BANKEX</strong> for the latest completed
              exchange trading day (default intended schedule ~6:00 PM IST, exchange-calendar aware).
              Missing historical option contracts mark the session{' '}
              <strong>INCOMPLETE</strong> or <strong>BLOCKED</strong> — synthetic prices are never
              used.
            </p>
          </div>

          <Button
            variant="primary"
            size="lg"
            loading={starting}
            onClick={handleRunFullReplay}
          >
            <Play className="h-4 w-4" aria-hidden="true" />
            Run Full Replay
          </Button>
        </div>

        {startError && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2.5 rounded-xl border border-[var(--negative-border)] bg-[var(--negative-soft)] px-3.5 py-2.5 text-xs text-[var(--text-primary)]"
          >
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[var(--negative)]" aria-hidden="true" />
            <span>{startError}</span>
          </div>
        )}
      </Card>

      {/* Current session progress */}
      {currentReplayState.data ? (
        <ReplayProgressView session={currentReplayState.data} />
      ) : (
        <Card>
          <EmptyState
            icon={History}
            title="No replay session active"
            description="Connect the backend and click Run Full Replay to execute a verified Previous Trading Day Replay across all four markets as one consolidated session."
          />
        </Card>
      )}

      {/* Consolidated Report */}
      {reportState.data && <ReplayReportView report={reportState.data} />}

      {/* Replay History (latest 15) */}
      <ReplayHistoryTable
        items={historyState.data ?? []}
        selectedId={activeSessionId}
        onSelect={setSelectedSessionId}
      />
    </div>
  );
}
