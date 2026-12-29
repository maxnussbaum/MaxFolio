import * as React from 'react'
import {
  Area,
  AreaChart,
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

export function AllocationDriftChart() {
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
        key: 'driftPct',
        label: 'Drift',
        align: 'right',
        render: (row) => formatPercent(row.driftPct, { locale: prefs.locale, digits: 2 }),
      },
      {
        key: 'equity',
        label: 'US Eq',
        align: 'right',
        render: (row) => formatPercent(row.weights.equity, { locale: prefs.locale, digits: 1 }),
      },
      {
        key: 'bond',
        label: 'Bonds',
        align: 'right',
        render: (row) => formatPercent(row.weights.bond, { locale: prefs.locale, digits: 1 }),
      },
    ],
    [prefs.locale],
  )

  return (
    <AccessibleChartFrame
      title="Allocation Drift"
      ariaLabel={`Area chart showing synthetic allocation drift percentage over ${filteredSeries.length} dates`}
      rows={filteredSeries}
      columns={columns}
      onSelectDate={setSelectedDate}
    >
      <ResponsiveContainer width="100%" height="100%" minWidth={100} minHeight={180}>
        <AreaChart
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
              formatPercent(val, { locale: prefs.locale, digits: 1 })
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
            formatter={(value: unknown) => {
              const numeric = parseChartTooltipNumber(value)
              return [
                formatPercent(numeric, {
                  locale: prefs.locale,
                  digits: 2,
                }),
                'Target Drift',
              ]
            }}
          />
          <Area
            type="monotone"
            dataKey="driftPct"
            name="driftPct"
            stroke="var(--warn)"
            fill="var(--warn)"
            fillOpacity={0.2}
            strokeWidth={2}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </AccessibleChartFrame>
  )
}
