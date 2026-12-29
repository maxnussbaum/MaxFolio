import * as React from 'react'
import {
  evaluateExecutionGuard,
  filterSeriesByRange,
  isHistoricalMode,
  resolveRangeForPreset,
  type DateRange,
  type DateRangePreset,
  type ExecutionGuardResult,
  type ExecutionModeFlag,
} from '../../domain/chartSync'
import {
  SYNTHETIC_TIME_SERIES,
  getEarliestFixtureDate,
  getLatestFixtureDate,
  type TimeSeriesPoint,
} from '../../domain/timeSeriesFixtures'

export const WORKSPACE_CHART_SYNC_ID = 'maxfolio-workspace-sync'

interface ChartSyncContextValue {
  syncId: string
  series: readonly TimeSeriesPoint[]
  filteredSeries: TimeSeriesPoint[]
  earliestDate: string
  latestDate: string
  range: DateRange
  setPreset: (preset: DateRangePreset) => void
  setCustomRange: (startDate: string, endDate: string) => void
  asOfDate: string | null
  setAsOfDate: (date: string | null) => void
  resetToLatest: () => void
  selectedDate: string | null
  setSelectedDate: (date: string | null) => void
  hoveredDate: string | null
  setHoveredDate: (date: string | null) => void
  isHistorical: boolean
  executionGuard: ExecutionGuardResult
  selectedPoint: TimeSeriesPoint | null
}

const ChartSyncContext = React.createContext<ChartSyncContextValue | null>(null)

export interface ChartSyncProviderProps {
  children: React.ReactNode
  syncKey?: string
  series?: readonly TimeSeriesPoint[]
  initialPreset?: DateRangePreset
  initialAsOfDate?: string | null
  executionFlag?: ExecutionModeFlag
  onRangePresetChange?: (preset: DateRangePreset) => void
  onAsOfDateChange?: (asOfDate: string | null) => void
}

export function ChartSyncProvider({
  children,
  syncKey,
  series = SYNTHETIC_TIME_SERIES,
  initialPreset = '3M',
  initialAsOfDate = null,
  executionFlag = 'disabled',
  onRangePresetChange,
  onAsOfDateChange,
}: ChartSyncProviderProps) {
  const earliestDate = React.useMemo(() => getEarliestFixtureDate(series), [series])
  const latestDate = React.useMemo(() => getLatestFixtureDate(series), [series])

  const [range, setRange] = React.useState<DateRange>(() =>
    resolveRangeForPreset(initialPreset, latestDate, earliestDate),
  )
  const [asOfDate, setAsOfDateState] = React.useState<string | null>(initialAsOfDate)
  const [selectedDate, setSelectedDate] = React.useState<string | null>(null)
  const [hoveredDate, setHoveredDate] = React.useState<string | null>(null)

  const prevSyncKeyRef = React.useRef(syncKey)
  React.useEffect(() => {
    if (syncKey !== prevSyncKeyRef.current) {
      prevSyncKeyRef.current = syncKey
      setRange(resolveRangeForPreset(initialPreset, latestDate, earliestDate))
      setAsOfDateState(initialAsOfDate)
      setSelectedDate(null)
      setHoveredDate(null)
    }
  }, [earliestDate, initialAsOfDate, initialPreset, latestDate, syncKey])

  const setPreset = React.useCallback(
    (preset: DateRangePreset) => {
      setRange(resolveRangeForPreset(preset, latestDate, earliestDate))
      onRangePresetChange?.(preset)
    },
    [earliestDate, latestDate, onRangePresetChange],
  )

  const setCustomRange = React.useCallback(
    (startDate: string, endDate: string) => {
      setRange({ startDate, endDate, preset: 'custom' })
      onRangePresetChange?.('custom')
    },
    [onRangePresetChange],
  )

  const setAsOfDate = React.useCallback(
    (next: string | null) => {
      const normalized = next && next.trim().length > 0 ? next.trim() : null
      setAsOfDateState(normalized)
      onAsOfDateChange?.(normalized)
    },
    [onAsOfDateChange],
  )

  const resetToLatest = React.useCallback(() => {
    setAsOfDate(null)
  }, [setAsOfDate])

  const filteredSeries = React.useMemo(
    () => filterSeriesByRange(series, range, asOfDate),
    [asOfDate, range, series],
  )

  const isHistorical = React.useMemo(
    () => isHistoricalMode(asOfDate, latestDate),
    [asOfDate, latestDate],
  )

  const executionGuard = React.useMemo(
    () => evaluateExecutionGuard(asOfDate, latestDate, executionFlag),
    [asOfDate, executionFlag, latestDate],
  )

  const selectedPoint = React.useMemo(() => {
    if (!selectedDate) {
      return null
    }
    return series.find((pt) => pt.date === selectedDate) ?? null
  }, [selectedDate, series])

  const value = React.useMemo<ChartSyncContextValue>(
    () => ({
      syncId: WORKSPACE_CHART_SYNC_ID,
      series,
      filteredSeries,
      earliestDate,
      latestDate,
      range,
      setPreset,
      setCustomRange,
      asOfDate,
      setAsOfDate,
      resetToLatest,
      selectedDate,
      setSelectedDate,
      hoveredDate,
      setHoveredDate,
      isHistorical,
      executionGuard,
      selectedPoint,
    }),
    [
      asOfDate,
      earliestDate,
      executionGuard,
      filteredSeries,
      hoveredDate,
      isHistorical,
      latestDate,
      range,
      resetToLatest,
      selectedDate,
      selectedPoint,
      series,
      setAsOfDate,
      setCustomRange,
      setPreset,
    ],
  )

  return <ChartSyncContext.Provider value={value}>{children}</ChartSyncContext.Provider>
}

export function useChartSync(): ChartSyncContextValue {
  const ctx = React.useContext(ChartSyncContext)
  if (!ctx) {
    throw new Error('useChartSync must be used within ChartSyncProvider')
  }
  return ctx
}
