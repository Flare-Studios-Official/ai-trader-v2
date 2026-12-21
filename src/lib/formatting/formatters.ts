import type { DecimalString, IsoTimestamp } from '../../types/api';

const INR_FORMATTER_2 = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const INR_FORMATTER_0 = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 0,
  maximumFractionDigits: 0,
});

const NUMBER_FORMATTER_2 = new Intl.NumberFormat('en-IN', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const IST_DATE_TIME = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hour12: true,
});

const IST_SHORT_TIME = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hour12: true,
});

const IST_DATE = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  day: '2-digit',
  month: 'short',
  year: 'numeric',
});

/**
 * Formats a backend decimal-safe string into Indian currency (₹) without
 * performing any arithmetic on money values.
 */
export function formatInr(
  value: DecimalString | number | null | undefined,
  options?: { showSign?: boolean; compactDecimals?: boolean }
): string {
  if (value === null || value === undefined || value === '') return '—';
  const str = String(value).trim();
  const numeric = Number(str);
  if (!Number.isFinite(numeric)) return '—';

  const isWhole = Number.isInteger(numeric);
  const formatter = options?.compactDecimals && isWhole ? INR_FORMATTER_0 : INR_FORMATTER_2;
  const formatted = formatter.format(Math.abs(numeric));

  if (numeric < 0) return `-${formatted}`;
  if (options?.showSign && numeric > 0) return `+${formatted}`;
  return formatted;
}

export function formatIndexPoints(
  value: DecimalString | number | null | undefined,
  options?: { showSign?: boolean }
): string {
  if (value === null || value === undefined || value === '') return '—';
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return '—';
  const formatted = NUMBER_FORMATTER_2.format(Math.abs(numeric));
  if (numeric < 0) return `-${formatted}`;
  if (options?.showSign && numeric > 0) return `+${formatted}`;
  return formatted;
}

export function formatPercent(
  value: DecimalString | number | null | undefined,
  options?: { showSign?: boolean; decimals?: number }
): string {
  if (value === null || value === undefined || value === '') return '—';
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return '—';
  const decimals = options?.decimals ?? 2;
  const abs = Math.abs(numeric).toFixed(decimals);
  if (numeric < 0) return `-${abs}%`;
  if (options?.showSign && numeric > 0) return `+${abs}%`;
  return `${abs}%`;
}

/** Determine sign purely for display coloring; never computes derived P&L. */
export function getSignTone(
  value: DecimalString | number | null | undefined
): 'positive' | 'negative' | 'neutral' {
  if (value === null || value === undefined || value === '') return 'neutral';
  const numeric = Number(value);
  if (!Number.isFinite(numeric) || numeric === 0) return 'neutral';
  return numeric > 0 ? 'positive' : 'negative';
}

export function formatIstDateTime(iso: IsoTimestamp | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '—';
  return `${IST_DATE_TIME.format(date)} IST`;
}

export function formatIstTime(iso: IsoTimestamp | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '—';
  return `${IST_SHORT_TIME.format(date)} IST`;
}

export function formatIstDate(value: string | IsoTimestamp | null | undefined): string {
  if (!value) return '—';
  const date = /^\d{4}-\d{2}-\d{2}$/.test(value) ? new Date(`${value}T00:00:00+05:30`) : new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return IST_DATE.format(date);
}

export function formatRelativeAge(iso: IsoTimestamp | null | undefined): string {
  if (!iso) return 'Unavailable';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return 'Unavailable';
  const diffSec = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  if (diffSec < 5) return 'Just now';
  if (diffSec < 60) return `${diffSec}s ago`;
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDay = Math.floor(diffHr / 24);
  return `${diffDay}d ago`;
}
