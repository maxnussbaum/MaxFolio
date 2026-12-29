import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Alert, Badge, Button, Input, NativeSelect } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import { MaintenancePanel } from './MaintenancePanel'
import { SimulatorPanel } from './SimulatorPanel'
import {
  getGetHealthDigestQueryKey,
  getGetLocalDiagnosticsQueryKey,
  getListIncidentsQueryKey,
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
  const [viewMode, setViewMode] = useState<'health' | 'maintenance'>('health')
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
    <section className="flex flex-col gap-5 py-6" aria-label="Operations diagnostics">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-col gap-1">
          <span className="mf-eyebrow">Operations &amp; Safety</span>
          <h1 className="m-0 text-3xl font-bold tracking-tight text-ink">
            Local diagnostics
          </h1>
        </div>
        <label className="flex flex-col gap-1 text-xs font-medium text-muted">
          Environment
          <NativeSelect
            aria-label="Operations environment"
            value={environment}
            onChange={(event) => setEnvironment(event.target.value as Environment)}
          >
            {ENVIRONMENTS.map((env) => (
              <option key={env} value={env}>
                {env}
              </option>
            ))}
          </NativeSelect>
        </label>
      </div>

      <div className="flex flex-wrap gap-2" role="tablist" aria-label="Operations view">
        <Button
          size="sm"
          variant={viewMode === 'health' ? 'default' : 'secondary'}
          role="tab"
          aria-selected={viewMode === 'health'}
          onClick={() => setViewMode('health')}
        >
          Health &amp; Incidents
        </Button>
        <Button
          size="sm"
          variant={viewMode === 'maintenance' ? 'default' : 'secondary'}
          role="tab"
          aria-selected={viewMode === 'maintenance'}
          onClick={() => setViewMode('maintenance')}
        >
          Maintenance &amp; Recovery
        </Button>
      </div>

      {viewMode === 'maintenance' ? (
        <MaintenancePanel environment={environment} />
      ) : (
        <>
          {actionError && <Alert variant="danger">{actionError}</Alert>}
          {(diagFailed || incidentsFailed) && (
            <Alert variant="danger">
              Diagnostics data unavailable — emergency stop state cannot be confirmed.
            </Alert>
          )}
          {actionMessage && <Alert variant="success">{actionMessage}</Alert>}

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <WidgetCard title="Emergency stop" badge={environment}>
          <p className="m-0 text-sm text-muted">
            Status: <strong className="text-ink">{stopStatusLabel}</strong>
          </p>
          <div className="flex flex-wrap gap-1.5">
            {(diag?.emergency_stops ?? []).map((stop) => (
              <Badge key={stop.scope} variant={stop.active ? 'danger' : 'outline'}>
                {stop.scope}: {stop.active ? 'STOPPED' : 'clear'}
              </Badge>
            ))}
          </div>
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            Scope
            <NativeSelect
              aria-label="Stop scope"
              value={stopScope}
              onChange={(event) => setStopScope(event.target.value as StopScope)}
            >
              {STOP_SCOPES.map((scope) => (
                <option key={scope} value={scope}>
                  {scope}
                </option>
              ))}
            </NativeSelect>
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            Stop reason
            <Input
              type="text"
              value={stopReason}
              placeholder="Reason for stop"
              onChange={(event) => setStopReason(event.target.value)}
            />
          </label>
          <Button variant="danger" onClick={handleTriggerStop}>
            Trigger emergency stop
          </Button>

          <hr className="w-full border-0 border-t border-line" />
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            <span>
              Confirmation phrase (<code>RESUME {stopScope.toUpperCase()}</code>)
            </span>
            <Input
              type="text"
              value={resumePhrase}
              placeholder={`RESUME ${stopScope.toUpperCase()}`}
              onChange={(event) => setResumePhrase(event.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            Resume reason
            <Input
              type="text"
              value={resumeReason}
              placeholder="Reason to clear latch"
              onChange={(event) => setResumeReason(event.target.value)}
            />
          </label>
          <Button variant="outline" onClick={handleResumeStop}>
            Resume scope
          </Button>
        </WidgetCard>

        <WidgetCard title="Health & privacy checks">
          {diagnosticsQuery.isPending && (
            <p className="m-0 text-sm text-muted">Loading diagnostics…</p>
          )}
          {diag && (
            <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
              <dt className="text-muted">Core readiness</dt>
              <dd className="m-0 font-semibold text-ink">
                {diag.layered_health.core_readiness ? 'Ready' : 'Degraded'}
              </dd>
              <dt className="text-muted">Telemetry mode</dt>
              <dd className="m-0 font-semibold text-ink">{diag.privacy_check.telemetry_mode}</dd>
              <dt className="text-muted">Replay enabled</dt>
              <dd className="m-0 font-semibold text-ink">
                {diag.privacy_check.replay_enabled ? 'Yes' : 'No'}
              </dd>
              <dt className="text-muted">Financial fields blocked</dt>
              <dd className="m-0 font-semibold text-ink">
                {diag.privacy_check.financial_fields_blocked ? 'Yes' : 'No'}
              </dd>
              <dt className="text-muted">Allowlisted keys</dt>
              <dd className="m-0 font-semibold text-ink">
                {diag.privacy_check.allowlisted_key_count}
              </dd>
              <dt className="text-muted">Migration head</dt>
              <dd className="m-0 font-semibold text-ink">
                {diag.schema_versions.migration_head ?? 'unknown'}
              </dd>
            </dl>
          )}
          <h3 className="m-0 text-sm font-semibold text-ink">Heartbeats</h3>
          {diag && diag.heartbeats.length === 0 && (
            <p className="m-0 text-sm text-muted">No heartbeats recorded yet.</p>
          )}
          <ul className="m-0 flex list-none flex-col gap-2 p-0 text-sm">
            {(diag?.heartbeats ?? []).map((hb) => (
              <li
                key={`${hb.environment}:${hb.service_name}`}
                className="flex items-center justify-between gap-2"
              >
                <span>{hb.service_name}</span>
                <Badge variant={hb.overdue ? 'danger' : 'accent'}>
                  {hb.overdue ? 'OVERDUE' : 'healthy'}
                </Badge>
              </li>
            ))}
          </ul>
          {digest && (
            <div className="border-t border-line pt-2 text-sm">
              <h3 className="m-0 text-sm font-semibold text-ink">
                Digest ({digest.template_name})
              </h3>
              <p className="m-0 text-muted">
                Open incidents: {digest.open_incident_count} · Overdue heartbeats:{' '}
                {digest.overdue_heartbeat_count}
              </p>
            </div>
          )}
        </WidgetCard>

        <WidgetCard title={`Open incidents (${incidents.length})`} className="lg:col-span-2">
          {incidents.length === 0 && (
            <p className="m-0 text-sm text-muted">No open incidents for {environment}.</p>
          )}
          <ul className="m-0 flex list-none flex-col gap-3 p-0">
            {incidents.map((inc) => (
              <li
                key={inc.incident_id}
                className="flex flex-wrap items-start justify-between gap-3 border-t border-line pt-3 first:border-t-0 first:pt-0"
              >
                <div className="flex flex-col gap-1">
                  <strong className="text-sm text-ink">
                    [{inc.severity.toUpperCase()}] {inc.component} / {inc.error_code} (x
                    {inc.occurrence_count})
                  </strong>
                  <p className="m-0 text-sm text-muted">{inc.sanitized_message}</p>
                  <span className="text-xs text-muted">
                    Hint: {inc.actionable_hint} · Deep link: {inc.deep_link}
                  </span>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleResolveIncident(inc.incident_id)}
                >
                  Resolve
                </Button>
              </li>
            ))}
          </ul>
        </WidgetCard>
        </div>
        <div className="mt-4">
          <SimulatorPanel />
        </div>
        </>
      )}
    </section>
  )
}
