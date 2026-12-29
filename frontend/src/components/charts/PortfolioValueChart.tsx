import * as React from 'react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { parseChartTooltipNumber } from '../../domain/chartSync'
import { PRIVACY_MASK_TOKEN, formatCurrency, formatDate } from '../../domain/format'
import type { TimeSeriesPoint } from '../../domain/timeSeriesFixtures'
import { usePreferences } from '../PreferencesProvider'
import { AccessibleChartFrame, type AccessibleChartColumn } from './AccessibleChartFrame'
import { useChartSync } from './ChartSyncProvider'

export function PortfolioValueChart() {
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
        key: 'portfolioValue',
        label: 'Portfolio',
        align: 'right',
        render: (row) =>
          formatCurrency(row.portfolioValue, {
            locale: prefs.locale,
            masked: prefs.privacyMask,
          }),
      },
      {
        key: 'benchmarkValue',
        label: 'Benchmark',
        align: 'right',
        render: (row) =>
          formatCurrency(row.benchmarkValue, {
            locale: prefs.locale,
            masked: prefs.privacyMask,
          }),
      },
    ],
    [prefs.locale, prefs.privacyMask],
  )

  return (
    <AccessibleChartFrame
      title="Portfolio vs Benchmark"
      ariaLabel={`Area chart comparing synthetic portfolio value and benchmark over ${filteredSeries.length} dates`}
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
            width={prefs.privacyMask ? 54 : 74}
            tickFormatter={(val: number) =>
              prefs.privacyMask
                ? PRIVACY_MASK_TOKEN
                : formatCurrency(val, { locale: prefs.locale, masked: false, digits: 0 })
            }
          />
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
                formatCurrency(numeric, {
                  locale: prefs.locale,
                  masked: prefs.privacyMask,
                }),
                name === 'portfolioValue' ? 'Portfolio' : 'Benchmark',
              ]
            }}
          />
          <Area
            type="monotone"
            dataKey="benchmarkValue"
            name="benchmarkValue"
            stroke="var(--muted)"
            fill="var(--panel-muted)"
            fillOpacity={0.6}
            strokeWidth={1.5}
            isAnimationActive={false}
          />
          <Area
            type="monotone"
            dataKey="portfolioValue"
            name="portfolioValue"
            stroke="var(--accent)"
            fill="var(--accent)"
            fillOpacity={0.18}
            strokeWidth={2}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </AccessibleChartFrame>
  )
}
