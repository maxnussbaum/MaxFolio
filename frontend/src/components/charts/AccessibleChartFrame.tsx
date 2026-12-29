import * as React from 'react'
import { BarChart3, Table2 } from 'lucide-react'
import { Button } from '../ui'

export interface AccessibleChartColumn<T> {
  key: string
  label: string
  align?: 'left' | 'right'
  render: (row: T) => React.ReactNode
}

export interface AccessibleChartFrameProps<T extends { date: string }> {
  title: string
  ariaLabel: string
  rows: readonly T[]
  columns: readonly AccessibleChartColumn<T>[]
  onSelectDate?: (date: string) => void
  children: React.ReactNode
}

export function AccessibleChartFrame<T extends { date: string }>({
  title,
  ariaLabel,
  rows,
  columns,
  onSelectDate,
  children,
}: AccessibleChartFrameProps<T>) {
  const [view, setView] = React.useState<'chart' | 'table'>('chart')

  return (
    <div className="flex h-full min-h-[210px] flex-col gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <span>{rows.length} dated points shown</span>
        <div className="inline-flex items-center gap-1" role="group" aria-label={`${title} display mode`}>
          <Button
            size="sm"
            variant={view === 'chart' ? 'outline' : 'ghost'}
            aria-pressed={view === 'chart'}
            onClick={() => setView('chart')}
            className="h-7 px-2 text-xs"
          >
            <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
            Chart
          </Button>
          <Button
            size="sm"
            variant={view === 'table' ? 'outline' : 'ghost'}
            aria-pressed={view === 'table'}
            onClick={() => setView('table')}
            className="h-7 px-2 text-xs"
          >
            <Table2 className="h-3.5 w-3.5" aria-hidden="true" />
            Table
          </Button>
        </div>
      </div>

      {view === 'chart' ? (
        <div
          role="img"
          aria-label={ariaLabel}
          className="h-[210px] w-full min-w-0 flex-1 overflow-hidden"
        >
          {rows.length === 0 ? (
            <div className="flex h-full items-center justify-center rounded-md border border-dashed border-line bg-panel-muted text-xs text-muted">
              No synthetic observations in selected range.
            </div>
          ) : (
            children
          )}
        </div>
      ) : (
        <div className="max-h-[220px] overflow-auto rounded-md border border-line">
          <table className="w-full border-collapse text-left text-xs">
            <caption className="sr-only">{title} accessible data table</caption>
            <thead className="sticky top-0 bg-panel-muted text-muted">
              <tr>
                {columns.map((col) => (
                  <th
                    key={col.key}
                    scope="col"
                    className={`border-b border-line px-2 py-1.5 font-medium ${col.align === 'right' ? 'text-right' : 'text-left'}`}
                  >
                    {col.label}
                  </th>
                ))}
                {onSelectDate && (
                  <th scope="col" className="border-b border-line px-2 py-1.5 text-right font-medium">
                    Evidence
                  </th>
                )}
              </tr>
            </thead>
            <tbody>
              {[...rows].reverse().map((row) => (
                <tr
                  key={row.date}
                  className="border-b border-line last:border-b-0 hover:bg-panel-muted"
                >
                  {columns.map((col) => (
                    <td
                      key={col.key}
                      className={`px-2 py-1.5 tabular-nums text-ink ${col.align === 'right' ? 'text-right' : 'text-left'}`}
                    >
                      {col.render(row)}
                    </td>
                  ))}
                  {onSelectDate && (
                    <td className="px-2 py-1.5 text-right">
                      <Button
                        size="sm"
                        variant="ghost"
                        className="h-6 px-1.5 text-xs"
                        aria-label={`Inspect evidence for ${row.date}`}
                        onClick={() => onSelectDate(row.date)}
                      >
                        Inspect
                      </Button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
