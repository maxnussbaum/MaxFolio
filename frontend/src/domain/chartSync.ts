export type DateRangePreset = '1M' | '3M' | '6M' | 'ALL' | 'custom'

export interface DateRange {
  startDate: string
  endDate: string
  preset: DateRangePreset
}

export type ExecutionModeFlag = 'disabled' | 'paper'

export interface ExecutionGuardResult {
  allowed: boolean
  mode: 'historical' | 'current'
  reason: string
}

const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/

export function isValidIsoDate(value: string): boolean {
  if (!ISO_DATE_RE.test(value)) {
    return false
  }
  const [y, m, d] = value.split('-').map(Number)
  if (y === undefined || m === undefined || d === undefined) {
    return false
  }
  const dt = new Date(Date.UTC(y, m - 1, d))
  return (
    dt.getUTCFullYear() === y &&
    dt.getUTCMonth() === m - 1 &&
    dt.getUTCDate() === d
  )
}

function subtractDaysUtc(isoDate: string, days: number): string {
  const [y, m, d] = isoDate.split('-').map(Number)
  const dt = new Date(Date.UTC(y ?? 2026, (m ?? 1) - 1, (d ?? 1) - days))
  return dt.toISOString().slice(0, 10)
}

const PRESET_DAYS: Record<Exclude<DateRangePreset, 'ALL' | 'custom'>, number> = {
  '1M': 30,
  '3M': 90,
  '6M': 180,
}

export function resolveRangeForPreset(
  preset: DateRangePreset,
  latestDate: string,
  earliestDate: string,
): DateRange {
  if (
    preset === 'ALL' ||
    preset === 'custom' ||
    !isValidIsoDate(latestDate) ||
    !isValidIsoDate(earliestDate)
  ) {
    return {
      startDate: earliestDate,
      endDate: latestDate,
      preset,
    }
  }
  const candidateStart = subtractDaysUtc(latestDate, PRESET_DAYS[preset] - 1)
  return {
    startDate: candidateStart < earliestDate ? earliestDate : candidateStart,
    endDate: latestDate,
    preset,
  }
}

export function filterSeriesByRange<T extends { date: string }>(
  series: readonly T[],
  range: DateRange,
  asOfDate: string | null,
): T[] {
  if (!isValidIsoDate(range.startDate) || !isValidIsoDate(range.endDate)) {
    return []
  }
  if (range.startDate > range.endDate) {
    return []
  }
  if (asOfDate !== null && !isValidIsoDate(asOfDate)) {
    return []
  }
  const effectiveEnd =
    asOfDate !== null && asOfDate < range.endDate ? asOfDate : range.endDate
  if (range.startDate > effectiveEnd) {
    return []
  }
  return series.filter((item) => item.date >= range.startDate && item.date <= effectiveEnd)
}

export function isHistoricalMode(asOfDate: string | null, latestDate: string): boolean {
  if (asOfDate === null) {
    return false
  }
  if (!isValidIsoDate(asOfDate) || !isValidIsoDate(latestDate)) {
    return true
  }
  return asOfDate < latestDate
}

export function evaluateExecutionGuard(
  asOfDate: string | null,
  latestDate: string,
  executionFlag: ExecutionModeFlag,
): ExecutionGuardResult {
  if (asOfDate !== null && !isValidIsoDate(asOfDate)) {
    return {
      allowed: false,
      mode: 'historical',
      reason: 'Execution blocked: invalid as-of date (fail-closed historical mode).',
    }
  }
  if (isHistoricalMode(asOfDate, latestDate)) {
    return {
      allowed: false,
      mode: 'historical',
      reason: `Execution blocked in historical mode (as of ${asOfDate}). Jump to latest (${latestDate}) to view current state.`,
    }
  }
  if (executionFlag === 'disabled') {
    return {
      allowed: false,
      mode: 'current',
      reason: 'Execution disabled in this environment (scaffold / synthetic fixtures only).',
    }
  }
  return {
    allowed: true,
    mode: 'current',
    reason: 'Current view eligible for simulated paper proposal review.',
  }
}

export function parseChartTooltipNumber(value: unknown): number {
  if (typeof value === 'number') {
    return Number.isFinite(value) ? value : Number.NaN
  }
  if (typeof value === 'string') {
    const trimmed = value.trim()
    if (trimmed.length === 0) {
      return Number.NaN
    }
    const parsed = Number(trimmed)
    return Number.isFinite(parsed) ? parsed : Number.NaN
  }
  return Number.NaN
}
