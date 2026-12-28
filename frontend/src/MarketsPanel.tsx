import { useState } from 'react'
import { Alert, Badge, Input, NativeSelect } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import {
  useGetMacroVintages,
  useGetPriceCoverage,
  useListInstruments,
  useListMacroSeries,
  useListPriceConflicts,
  useListPriceQuarantine,
  useListPriceRetentionPolicies,
  useResolveHoldingsLookThrough,
} from './generated/api'

type VintageMode = 'latest_as_of' | 'first_release' | 'full_history'

export function MarketsPanel() {
  const [selectedInstrument, setSelectedInstrument] = useState<string>('inst_synth_eq')
  const [asOfKnownAt, setAsOfKnownAt] = useState<string>('')
  const [startDate, setStartDate] = useState<string>('2024-05-20')
  const [endDate, setEndDate] = useState<string>('2024-05-31')
  const [selectedSeries, setSelectedSeries] = useState<string>('')
  const [vintageMode, setVintageMode] = useState<VintageMode>('latest_as_of')

  const instrumentsQuery = useListInstruments(undefined, { query: { retry: 1 } })
  const coverageQuery = useGetPriceCoverage(
    selectedInstrument,
    {
      start_date: startDate,
      end_date: endDate,
      as_of_known_at: asOfKnownAt.trim() || null,
    },
    { query: { retry: 1, enabled: selectedInstrument.trim().length > 0 } },
  )
  const conflictsQuery = useListPriceConflicts(
    { instrument_id: selectedInstrument.trim() || null },
    { query: { retry: 1 } },
  )
  const quarantineQuery = useListPriceQuarantine({ query: { retry: 1 } })
  const policiesQuery = useListPriceRetentionPolicies(undefined, { query: { retry: 1 } })
  const lookThroughQuery = useResolveHoldingsLookThrough(
    selectedInstrument,
    { as_of_known_at: asOfKnownAt.trim() || null },
    { query: { retry: 0, enabled: selectedInstrument.trim().length > 0 } },
  )
  const macroSeriesQuery = useListMacroSeries(undefined, { query: { retry: 1 } })
  const macroSeries =
    macroSeriesQuery.data?.status === 200 ? macroSeriesQuery.data.data : []
  const activeSeriesId = selectedSeries || macroSeries[0]?.series_id || ''
  const macroVintagesQuery = useGetMacroVintages(
    activeSeriesId,
    {
      as_of_known_at: asOfKnownAt.trim() || null,
      mode: vintageMode,
    },
    { query: { retry: 1, enabled: activeSeriesId.length > 0 } },
  )

  const instruments =
    instrumentsQuery.data?.status === 200 ? instrumentsQuery.data.data : []
  const coverage =
    coverageQuery.data?.status === 200 ? coverageQuery.data.data : null
  const conflicts =
    conflictsQuery.data?.status === 200 ? conflictsQuery.data.data : []
  const quarantine =
    quarantineQuery.data?.status === 200 ? quarantineQuery.data.data : []
  const policies =
    policiesQuery.data?.status === 200 ? policiesQuery.data.data : []
  const lookThrough =
    lookThroughQuery.data?.status === 200 ? lookThroughQuery.data.data : null
  const lookThroughErrorDetail = (() => {
    if (!lookThroughQuery.data || lookThroughQuery.data.status < 400) {
      return null
    }
    const body: unknown = lookThroughQuery.data.data
    if (body && typeof body === 'object' && 'detail' in body) {
      return String(body.detail ?? 'Look-through validation failed')
    }
    return `Look-through request failed (HTTP ${lookThroughQuery.data.status})`
  })()
  const macroVintages =
    macroVintagesQuery.data?.status === 200 ? macroVintagesQuery.data.data : []

  const hasQueryError =
    instrumentsQuery.isError ||
    coverageQuery.isError ||
    conflictsQuery.isError ||
    quarantineQuery.isError ||
    policiesQuery.isError ||
    lookThroughQuery.isError ||
    macroSeriesQuery.isError ||
    macroVintagesQuery.isError ||
    (macroSeriesQuery.data !== undefined && macroSeriesQuery.data.status >= 400) ||
    (macroVintagesQuery.data !== undefined && macroVintagesQuery.data.status >= 400)

  return (
    <section
      className="flex flex-col gap-5 py-6"
      aria-label="Market data coverage and quality"
    >
      <div className="flex flex-col gap-2">
        <span className="mf-eyebrow">Data quality &amp; provenance (M07b / M07c)</span>
        <h1 className="m-0 text-3xl font-bold tracking-tight text-ink">
          Markets, holdings &amp; macro vintages
        </h1>
        <p className="m-0 max-w-2xl text-sm leading-relaxed text-muted">
          Read-only view of bitemporal price coverage, nested holdings look-through with
          explicit unknown exposure, macro series vintages, conflicts, quarantine, and
          retention policies.
        </p>
      </div>

      {hasQueryError && (
        <Alert variant="danger">
          Unable to load one or more market data endpoints. Check API connectivity and retry.
        </Alert>
      )}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <label className="flex flex-col gap-1 text-xs font-medium text-muted">
          Instrument
          <NativeSelect
            aria-label="Instrument"
            value={selectedInstrument}
            onChange={(e) => setSelectedInstrument(e.target.value)}
          >
            {instruments.length === 0 ? (
              <option value="inst_synth_eq">inst_synth_eq</option>
            ) : (
              instruments.map((inst) => (
                <option key={inst.instrument_id} value={inst.instrument_id}>
                  {inst.instrument_id} ({inst.primary_venue_mic})
                </option>
              ))
            )}
          </NativeSelect>
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-muted">
          Start
          <Input
            aria-label="Start date"
            type="text"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
          />
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-muted">
          End
          <Input
            aria-label="End date"
            type="text"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
          />
        </label>
        <label className="flex flex-col gap-1 text-xs font-medium text-muted">
          As-of known time (RFC3339)
          <Input
            aria-label="As-of known time"
            type="text"
            placeholder="2024-06-01T00:00:00Z"
            value={asOfKnownAt}
            onChange={(e) => setAsOfKnownAt(e.target.value)}
          />
        </label>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <WidgetCard title="Coverage summary" badge="Bitemporal">
          {coverage ? (
            <div className="flex flex-col gap-3 text-sm">
              <p className="m-0 text-muted">
                Completeness: <strong className="text-ink">{(coverage.completeness_ratio * 100).toFixed(1)}%</strong>{' '}
                ({coverage.observed_sessions} / {coverage.expected_open_sessions} sessions) ·{' '}
                Synthetic bars: <strong className="text-ink">{coverage.synthetic_bar_count}</strong> ·{' '}
                Proxy sessions: <strong className="text-ink">{coverage.proxy_session_count}</strong> ·{' '}
                Conflicts: <strong className="text-ink">{coverage.unresolved_conflict_count}</strong> ·{' '}
                Quarantined: <strong className="text-ink">{coverage.quarantined_record_count}</strong>
              </p>
              <h3 className="m-0 text-sm font-semibold text-ink">
                Classified gaps ({coverage.gaps.length})
              </h3>
              {coverage.gaps.length === 0 ? (
                <p className="m-0 text-muted">No gaps recorded in window.</p>
              ) : (
                <ul className="m-0 flex list-none flex-col gap-1.5 p-0">
                  {coverage.gaps.map((g) => (
                    <li key={`${g.date}-${g.gap_kind}`} className="flex items-center gap-2">
                      <code>{g.date}</code>
                      <Badge variant="outline">{g.gap_kind}</Badge>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ) : (
            <p className="m-0 text-sm text-muted">
              No coverage report loaded for {selectedInstrument}.
            </p>
          )}
        </WidgetCard>

        <WidgetCard title="Holdings look-through & unknown exposure" badge="Read-only">
          {lookThroughErrorDetail ? (
            <Alert variant="danger">Look-through rejected: {lookThroughErrorDetail}</Alert>
          ) : lookThrough ? (
            <div className="flex flex-col gap-3 text-sm">
              <p className="m-0 text-muted">
                Disclosed: <strong className="text-ink">{lookThrough.disclosed_weight_str}</strong> ·{' '}
                Unknown exposure: <strong className="text-ink">{lookThrough.unknown_exposure_str}</strong> ·{' '}
                Total: <strong className="text-ink">{lookThrough.total_weight_str}</strong> ·{' '}
                Max depth reached: <strong className="text-ink">{lookThrough.max_depth_reached}</strong>
              </p>
              {lookThrough.leaf_exposures.length === 0 ? (
                <p className="m-0 text-muted">
                  No disclosed leaf holdings for {selectedInstrument}.
                </p>
              ) : (
                <ul className="m-0 flex list-none flex-col gap-1.5 p-0">
                  {lookThrough.leaf_exposures.map((leaf) => (
                    <li key={leaf.instrument_id}>
                      <code>{leaf.instrument_id}</code> — <strong>{leaf.weight_str}</strong>{' '}
                      <span className="text-muted">
                        ({leaf.source_paths.map((p) => p.join(' -> ')).join('; ')})
                      </span>
                    </li>
                  ))}
                </ul>
              )}
              {lookThrough.undisclosed_nodes.length > 0 && (
                <>
                  <h3 className="m-0 text-sm font-semibold text-ink">
                    Undisclosed nodes ({lookThrough.undisclosed_nodes.length})
                  </h3>
                  <ul className="m-0 flex list-none flex-col gap-1.5 p-0">
                    {lookThrough.undisclosed_nodes.map((node, idx) => (
                      <li key={`${node.instrument_id}-${idx}`}>
                        <code>{node.instrument_id}</code> — <strong>{node.weight_str}</strong>{' '}
                        <span className="text-muted">({node.reason})</span>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          ) : (
            <p className="m-0 text-sm text-muted">
              No holdings look-through loaded for {selectedInstrument}.
            </p>
          )}
        </WidgetCard>
      </div>

      <WidgetCard title="Macro series & vintages" badge="Revision aware">
        <div className="flex flex-wrap gap-3">
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            Macro series
            <NativeSelect
              aria-label="Macro series"
              value={activeSeriesId}
              onChange={(e) => setSelectedSeries(e.target.value)}
            >
              {macroSeries.length === 0 ? (
                <option value="">No series registered</option>
              ) : (
                macroSeries.map((s) => (
                  <option key={s.series_id} value={s.series_id}>
                    {s.series_id} ({s.series_kind})
                  </option>
                ))
              )}
            </NativeSelect>
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            Vintage mode
            <NativeSelect
              aria-label="Vintage mode"
              value={vintageMode}
              onChange={(e) => setVintageMode(e.target.value as VintageMode)}
            >
              <option value="latest_as_of">latest_as_of</option>
              <option value="first_release">first_release</option>
              <option value="full_history">full_history</option>
            </NativeSelect>
          </label>
        </div>
        {macroVintages.length === 0 ? (
          <p className="m-0 text-sm text-muted">
            No macro observations loaded for selected series.
          </p>
        ) : (
          <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
            {macroVintages.map((v) => (
              <li key={v.observation_id}>
                <code>{v.observation_period}</code> — <strong>{v.value_str}</strong>{' '}
                <Badge variant="neutral">[{v.release_kind}]</Badge> rev {v.revision_number} · first:{' '}
                {v.first_release_value_str} · delta: {v.delta_from_first_release_str} · known:{' '}
                <code>{v.known_at}</code>
              </li>
            ))}
          </ul>
        )}
      </WidgetCard>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <WidgetCard title={`Conflicting observations (${conflicts.length})`}>
          {conflicts.length === 0 ? (
            <p className="m-0 text-sm text-muted">No price conflicts recorded.</p>
          ) : (
            <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
              {conflicts.map((c) => (
                <li key={c.conflict_id}>
                  <code>{c.session_date}</code> ({c.venue_mic}) — {c.resolution_status} (
                  {c.diff_json.map((d) => `${d.field}: ${d.existing} vs ${d.candidate}`).join(', ')})
                </li>
              ))}
            </ul>
          )}
        </WidgetCard>

        <WidgetCard title={`Quarantined payloads (${quarantine.length})`}>
          {quarantine.length === 0 ? (
            <p className="m-0 text-sm text-muted">No quarantined schema records.</p>
          ) : (
            <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
              {quarantine.map((q) => (
                <li key={q.quarantine_id}>
                  <code>{q.reason_code}</code> ({q.provider_id}, v{q.schema_version}): {q.detail}
                </li>
              ))}
            </ul>
          )}
        </WidgetCard>

        <WidgetCard title={`Retention & export policies (${policies.length})`}>
          {policies.length === 0 ? (
            <p className="m-0 text-sm text-muted">No explicit retention policies registered.</p>
          ) : (
            <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
              {policies.map((p) => (
                <li key={p.policy_id}>
                  <strong>{p.provider_id}</strong> — limit:{' '}
                  {p.retention_limit_days ?? 'unlimited'} days · export:{' '}
                  {p.export_allowed ? 'allowed' : 'denied'} · redistribute:{' '}
                  {p.redistribution_allowed ? 'allowed' : 'denied'}
                </li>
              ))}
            </ul>
          )}
        </WidgetCard>
      </div>
    </section>
  )
}
