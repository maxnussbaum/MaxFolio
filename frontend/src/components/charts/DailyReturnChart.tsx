import * as React from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { parseChartTooltipNumber } from '../../domain/chartSync'
import { formatDate, formatPercent } from '../../domain/format'
import type { TimeSeriesPoint } from '../../domain/timeSeriesFixtures'
import { usePreferences } from '../PreferencesProvider'
import { AccessibleChartFrame, type AccessibleChartColumn } from './AccessibleChartFrame'
import { useChartSync } from './ChartSyncProvider'

export function DailyReturnChart() {
  const { prefs } = usePreferences()
  const { filteredSeries, syncId, setSelectedDate, setHoveredDate } = useChartSync()

  const columns = React.useMemo<readonly AccessibleChartColumn<TimeSeriesPoint>[]>(
    () => [
      {
        key: 'date',
        label: 'Date',
        render: (row) => formatDate(row.date, { locale: prefs.locale }),
      },
      {
        key: 'dailyReturn',
        label: 'Portfolio',
        align: 'right',
        render: (row) => formatPercent(row.dailyReturn, { locale: prefs.locale, digits: 2 }),
      },
      {
        key: 'benchmarkReturn',
        label: 'Benchmark',
        align: 'right',
        render: (row) => formatPercent(row.benchmarkReturn, { locale: prefs.locale, digits: 2 }),
      },
    ],
    [prefs.locale],
  )

  return (
    <AccessibleChartFrame
      title="Daily Return vs Benchmark"
      ariaLabel={`Bar chart showing daily synthetic returns versus benchmark over ${filteredSeries.length} dates`}
      rows={filteredSeries}
      columns={columns}
      onSelectDate={setSelectedDate}
    >
      <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={180}>
        <BarChart
          data={filteredSeries}
          syncId={syncId}
          margin={{ top: 8, right: 12, left: 4, bottom: 0 }}
          onClick={(state) => {
            if (state && typeof state.activeLabel === 'string') {
              setSelectedDate(state.activeLabel)
            }
          }}
          onMouseMove={(state) => {
            if (state && typeof state.activeLabel === 'string') {
              setHoveredDate(state.activeLabel)
            }
          }}
          onMouseLeave={() => setHoveredDate(null)}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="var(--line)" />
          <XAxis
            dataKey="date"
            stroke="var(--muted)"
            tick={{ fill: 'var(--muted)', fontSize: 11 }}
            minTickGap={24}
          />
          <YAxis
            stroke="var(--muted)"
            tick={{ fill: 'var(--muted)', fontSize: 11 }}
            width={56}
            tickFormatter={(val: number) =>
              formatPercent(val, { locale: prefs.locale, digits: 2 })
            }
          />
          <ReferenceLine y={0} stroke="var(--line)" />
          <Tooltip
            contentStyle={{
              backgroundColor: 'var(--panel)',
              borderColor: 'var(--line)',
              color: 'var(--ink)',
              borderRadius: '8px',
              fontSize: '12px',
            }}
            formatter={(value: unknown, name: unknown) => {
              const numeric = parseChartTooltipNumber(value)
              return [
                formatPercent(numeric, {
                  locale: prefs.locale,
                  digits: 2,
                }),
                name === 'dailyReturn' ? 'Portfolio' : 'Benchmark',
              ]
            }}
          />
          <Bar
            dataKey="dailyReturn"
            name="dailyReturn"
            fill="var(--accent)"
            isAnimationActive={false}
          />
          <Bar
            dataKey="benchmarkReturn"
            name="benchmarkReturn"
            fill="var(--muted)"
            fillOpacity={0.6}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </AccessibleChartFrame>
  )
}
