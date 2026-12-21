import { describe, expect, it } from 'vitest';
import {
  formatIndexPoints,
  formatInr,
  formatIstDate,
  formatPercent,
  getSignTone,
} from './formatters';

describe('formatters', () => {
  it('formats INR currency with Indian grouping and optional signs', () => {
    expect(formatInr('30000.00', { compactDecimals: true })).toBe('₹30,000');
    expect(formatInr('1485.40', { showSign: true })).toBe('+₹1,485.40');
    expect(formatInr('-345.00')).toBe('-₹345.00');
    expect(formatInr(null)).toBe('—');
  });

  it('formats index points and percentages safely', () => {
    expect(formatIndexPoints('24812.35')).toBe('24,812.35');
    expect(formatIndexPoints('-184.25', { showSign: true })).toBe('-184.25');
    expect(formatPercent('71.43')).toBe('71.43%');
    expect(formatPercent('-0.35', { showSign: true })).toBe('-0.35%');
  });

  it('determines display sign tone without modifying values', () => {
    expect(getSignTone('10.00')).toBe('positive');
    expect(getSignTone('-10.00')).toBe('negative');
    expect(getSignTone('0.00')).toBe('neutral');
    expect(getSignTone(null)).toBe('neutral');
  });

  it('formats IST dates cleanly', () => {
    expect(formatIstDate('2026-12-18')).toContain('18');
    expect(formatIstDate('invalid')).toBe('—');
  });
});
