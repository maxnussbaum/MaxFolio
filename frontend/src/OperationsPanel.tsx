import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import {
  getGetLocalDiagnosticsQueryKey,
  getListIncidentsQueryKey,
  getGetHealthDigestQueryKey,
  useGetHealthDigest,
  useGetLocalDiagnostics,
  useListIncidents,
  useResolveIncident,
  useResumeEmergencyStop,
  useTriggerEmergencyStop,
} from './generated/api'

type StopScope = 'global' | 'research' | 'simulated' | 'shadow' | 'live'
type Environment = 'research' | 'simulated' | 'shadow' | 'live'

const ENVIRONMENTS: readonly Environment[] = ['simulated', 'research', 'shadow', 'live']
const STOP_SCOPES: readonly StopScope[] = ['global', 'simulated', 'research', 'shadow', 'live']

export function OperationsPanel() {
  const queryClient = useQueryClient()
  const [environment, setEnvironment] = useState<Environment>('simulated')
  const [stopScope, setStopScope] = useState<StopScope>('simulated')
  const [stopReason, setStopReason] = useState('')
  const [resumePhrase, setResumePhrase] = useState('')
  const [resumeReason, setResumeReason] = useState('')
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionMessage, setActionMessage] = useState<string | null>(null)

  const diagnosticsQuery = useGetLocalDiagnostics({ environment }, { query: { retry: 1 } })
  const incidentsQuery = useListIncidents({ environment, status: 'open' }, { query: { retry: 1 } })
  const digestQuery = useGetHealthDigest(
    { environment, template_name: 'daily_health' },
    { query: { retry: 1 } },
  )

  const triggerStop = useTriggerEmergencyStop()
  const resumeStop = useResumeEmergencyStop()
  const resolveIncident = useResolveIncident()

  const invalidateAll = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: getGetLocalDiagnosticsQueryKey({ environment }) }),
      queryClient.invalidateQueries({
        queryKey: getListIncidentsQueryKey({ environment, status: 'open' }),
      }),
      queryClient.invalidateQueries({
        queryKey: getGetHealthDigestQueryKey({ environment, template_name: 'daily_health' }),
      }),
    ])
  }

  const handleTriggerStop = async () => {
    setActionError(null)
    setActionMessage(null)
    const reason = stopReason.trim() || 'Operator triggered emergency stop'
    try {
      const resp = await triggerStop.mutateAsync({
        data: { scope: stopScope, reason, actor: 'operator' },
      })
      if (resp.status !== 200) {
        setActionError('Failed to trigger emergency stop')
        return
      }
      setStopReason('')
      setActionMessage(`Emergency stop latched for ${stopScope}.`)
      await invalidateAll()
    } catch {
      setActionError('Failed to trigger emergency stop')
    }
  }

  const handleResumeStop = async () => {
    setActionError(null)
    setActionMessage(null)
    const expected = `RESUME ${stopScope.toUpperCase()}`
    if (resumePhrase.trim() !== expected) {
      setActionError(`Type exact confirmation phrase: ${expected}`)
      return
    }
    if (!resumeReason.trim()) {
      setActionError('Provide a reason to resume.')
      return
    }
    try {
      const resp = await resumeStop.mutateAsync({
        data: {
          scope: stopScope,
          reason: resumeReason.trim(),
          confirmation_phrase: resumePhrase.trim(),
          actor: 'operator',
        },
      })
      if (resp.status !== 200) {
        setActionError('Resume denied by server.')
        return
      }
      setResumePhrase('')
      setResumeReason('')
      setActionMessage(`Emergency stop cleared for ${stopScope}.`)
      await invalidateAll()
    } catch {
      setActionError('Resume denied by server.')
    }
  }

  const handleResolveIncident = async (incidentId: string) => {
    setActionError(null)
    setActionMessage(null)
    try {
      const resp = await resolveIncident.mutateAsync({
        incidentId,
        data: { reason: 'Resolved from Operations dashboard' },
      })
      if (resp.status !== 200) {
        setActionError('Failed to resolve incident')
        return
      }
      setActionMessage(`Resolved incident ${incidentId}.`)
      await invalidateAll()
    } catch {
      setActionError('Failed to resolve incident')
    }
  }

  const diag = diagnosticsQuery.data?.status === 200 ? diagnosticsQuery.data.data : null
  const diagFailed =
    diagnosticsQuery.isError || (diagnosticsQuery.data !== undefined && diagnosticsQuery.data.status !== 200)
  const incidentsFailed =
    incidentsQuery.isError || (incidentsQuery.data !== undefined && incidentsQuery.data.status !== 200)
  const incidents = incidentsQuery.data?.status === 200 ? incidentsQuery.data.data : []
  const digest = digestQuery.data?.status === 200 ? digestQuery.data.data : null
  const stopStatusLabel = diagFailed
    ? 'Unknown (diagnostics unavailable)'
    : diag === null
      ? 'Loading…'
      : diag.emergency_stop_active
        ? 'LATCHED (STOPPED)'
        : 'Clear'

  return (
    <section className="ops-panel" aria-label="Operations diagnostics">
      <div className="ops-header">
        <div>
          <small>Operations &amp; Safety</small>
          <h1>Local diagnostics</h1>
        </div>
        <label className="ops-env-label">
          Environment
          <select
            aria-label="Operations environment"
            value={environment}
            onChange={(event) => setEnvironment(event.target.value as Environment)}
          >
            {ENVIRONMENTS.map((env) => (
              <option key={env} value={env}>
                {env}
              </option>
            ))}
          </select>
        </label>
      </div>

      {actionError && (
        <p className="ops-banner ops-error" role="alert">
          {actionError}
        </p>
      )}
      {(diagFailed || incidentsFailed) && (
        <p className="ops-banner ops-error" role="alert">
          Diagnostics data unavailable — emergency stop state cannot be confirmed.
        </p>
      )}
      {actionMessage && (
        <p className="ops-banner ops-ok" role="status">
          {actionMessage}
        </p>
      )}

      <div className="ops-grid">
        <article className="ops-card">
          <h2>Emergency stop</h2>
          <p>
            Status: <strong>{stopStatusLabel}</strong>
          </p>
          <div className="ops-badges">
            {(diag?.emergency_stops ?? []).map((stop) => (
              <span
                key={stop.scope}
                className={stop.active ? 'ops-badge ops-badge-stop' : 'ops-badge'}
              >
                {stop.scope}: {stop.active ? 'STOPPED' : 'clear'}
              </span>
            ))}
          </div>
          <label>
            Scope
            <select
              aria-label="Stop scope"
              value={stopScope}
              onChange={(event) => setStopScope(event.target.value as StopScope)}
            >
              {STOP_SCOPES.map((scope) => (
                <option key={scope} value={scope}>
                  {scope}
                </option>
              ))}
            </select>
          </label>
          <label>
            Stop reason
            <input
              type="text"
              value={stopReason}
              placeholder="Reason for stop"
              onChange={(event) => setStopReason(event.target.value)}
            />
          </label>
          <button type="button" className="ops-btn ops-btn-danger" onClick={handleTriggerStop}>
            Trigger emergency stop
          </button>

          <hr />
          <label>
            Confirmation phrase (<code>RESUME {stopScope.toUpperCase()}</code>)
            <input
              type="text"
              value={resumePhrase}
              placeholder={`RESUME ${stopScope.toUpperCase()}`}
              onChange={(event) => setResumePhrase(event.target.value)}
            />
          </label>
          <label>
            Resume reason
            <input
              type="text"
              value={resumeReason}
              placeholder="Reason to clear latch"
              onChange={(event) => setResumeReason(event.target.value)}
            />
          </label>
          <button type="button" className="ops-btn" onClick={handleResumeStop}>
            Resume scope
          </button>
        </article>

        <article className="ops-card">
          <h2>Health &amp; privacy checks</h2>
          {diagnosticsQuery.isPending && <p>Loading diagnostics…</p>}
          {diag && (
            <dl className="ops-dl">
              <dt>Core readiness</dt>
              <dd>{diag.layered_health.core_readiness ? 'Ready' : 'Degraded'}</dd>
              <dt>Telemetry mode</dt>
              <dd>{diag.privacy_check.telemetry_mode}</dd>
              <dt>Replay enabled</dt>
              <dd>{diag.privacy_check.replay_enabled ? 'Yes' : 'No'}</dd>
              <dt>Financial fields blocked</dt>
              <dd>{diag.privacy_check.financial_fields_blocked ? 'Yes' : 'No'}</dd>
              <dt>Allowlisted keys</dt>
              <dd>{diag.privacy_check.allowlisted_key_count}</dd>
              <dt>Migration head</dt>
              <dd>{diag.schema_versions.migration_head ?? 'unknown'}</dd>
            </dl>
          )}
          <h3>Heartbeats</h3>
          {diag && diag.heartbeats.length === 0 && <p>No heartbeats recorded yet.</p>}
          <ul className="ops-list">
            {(diag?.heartbeats ?? []).map((hb) => (
              <li key={`${hb.environment}:${hb.service_name}`}>
                <span>{hb.service_name}</span>
                <strong>{hb.overdue ? 'OVERDUE' : 'healthy'}</strong>
              </li>
            ))}
          </ul>
          {digest && (
            <div className="ops-digest">
              <h3>Digest ({digest.template_name})</h3>
              <p>
                Open incidents: {digest.open_incident_count} · Overdue heartbeats:{' '}
                {digest.overdue_heartbeat_count}
              </p>
            </div>
          )}
        </article>

        <article className="ops-card ops-card-wide">
          <h2>Open incidents ({incidents.length})</h2>
          {incidents.length === 0 && <p>No open incidents for {environment}.</p>}
          <ul className="ops-list">
            {incidents.map((inc) => (
              <li key={inc.incident_id} className="ops-incident">
                <div>
                  <strong>
                    [{inc.severity.toUpperCase()}] {inc.component} / {inc.error_code} (x
                    {inc.occurrence_count})
                  </strong>
                  <p>{inc.sanitized_message}</p>
                  <small>
                    Hint: {inc.actionable_hint} · Deep link: {inc.deep_link}
                  </small>
                </div>
                <button
                  type="button"
                  className="ops-btn"
                  onClick={() => handleResolveIncident(inc.incident_id)}
                >
                  Resolve
                </button>
              </li>
            ))}
          </ul>
        </article>
      </div>
    </section>
  )
}
