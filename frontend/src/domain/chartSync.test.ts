import { describe, expect, test } from 'vitest'
import {
  evaluateExecutionGuard,
  filterSeriesByRange,
  isHistoricalMode,
  isValidIsoDate,
  parseChartTooltipNumber,
  resolveRangeForPreset,
} from './chartSync'
import { SYNTHETIC_TIME_SERIES, getEarliestFixtureDate, getLatestFixtureDate } from './timeSeriesFixtures'

const LATEST = getLatestFixtureDate()
const EARLIEST = getEarliestFixtureDate()

describe('chartSync', () => {
  test('isValidIsoDate accepts valid YYYY-MM-DD and rejects malformed dates', () => {
    expect(isValidIsoDate('2026-05-15')).toBe(true)
    expect(isValidIsoDate('2024-02-29')).toBe(true)
    expect(isValidIsoDate('2026-02-29')).toBe(false)
    expect(isValidIsoDate('2026-13-01')).toBe(false)
    expect(isValidIsoDate('05/15/2026')).toBe(false)
    expect(isValidIsoDate('')).toBe(false)
    expect(isValidIsoDate('not-a-date')).toBe(false)
  })

  test('resolveRangeForPreset clamps preset startDate to earliestDate', () => {
    const oneMonth = resolveRangeForPreset('1M', LATEST, EARLIEST)
    expect(oneMonth.endDate).toBe(LATEST)
    expect(oneMonth.preset).toBe('1M')
    expect(oneMonth.startDate >= EARLIEST).toBe(true)
    expect(oneMonth.startDate < LATEST).toBe(true)

    const all = resolveRangeForPreset('ALL', LATEST, EARLIEST)
    expect(all.startDate).toBe(EARLIEST)
    expect(all.endDate).toBe(LATEST)

    const oneYear = resolveRangeForPreset('6M', LATEST, EARLIEST)
    expect(oneYear.startDate).toBe(EARLIEST)
    expect(oneYear.endDate).toBe(LATEST)
  })

  test('filterSeriesByRange filters inclusively and caps by asOfDate', () => {
    const range = { startDate: '2026-04-01', endDate: '2026-05-15', preset: 'custom' as const }
    const full = filterSeriesByRange(SYNTHETIC_TIME_SERIES, range, null)
    expect(full.length).toBeGreaterThan(0)
    expect(full[0]?.date).toBe('2026-04-01')
    expect(full[full.length - 1]?.date).toBe('2026-05-15')

    const historical = filterSeriesByRange(SYNTHETIC_TIME_SERIES, range, '2026-04-20')
    expect(historical[historical.length - 1]?.date).toBe('2026-04-20')
    expect(historical.every((pt) => pt.date <= '2026-04-20')).toBe(true)
  })

  test('filterSeriesByRange returns empty array on inverted or invalid range', () => {
    const inverted = { startDate: '2026-05-10', endDate: '2026-04-01', preset: 'custom' as const }
    expect(filterSeriesByRange(SYNTHETIC_TIME_SERIES, inverted, null)).toEqual([])

    const invalid = { startDate: 'bad', endDate: '2026-05-15', preset: 'custom' as const }
    expect(filterSeriesByRange(SYNTHETIC_TIME_SERIES, invalid, null)).toEqual([])

    const invalidAsOf = { startDate: '2026-04-01', endDate: '2026-05-15', preset: 'custom' as const }
    expect(filterSeriesByRange(SYNTHETIC_TIME_SERIES, invalidAsOf, 'bad-date')).toEqual([])
    expect(filterSeriesByRange(SYNTHETIC_TIME_SERIES, invalidAsOf, '2026-03-15')).toEqual([])
  })

  test('isHistoricalMode identifies dates strictly earlier than latestDate', () => {
    expect(isHistoricalMode(null, LATEST)).toBe(false)
    expect(isHistoricalMode(LATEST, LATEST)).toBe(false)
    expect(isHistoricalMode('2026-05-14', LATEST)).toBe(true)
    expect(isHistoricalMode('2026-05-16', LATEST)).toBe(false)
    expect(isHistoricalMode('malformed', LATEST)).toBe(true)
  })

  test('evaluateExecutionGuard fails closed in historical mode, malformed date, or disabled flag', () => {
    const historical = evaluateExecutionGuard('2026-05-01', LATEST, 'paper')
    expect(historical.allowed).toBe(false)
    expect(historical.mode).toBe('historical')
    expect(historical.reason.toLowerCase()).toContain('historical')

    const malformed = evaluateExecutionGuard('invalid', LATEST, 'paper')
    expect(malformed.allowed).toBe(false)
    expect(malformed.mode).toBe('historical')

    const disabled = evaluateExecutionGuard(null, LATEST, 'disabled')
    expect(disabled.allowed).toBe(false)
    expect(disabled.mode).toBe('current')
    expect(disabled.reason.toLowerCase()).toContain('disabled')

    const allowed = evaluateExecutionGuard(LATEST, LATEST, 'paper')
    expect(allowed.allowed).toBe(true)
    expect(allowed.mode).toBe('current')
  })

  test('resolveRangeForPreset does not throw on invalid ISO dates', () => {
    expect(() => resolveRangeForPreset('1M', 'not-a-date', EARLIEST)).not.toThrow()
    expect(() => resolveRangeForPreset('3M', LATEST, 'bad-start')).not.toThrow()
    const safe = resolveRangeForPreset('1M', 'not-a-date', EARLIEST)
    expect(safe.startDate).toBe(EARLIEST)
    expect(safe.endDate).toBe('not-a-date')
  })

  test('parseChartTooltipNumber avoids coercing null/empty/boolean to 0', () => {
    expect(parseChartTooltipNumber(42.5)).toBe(42.5)
    expect(parseChartTooltipNumber('12.3')).toBe(12.3)
    expect(Number.isNaN(parseChartTooltipNumber(null))).toBe(true)
    expect(Number.isNaN(parseChartTooltipNumber(undefined))).toBe(true)
    expect(Number.isNaN(parseChartTooltipNumber(''))).toBe(true)
    expect(Number.isNaN(parseChartTooltipNumber('   '))).toBe(true)
    expect(Number.isNaN(parseChartTooltipNumber(false))).toBe(true)
    expect(Number.isNaN(parseChartTooltipNumber(Number.POSITIVE_INFINITY))).toBe(true)
  })
})
