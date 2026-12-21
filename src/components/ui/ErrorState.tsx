import { AlertTriangle, RefreshCw } from 'lucide-react';
import type { ApiError } from '../../types/api';
import { Button } from './Button';

interface ErrorStateProps {
  error: ApiError;
  title?: string;
  onRetry?: () => void;
}

export function ErrorState({ error, title = 'Unable to load data', onRetry }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="flex flex-col items-start justify-between gap-4 rounded-xl border border-[var(--negative-border)] bg-[var(--negative-soft)] p-4 sm:flex-row sm:items-center"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[var(--negative)]" aria-hidden="true" />
        <div>
          <p className="text-sm font-semibold text-[var(--text-primary)]">{title}</p>
          <p className="mt-0.5 text-xs text-[var(--text-secondary)]">{error.message}</p>
          <p className="mt-1 font-mono-num text-[11px] text-[var(--text-muted)]">
            Code: {error.code}
            {error.status ? ` · HTTP ${error.status}` : ''}
          </p>
        </div>
      </div>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry
        </Button>
      )}
    </div>
  );
}
