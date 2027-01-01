import * as React from 'react'
import {
  columnFilteringFeature,
  columnVisibilityFeature,
  createFilteredRowModel,
  createSortedRowModel,
  flexRender,
  globalFilteringFeature,
  rowSortingFeature,
  tableFeatures,
  useTable,
  type ColumnDef,
  type RowData,
  type SortingState,
} from '@tanstack/react-table'
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react'
import { PRIVACY_MASK_TOKEN } from '../../domain/format'
import { cn } from '../../lib/utils'
import { Alert } from './alert'
import { Input } from './input'

export interface DataTableColumnMeta {
  label?: string
  align?: 'left' | 'right'
  sensitive?: boolean
}

const DATA_TABLE_FEATURES = tableFeatures({
  columnFilteringFeature,
  columnVisibilityFeature,
  globalFilteringFeature,
  rowSortingFeature,
  filteredRowModel: createFilteredRowModel(),
  sortedRowModel: createSortedRowModel(),
})

export type DataTableColumnDef<TData extends RowData> = ColumnDef<
  typeof DATA_TABLE_FEATURES,
  TData,
  unknown
>

export interface DataTableProps<TData extends RowData> {
  caption: string
  data: readonly TData[]
  columns: DataTableColumnDef<TData>[]
  masked?: boolean
  loading?: boolean
  error?: string | null
  emptyMessage?: string
  searchable?: boolean
  searchPlaceholder?: string
  responsive?: 'cards' | 'scroll'
  className?: string
}

function getAriaSort(direction: false | 'asc' | 'desc'): 'none' | 'ascending' | 'descending' {
  if (direction === 'asc') {
    return 'ascending'
  }
  if (direction === 'desc') {
    return 'descending'
  }
  return 'none'
}

export function DataTable<TData extends RowData>({
  caption,
  data,
  columns,
  masked = false,
  loading = false,
  error = null,
  emptyMessage = 'No rows to display.',
  searchable = false,
  searchPlaceholder = 'Filter rows…',
  responsive = 'cards',
  className,
}: DataTableProps<TData>) {
  const [sorting, setSorting] = React.useState<SortingState>([])
  const [globalFilter, setGlobalFilter] = React.useState('')

  const mutableData = React.useMemo(() => [...data], [data])

  const table = useTable({
    features: DATA_TABLE_FEATURES,
    data: mutableData,
    columns,
    state: {
      sorting,
      globalFilter,
    },
    onSortingChange: setSorting,
    onGlobalFilterChange: setGlobalFilter,
    globalFilterFn: (row, _columnId, filterValue) => {
      const needle = String(filterValue ?? '').trim().toLowerCase()
      if (!needle) {
        return true
      }
      return row.getVisibleCells().some((cell) => {
        const meta = cell.column.columnDef.meta as DataTableColumnMeta | undefined
        if (masked && Boolean(meta?.sensitive)) {
          return false
        }
        const val = cell.getValue()
        return val !== null && val !== undefined && String(val).toLowerCase().includes(needle)
      })
    },
  })

  if (error) {
    return <Alert variant="danger">{error}</Alert>
  }

  const rows = table.getRowModel().rows
  const visibleColumnCount = Math.max(table.getVisibleLeafColumns().length, 1)

  return (
    <div className={cn('flex flex-col gap-3', className)}>
      {searchable && (
        <div className="max-w-xs">
          <Input
            type="search"
            aria-label={searchPlaceholder}
            placeholder={searchPlaceholder}
            value={globalFilter}
            onChange={(event) => setGlobalFilter(event.target.value)}
          />
        </div>
      )}
      <div className="mf-table-wrap">
        <table className="mf-table" data-responsive={responsive}>
          <caption className="sr-only">{caption}</caption>
          <thead>
            {table.getHeaderGroups().map((headerGroup) => (
              <tr key={headerGroup.id}>
                {headerGroup.headers.map((header) => {
                  const meta = header.column.columnDef.meta as DataTableColumnMeta | undefined
                  const canSort = header.column.getCanSort()
                  const sortState = header.column.getIsSorted()
                  return (
                    <th
                      key={header.id}
                      scope="col"
                      data-align={meta?.align ?? 'left'}
                      aria-sort={canSort ? getAriaSort(sortState) : undefined}
                    >
                      {header.isPlaceholder ? null : canSort ? (
                        <button
                          type="button"
                          onClick={header.column.getToggleSortingHandler()}
                          className="inline-flex cursor-pointer items-center gap-1 bg-transparent p-0 font-bold uppercase tracking-wider text-inherit"
                        >
                          {flexRender(header.column.columnDef.header, header.getContext())}
                          {sortState === 'asc' ? (
                            <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                          ) : sortState === 'desc' ? (
                            <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                          ) : (
                            <ArrowUpDown className="h-3.5 w-3.5 opacity-60" aria-hidden="true" />
                          )}
                        </button>
                      ) : (
                        flexRender(header.column.columnDef.header, header.getContext())
                      )}
                    </th>
                  )
                })}
              </tr>
            ))}
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={visibleColumnCount} className="text-center text-muted">
                  Loading data…
                </td>
              </tr>
            ) : rows.length === 0 ? (
              <tr>
                <td colSpan={visibleColumnCount} className="text-center text-muted">
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              rows.map((row) => (
                <tr key={row.id}>
                  {row.getVisibleCells().map((cell) => {
                    const meta = cell.column.columnDef.meta as DataTableColumnMeta | undefined
                    const headerLabel =
                      meta?.label ??
                      (typeof cell.column.columnDef.header === 'string'
                        ? cell.column.columnDef.header
                        : cell.column.id)
                    const isMaskedCell = masked && Boolean(meta?.sensitive)
                    return (
                      <td
                        key={cell.id}
                        data-label={headerLabel}
                        data-align={meta?.align ?? 'left'}
                      >
                        {isMaskedCell ? (
                          <span aria-label="Hidden value">{PRIVACY_MASK_TOKEN}</span>
                        ) : (
                          flexRender(cell.column.columnDef.cell, cell.getContext())
                        )}
                      </td>
                    )
                  })}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
