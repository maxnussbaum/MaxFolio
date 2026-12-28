import { useState } from 'react'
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
    <section className="markets-panel" aria-label="Market data coverage and quality">
      <small>Data quality &amp; provenance (M07b / M07c)</small>
      <h1>Markets, holdings &amp; macro vintages</h1>
      <p>
        Read-only view of bitemporal price coverage, nested holdings look-through with
        explicit unknown exposure, macro series vintages, conflicts, quarantine, and
        retention policies.
      </p>
      {hasQueryError && (
        <p role="alert">
          Unable to load one or more market data endpoints. Check API connectivity and retry.
        </p>
      )}

      <div className="ops-controls" style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
        <label>
          Instrument{' '}
          <select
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
          </select>
        </label>
        <label>
          Start{' '}
          <input
            aria-label="Start date"
            type="text"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
          />
        </label>
        <label>
          End{' '}
          <input
            aria-label="End date"
            type="text"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
          />
        </label>
        <label>
          As-of known time (RFC3339){' '}
          <input
            aria-label="As-of known time"
            type="text"
            placeholder="2024-06-01T00:00:00Z"
            value={asOfKnownAt}
            onChange={(e) => setAsOfKnownAt(e.target.value)}
          />
        </label>
      </div>

      <h2>Coverage summary</h2>
      {coverage ? (
        <div>
          <p>
            Completeness: <strong>{(coverage.completeness_ratio * 100).toFixed(1)}%</strong>{' '}
            ({coverage.observed_sessions} / {coverage.expected_open_sessions} sessions) ·{' '}
            Synthetic bars: <strong>{coverage.synthetic_bar_count}</strong> ·{' '}
            Proxy sessions: <strong>{coverage.proxy_session_count}</strong> ·{' '}
            Conflicts: <strong>{coverage.unresolved_conflict_count}</strong> ·{' '}
            Quarantined: <strong>{coverage.quarantined_record_count}</strong>
          </p>
          <h3>Classified gaps ({coverage.gaps.length})</h3>
          {coverage.gaps.length === 0 ? (
            <p>No gaps recorded in window.</p>
          ) : (
            <ul>
              {coverage.gaps.map((g) => (
                <li key={`${g.date}-${g.gap_kind}`}>
                  <code>{g.date}</code> — <span>{g.gap_kind}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : (
        <p>No coverage report loaded for {selectedInstrument}.</p>
      )}

      <h2>Holdings look-through &amp; unknown exposure</h2>
      {lookThroughErrorDetail ? (
        <p role="alert">Look-through rejected: {lookThroughErrorDetail}</p>
      ) : lookThrough ? (
        <div>
          <p>
            Disclosed: <strong>{lookThrough.disclosed_weight_str}</strong> ·{' '}
            Unknown exposure: <strong>{lookThrough.unknown_exposure_str}</strong> ·{' '}
            Total: <strong>{lookThrough.total_weight_str}</strong> ·{' '}
            Max depth reached: <strong>{lookThrough.max_depth_reached}</strong>
          </p>
          {lookThrough.leaf_exposures.length === 0 ? (
            <p>No disclosed leaf holdings for {selectedInstrument}.</p>
          ) : (
            <ul>
              {lookThrough.leaf_exposures.map((leaf) => (
                <li key={leaf.instrument_id}>
                  <code>{leaf.instrument_id}</code> — <strong>{leaf.weight_str}</strong>{' '}
                  ({leaf.source_paths.map((p) => p.join(' -> ')).join('; ')})
                </li>
              ))}
            </ul>
          )}
          {lookThrough.undisclosed_nodes.length > 0 && (
            <>
              <h3>Undisclosed nodes ({lookThrough.undisclosed_nodes.length})</h3>
              <ul>
                {lookThrough.undisclosed_nodes.map((node, idx) => (
                  <li key={`${node.instrument_id}-${idx}`}>
                    <code>{node.instrument_id}</code> — <strong>{node.weight_str}</strong>{' '}
                    ({node.reason})
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      ) : (
        <p>No holdings look-through loaded for {selectedInstrument}.</p>
      )}

      <h2>Macro series &amp; vintages</h2>
      <div className="ops-controls" style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
        <label>
          Macro series{' '}
          <select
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
          </select>
        </label>
        <label>
          Vintage mode{' '}
          <select
            aria-label="Vintage mode"
            value={vintageMode}
            onChange={(e) => setVintageMode(e.target.value as VintageMode)}
          >
            <option value="latest_as_of">latest_as_of</option>
            <option value="first_release">first_release</option>
            <option value="full_history">full_history</option>
          </select>
        </label>
      </div>
      {macroVintages.length === 0 ? (
        <p>No macro observations loaded for selected series.</p>
      ) : (
        <ul>
          {macroVintages.map((v) => (
            <li key={v.observation_id}>
              <code>{v.observation_period}</code> — <strong>{v.value_str}</strong>{' '}
              <span>[{v.release_kind}]</span> rev {v.revision_number} · first:{' '}
              {v.first_release_value_str} · delta: {v.delta_from_first_release_str} · known:{' '}
              <code>{v.known_at}</code>
            </li>
          ))}
        </ul>
      )}

      <h2>Conflicting observations ({conflicts.length})</h2>
      {conflicts.length === 0 ? (
        <p>No price conflicts recorded.</p>
      ) : (
        <ul>
          {conflicts.map((c) => (
            <li key={c.conflict_id}>
              <code>{c.session_date}</code> ({c.venue_mic}) — {c.resolution_status} (
              {c.diff_json.map((d) => `${d.field}: ${d.existing} vs ${d.candidate}`).join(', ')})
            </li>
          ))}
        </ul>
      )}

      <h2>Quarantined payloads ({quarantine.length})</h2>
      {quarantine.length === 0 ? (
        <p>No quarantined schema records.</p>
      ) : (
        <ul>
          {quarantine.map((q) => (
            <li key={q.quarantine_id}>
              <code>{q.reason_code}</code> ({q.provider_id}, v{q.schema_version}): {q.detail}
            </li>
          ))}
        </ul>
      )}

      <h2>Retention &amp; export policies ({policies.length})</h2>
      {policies.length === 0 ? (
        <p>No explicit retention policies registered.</p>
      ) : (
        <ul>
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
    </section>
  )
}
