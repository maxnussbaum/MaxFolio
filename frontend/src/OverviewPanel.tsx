import * as React from 'react'
import type { ColumnDef } from '@tanstack/react-table'
import { SYNTHETIC_HOLDINGS_FIXTURES, SYNTHETIC_SUMMARY, type SyntheticHoldingRow } from './domain/fixtures'
import { formatCurrency, formatDate, formatPercent } from './domain/format'
import { usePreferences } from './components/PreferencesProvider'
import { PrivacyValue } from './components/PrivacyValue'
import { ConfigShowcaseCard } from './components/config/ConfigShowcaseCard'
import { WorkspaceShowcaseCard } from './components/charts'
import { WidgetCard } from './components/WidgetCard'
import { Alert, Badge, Button, DataTable } from './components/ui'

export function OverviewPanel() {
  const { prefs, exportJson, resetPreferences } = usePreferences()
  const [exportedPreview, setExportedPreview] = React.useState<string | null>(null)

  const columns = React.useMemo<ColumnDef<SyntheticHoldingRow, unknown>[]>(
    () => [
      {
        accessorKey: 'symbol',
        header: 'Symbol',
        meta: { label: 'Symbol' },
      },
      {
        accessorKey: 'name',
        header: 'Instrument',
        meta: { label: 'Instrument' },
      },
      {
        accessorKey: 'assetClass',
        header: 'Asset Class',
        meta: { label: 'Asset Class' },
      },
      {
        accessorKey: 'weight',
        header: 'Weight',
        meta: { align: 'right', label: 'Weight' },
        cell: ({ row }) => formatPercent(row.original.weight, { locale: prefs.locale, digits: 1 }),
      },
      {
        accessorKey: 'marketValue',
        header: 'Market Value',
        meta: { align: 'right', sensitive: true, label: 'Market Value' },
        cell: ({ row }) =>
          formatCurrency(row.original.marketValue, {
            locale: prefs.locale,
            masked: prefs.privacyMask,
          }),
      },
      {
        accessorKey: 'dailyChange',
        header: '1D Change',
        meta: { align: 'right', label: '1D Change' },
        cell: ({ row }) =>
          formatPercent(row.original.dailyChange, {
            locale: prefs.locale,
            digits: 2,
          }),
      },
      {
        accessorKey: 'status',
        header: 'Data Status',
        meta: { label: 'Data Status' },
        cell: ({ row }) => {
          const status = row.original.status
          const variant =
            status === 'unknown' ? 'danger' : status === 'delayed' ? 'warning' : 'accent'
          return <Badge variant={variant}>{status}</Badge>
        },
      },
      {
        accessorKey: 'asOfDate',
        header: 'As Of',
        meta: { label: 'As Of' },
        cell: ({ row }) => formatDate(row.original.asOfDate, { locale: prefs.locale }),
      },
    ],
    [prefs.locale, prefs.privacyMask],
  )

  return (
    <section className="flex flex-col gap-5 py-6" aria-label="Workspace overview">
      <div className="flex flex-col gap-2">
        <span className="mf-eyebrow">Development foundation · M05a</span>
        <h1 className="m-0 text-3xl font-bold tracking-tight text-ink sm:text-4xl">
          Workspace ready for development
        </h1>
        <p className="m-0 max-w-2xl text-sm leading-relaxed text-muted">
          Shared accessible component primitives, theme tokens, privacy masking, and responsive
          tables exercised with synthetic fixtures. No brokerage connection or live financial data.
        </p>
      </div>

      <Alert variant="info">
        Displayed values come from deterministic synthetic fixture{' '}
        <strong>{SYNTHETIC_SUMMARY.fixtureVersion}</strong> as of{' '}
        {formatDate(SYNTHETIC_SUMMARY.asOfDate, { locale: prefs.locale })}.
      </Alert>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <WidgetCard
          title="Synthetic Portfolio Value"
          description="Fixture balance exercising privacy masking"
          badge="Synthetic"
          badgeVariant="accent"
          infoHint="Masked automatically when Privacy Mask is enabled; raw text is never rendered while masked."
          details={
            <span>
              As of {formatDate(SYNTHETIC_SUMMARY.asOfDate, { locale: prefs.locale })} · Locale{' '}
              {prefs.locale}
            </span>
          }
        >
          <div className="text-2xl font-bold tabular-nums text-ink">
            <PrivacyValue>
              {formatCurrency(SYNTHETIC_SUMMARY.totalValue, {
                locale: prefs.locale,
                masked: prefs.privacyMask,
              })}
            </PrivacyValue>
          </div>
        </WidgetCard>

        <WidgetCard
          title="Daily Change (Synthetic)"
          description="Sample return formatted via Intl.NumberFormat"
          badge="Fixture"
          infoHint="Uses explicit US English formatting defaults ready for localization."
        >
          <div className="text-2xl font-bold tabular-nums text-ink">
            {formatPercent(SYNTHETIC_SUMMARY.dailyChange, { locale: prefs.locale })}
          </div>
        </WidgetCard>

        <WidgetCard
          title="Target Drift"
          description="Simulated allocation drift example"
          badge={prefs.density}
          infoHint="Switch density between consumer and professional modes in the header or command palette."
          details={
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => setExportedPreview(exportJson())}
              >
                Preview preferences JSON
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  resetPreferences()
                  setExportedPreview(null)
                }}
              >
                Reset preferences
              </Button>
              {exportedPreview && (
                <pre className="mt-2 w-full overflow-x-auto rounded-md border border-line bg-bg p-2 text-xs text-ink">
                  {exportedPreview}
                </pre>
              )}
            </div>
          }
        >
          <div className="text-2xl font-bold tabular-nums text-ink">
            {formatPercent(SYNTHETIC_SUMMARY.driftPercent, { locale: prefs.locale })}
          </div>
        </WidgetCard>
      </div>

      <WidgetCard
        title="Synthetic Holdings Table"
        description="Sortable, filterable, privacy-mask-aware responsive table (stacks to cards below 680px)."
        badge="Demo fixture"
      >
        <DataTable
          caption="Synthetic holdings fixture demonstrating sorting, filtering, privacy masking, and responsive cards"
          data={SYNTHETIC_HOLDINGS_FIXTURES}
          columns={columns}
          masked={prefs.privacyMask}
          searchable
          searchPlaceholder="Filter synthetic holdings…"
          responsive="cards"
        />
      </WidgetCard>

      <ConfigShowcaseCard />

      <WorkspaceShowcaseCard />
    </section>
  )
}
