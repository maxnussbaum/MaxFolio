export type TimeSeriesStatus = 'synthetic' | 'delayed' | 'unknown'

export interface TimeSeriesProvenance {
  sourceId: string
  knownAt: string
  status: TimeSeriesStatus
  note: string
}

export interface AllocationWeights {
  equity: number
  intl: number
  bond: number
  cash: number
}

export interface TimeSeriesPoint {
  date: string
  portfolioValue: number
  benchmarkValue: number
  dailyReturn: number
  benchmarkReturn: number
  driftPct: number
  weights: AllocationWeights
  provenance: TimeSeriesProvenance
}

export const TIME_SERIES_FIXTURE_VERSION = 'm05c-synthetic-v1'
export const TIME_SERIES_END_DATE = '2026-05-15'
const TOTAL_POINTS = 180

function addDaysUtc(isoDate: string, days: number): string {
  const [y, m, d] = isoDate.split('-').map(Number)
  const dt = new Date(Date.UTC(y ?? 2026, (m ?? 1) - 1, (d ?? 1) + days))
  return dt.toISOString().slice(0, 10)
}

function roundTo(value: number, decimals: number): number {
  const factor = 10 ** decimals
  return Math.round(value * factor) / factor
}

function buildSyntheticTimeSeries(): readonly TimeSeriesPoint[] {
  const startDate = addDaysUtc(TIME_SERIES_END_DATE, -(TOTAL_POINTS - 1))
  const points: TimeSeriesPoint[] = []

  let portfolioValue = 94500
  let benchmarkValue = 94500

  for (let i = 0; i < TOTAL_POINTS; i += 1) {
    const date = addDaysUtc(startDate, i)
    // Deterministic pseudo-periodic returns with zero randomness.
    const waveA = Math.sin(i * 0.21) * 0.0055
    const waveB = Math.cos(i * 0.09) * 0.0032
    const driftTrend = 0.00035
    const dailyReturn = roundTo(driftTrend + waveA + waveB, 5)
    const benchmarkReturn = roundTo(driftTrend + waveA * 0.88 + Math.sin(i * 0.13) * 0.0021, 5)

    portfolioValue = roundTo(portfolioValue * (1 + dailyReturn), 2)
    benchmarkValue = roundTo(benchmarkValue * (1 + benchmarkReturn), 2)

    const driftPct = roundTo(Math.sin(i * 0.11) * 0.024 + 0.004, 5)
    const eqShift = driftPct * 0.65
    const intlShift = driftPct * 0.35
    const equity = roundTo(0.45 + eqShift, 4)
    const intl = roundTo(0.3 + intlShift, 4)
    const bond = roundTo(0.2 - eqShift * 0.5 - intlShift * 0.5, 4)
    const cash = roundTo(1 - equity - intl - bond, 4)

    const status: TimeSeriesStatus =
      i % 29 === 0 && i > 0 ? 'delayed' : i === 45 ? 'unknown' : 'synthetic'
    const note =
      status === 'delayed'
        ? 'Synthetic delayed close feed simulated for provenance drill-down.'
        : status === 'unknown'
          ? 'Synthetic missing vendor confirmation marker.'
          : 'Deterministic synthetic close series for M05c UI verification.'

    points.push({
      date,
      portfolioValue,
      benchmarkValue,
      dailyReturn,
      benchmarkReturn,
      driftPct,
      weights: { equity, intl, bond, cash },
      provenance: {
        sourceId: status === 'delayed' ? 'synth-delayed-feed' : 'synth-eod-v1',
        knownAt: `${date}T21:30:00Z`,
        status,
        note,
      },
    })
  }

  return points
}

export const SYNTHETIC_TIME_SERIES: readonly TimeSeriesPoint[] = buildSyntheticTimeSeries()

export function getLatestFixtureDate(series: readonly TimeSeriesPoint[] = SYNTHETIC_TIME_SERIES): string {
  const last = series[series.length - 1]
  return last ? last.date : TIME_SERIES_END_DATE
}

export function getEarliestFixtureDate(series: readonly TimeSeriesPoint[] = SYNTHETIC_TIME_SERIES): string {
  const first = series[0]
  return first ? first.date : TIME_SERIES_END_DATE
}
