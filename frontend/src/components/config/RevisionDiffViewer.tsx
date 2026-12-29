import * as React from 'react'
import type { ColumnDef } from '@tanstack/react-table'
import {
  computeConfigDiff,
  summarizeConfigDiff,
  type ConfigDiffEntry,
} from '../../domain/configDiff'
import type { ConfigSchemaDescriptor, ConfigValues } from '../../domain/configSchema'
import { Alert, Badge, DataTable, Switch } from '../ui'

export interface RevisionDiffViewerProps {
  schema: ConfigSchemaDescriptor
  baseline: ConfigValues
  draft: ConfigValues
  masked?: boolean
}

export function RevisionDiffViewer({
  schema,
  baseline,
  draft,
  masked = false,
}: RevisionDiffViewerProps) {
  const [onlyChanged, setOnlyChanged] = React.useState(false)

  const entries = React.useMemo(
    () => computeConfigDiff(schema, baseline, draft),
    [schema, baseline, draft],
  )
  const summary = React.useMemo(() => summarizeConfigDiff(entries), [entries])
  const visible = React.useMemo(
    () => (onlyChanged ? entries.filter((e) => e.kind !== 'unchanged') : entries),
    [entries, onlyChanged],
  )

  const columns = React.useMemo<ColumnDef<ConfigDiffEntry, unknown>[]>(
    () => [
      {
        accessorKey: 'label',
        header: 'Field',
        meta: { label: 'Field' },
      },
      {
        accessorKey: 'kind',
        header: 'Status',
        meta: { label: 'Status' },
        cell: ({ row }) => {
          const kind = row.original.kind
          const variant =
            kind === 'changed'
              ? 'warning'
              : kind === 'added'
                ? 'accent'
                : kind === 'removed'
                  ? 'danger'
                  : 'outline'
          return <Badge variant={variant}>{kind}</Badge>
        },
      },
      {
        accessorKey: 'formattedBefore',
        header: 'Baseline',
        meta: { label: 'Baseline', sensitive: true },
        cell: ({ row }) => (
          <span className="font-mono text-xs text-muted">{row.original.formattedBefore}</span>
        ),
      },
      {
        accessorKey: 'formattedAfter',
        header: 'Draft',
        meta: { label: 'Draft', sensitive: true },
        cell: ({ row }) => (
          <span className="font-mono text-xs font-medium text-ink">
            {row.original.formattedAfter}
          </span>
        ),
      },
    ],
    [],
  )

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
          <Badge variant={summary.isDirty ? 'warning' : 'accent'}>
            {summary.isDirty
              ? `${summary.changedCount + summary.addedCount + summary.removedCount} pending change(s)`
              : 'Matches baseline'}
          </Badge>
          <span>
            {summary.changedCount} changed · {summary.addedCount} added · {summary.removedCount}{' '}
            removed
          </span>
        </div>
        <label className="inline-flex items-center gap-2 text-xs text-muted">
          <Switch
            aria-label="Show only changed fields"
            checked={onlyChanged}
            onCheckedChange={setOnlyChanged}
          />
          <span>Changed only</span>
        </label>
      </div>

      {onlyChanged && visible.length === 0 ? (
        <Alert variant="info">No fields differ from the baseline revision.</Alert>
      ) : (
        <DataTable
          caption="Configuration revision diff comparing baseline values to the current draft"
          data={visible}
          columns={columns}
          masked={masked}
          responsive="cards"
        />
      )}
    </div>
  )
}
