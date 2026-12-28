import { describe, expect, test } from 'vitest'
import {
  PRIVACY_MASK_TOKEN,
  formatCurrency,
  formatDate,
  formatNumber,
  formatPercent,
} from './format'

describe('format helpers', () => {
  test('formats currency in en-US by default and handles negative/zero', () => {
    expect(formatCurrency(12345.67)).toBe('$12,345.67')
    expect(formatCurrency(-42.5)).toBe('-$42.50')
    expect(formatCurrency(0)).toBe('$0.00')
    expect(formatCurrency(Number.NaN)).toBe('—')
  })

  test('masks currency without leaking numeric text', () => {
    expect(formatCurrency(987654.32, { masked: true })).toBe(PRIVACY_MASK_TOKEN)
  })

  test('formats percentages with explicit digits and masking', () => {
    expect(formatPercent(0.1234)).toBe('12.34%')
    expect(formatPercent(-0.05, { digits: 1 })).toBe('-5.0%')
    expect(formatPercent(0.1234, { masked: true })).toBe(PRIVACY_MASK_TOKEN)
    expect(formatPercent(Number.POSITIVE_INFINITY)).toBe('—')
  })

  test('formats numbers and handles masking and invalid values', () => {
    expect(formatNumber(1234567.891, { digits: 2 })).toBe('1,234,567.89')
    expect(formatNumber(100, { masked: true })).toBe(PRIVACY_MASK_TOKEN)
    expect(formatNumber(Number.NaN)).toBe('—')
  })

  test('formats ISO dates in en-US and rejects invalid or rolled-over dates safely', () => {
    expect(formatDate('2026-05-15')).toBe('May 15, 2026')
    expect(formatDate('2026-02-31')).toBe('—')
    expect(formatDate('2026-13-01')).toBe('—')
    expect(formatDate('not-a-date')).toBe('—')
  })
})
