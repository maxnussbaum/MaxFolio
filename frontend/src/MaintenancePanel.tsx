import { useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Alert, Badge, Button, Input, NativeSelect } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import {
  getGetRecoveryStatusQueryKey,
  getListBackupsQueryKey,
  getListDeploymentGatesQueryKey,
  getListRecoveryAuditEventsQueryKey,
  getListRestoreDrillsQueryKey,
  useApproveDeploymentGate,
  useCreateEncryptedBackup,
  useGetRecoveryStatus,
  useListBackups,
  useListDeploymentGates,
  useListRecoveryAuditEvents,
  useListRestoreDrills,
  useMarkDeploymentDrained,
  useReconcileRecoveryGate,
  useRunRestoreDrill,
  useUpsertBackupPolicy,
  useVerifyBackupManifest,
} from './generated/api'

type Environment = 'research' | 'simulated' | 'shadow' | 'live'
type CipherSuite = 'aes-256-gcm' | 'chacha20-poly1305'
type RpoTier = 'standard' | 'enhanced' | 'pitr'

export function MaintenancePanel({ environment }: { environment: Environment }) {
  const queryClient = useQueryClient()
  const [cipherSuite, setCipherSuite] = useState<CipherSuite>('aes-256-gcm')
  const [rpoTier, setRpoTier] = useState<RpoTier>('standard')
  const [walEnabled, setWalEnabled] = useState(false)
  const [reconcilePhrase, setReconcilePhrase] = useState('')
  const [reconcileReason, setReconcileReason] = useState('')
  const [deployPhrases, setDeployPhrases] = useState<Record<string, string>>({})
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [statusMsg, setStatusMsg] = useState<string | null>(null)

  const statusQuery = useGetRecoveryStatus({ environment }, { query: { retry: 1 } })
  const backupsQuery = useListBackups({ environment }, { query: { retry: 1 } })
  const drillsQuery = useListRestoreDrills({ environment }, { query: { retry: 1 } })
  const gatesQuery = useListDeploymentGates({ environment }, { query: { retry: 1 } })
  const auditQuery = useListRecoveryAuditEvents({ environment, limit: 20 }, { query: { retry: 1 } })

  const upsertPolicy = useUpsertBackupPolicy()
  const createBackup = useCreateEncryptedBackup()
  const verifyBackup = useVerifyBackupManifest()
  const runDrill = useRunRestoreDrill()
  const reconcileGate = useReconcileRecoveryGate()
  const drainGate = useMarkDeploymentDrained()
  const approveGate = useApproveDeploymentGate()

  const recoveryStatus = statusQuery.data?.status === 200 ? statusQuery.data.data : null

  useEffect(() => {
    const policy = recoveryStatus?.policy
    if (!policy) return
    setCipherSuite(policy.cipher_suite)
    setRpoTier(policy.rpo_tier)
    setWalEnabled(policy.wal_enabled)
  }, [recoveryStatus?.policy])

  const anyQueryError =
    statusQuery.isError ||
    backupsQuery.isError ||
    drillsQuery.isError ||
    gatesQuery.isError ||
    auditQuery.isError

  const refreshAll = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: getGetRecoveryStatusQueryKey({ environment }) }),
      queryClient.invalidateQueries({ queryKey: getListBackupsQueryKey({ environment }) }),
      queryClient.invalidateQueries({ queryKey: getListRestoreDrillsQueryKey({ environment }) }),
      queryClient.invalidateQueries({ queryKey: getListDeploymentGatesQueryKey({ environment }) }),
      queryClient.invalidateQueries({ queryKey: getListRecoveryAuditEventsQueryKey({ environment, limit: 20 }) }),
    ])
  }

  const backups = backupsQuery.data?.status === 200 ? backupsQuery.data.data : []
  const drills = drillsQuery.data?.status === 200 ? drillsQuery.data.data : []
  const deployGates = gatesQuery.data?.status === 200 ? gatesQuery.data.data : []
  const audits = auditQuery.data?.status === 200 ? auditQuery.data.data : []

  const latestDrill = drills[0] ?? null
  const expectedReactivate = `REACTIVATE ${environment.toUpperCase()}`

  const handleSavePolicy = async () => {
    setErrorMsg(null)
    setStatusMsg(null)
    try {
      const resp = await upsertPolicy.mutateAsync({
        data: {
          environment,
          cipher_suite: cipherSuite,
          chunk_size_bytes: recoveryStatus?.policy.chunk_size_bytes ?? 65536,
          retention_days: recoveryStatus?.policy.retention_days ?? 30,
          rpo_tier: rpoTier,
          wal_enabled: walEnabled,
          file_mounts: recoveryStatus?.policy.file_mounts ?? [],
          destinations: recoveryStatus?.policy.destinations ?? [
            { kind: 'local', name: 'local-primary', enabled: true },
            { kind: 'simulated_offsite', name: 'offsite-sim', enabled: true },
            { kind: 'simulated_gdrive', name: 'gdrive-opt', enabled: false },
          ],
        },
      })
      if (resp.status !== 200) {
        setErrorMsg('Failed to save backup policy.')
        return
      }
      setStatusMsg(`Saved backup policy (${cipherSuite}, ${rpoTier}).`)
      await refreshAll()
    } catch {
      setErrorMsg('Failed to save backup policy.')
    }
  }

  const handleCreateBackup = async () => {
    setErrorMsg(null)
    setStatusMsg(null)
    try {
      const resp = await createBackup.mutateAsync({
        data: { environment, schema_revision: '0018', source_host: 'local' },
      })
      if (resp.status !== 200) {
        setErrorMsg('Backup creation failed.')
        return
      }
      setStatusMsg(`Encrypted backup created: ${resp.data.backup_id}`)
      await refreshAll()
    } catch {
      setErrorMsg('Backup creation failed.')
    }
  }

  const handleVerifyBackup = async (backupId: string) => {
    setErrorMsg(null)
    setStatusMsg(null)
    try {
      const resp = await verifyBackup.mutateAsync({ backupId })
      if (resp.status !== 200) {
        setErrorMsg(`Manifest verification failed for ${backupId}.`)
        return
      }
      setStatusMsg(`Manifest verified for ${backupId}.`)
      await refreshAll()
    } catch {
      setErrorMsg(`Manifest verification failed for ${backupId}.`)
    }
  }

  const handleRunDrill = async (backupId: string) => {
    setErrorMsg(null)
    setStatusMsg(null)
    try {
      const resp = await runDrill.mutateAsync({
        data: { backup_id: backupId, target_environment: environment, isolated_target: true },
      })
      if (resp.status !== 200) {
        setErrorMsg('Isolated restore drill failed closed.')
        return
      }
      setStatusMsg(`Restore drill completed (${resp.data.drill_id}). Reconciliation required before side effects.`)
      await refreshAll()
    } catch {
      setErrorMsg('Isolated restore drill failed closed.')
    }
  }

  const handleReconcile = async () => {
    setErrorMsg(null)
    setStatusMsg(null)
    if (!latestDrill) {
      setErrorMsg('No restore drill available to reconcile.')
      return
    }
    if (reconcilePhrase.trim() !== expectedReactivate) {
      setErrorMsg(`Type exact phrase: ${expectedReactivate}`)
      return
    }
    if (!reconcileReason.trim()) {
      setErrorMsg('Provide an explicit reconciliation reason.')
      return
    }
    try {
      const resp = await reconcileGate.mutateAsync({
        data: {
          environment,
          drill_id: latestDrill.drill_id,
          confirmation_phrase: reconcilePhrase.trim(),
          reason: reconcileReason.trim(),
        },
      })
      if (resp.status !== 200) {
        setErrorMsg('Reconciliation denied.')
        return
      }
      setReconcilePhrase('')
      setReconcileReason('')
      setStatusMsg(`Recovery gate reopened for ${environment}.`)
      await refreshAll()
    } catch {
      setErrorMsg('Reconciliation denied.')
    }
  }

  const handleDrainGate = async (gateId: string) => {
    setErrorMsg(null)
    setStatusMsg(null)
    try {
      const resp = await drainGate.mutateAsync({ gateId })
      if (resp.status !== 200) {
        setErrorMsg('Drain failed.')
        return
      }
      setStatusMsg(`Drain completed for ${gateId}.`)
      await refreshAll()
    } catch {
      setErrorMsg('Drain failed.')
    }
  }

  const handleApproveGate = async (gateId: string, version: string) => {
    setErrorMsg(null)
    setStatusMsg(null)
    const phrase = (deployPhrases[gateId] ?? '').trim()
    const expected = `DEPLOY ${environment.toUpperCase()} ${version}`
    if (phrase !== expected) {
      setErrorMsg(`Type exact approval phrase: ${expected}`)
      return
    }
    try {
      const resp = await approveGate.mutateAsync({
        gateId,
        data: { confirmation_phrase: phrase },
      })
      if (resp.status !== 200) {
        setErrorMsg('Deployment approval denied.')
        return
      }
      setDeployPhrases((prev) => ({ ...prev, [gateId]: '' }))
      setStatusMsg(`Deployment ${version} approved.`)
      await refreshAll()
    } catch {
      setErrorMsg('Deployment approval denied.')
    }
  }

  return (
    <div className="flex flex-col gap-4" aria-label="Maintenance and recovery workspace">
      {errorMsg && <Alert variant="danger">{errorMsg}</Alert>}
      {anyQueryError && (
        <Alert variant="danger">
          Recovery data unavailable — gate status and backups cannot be confirmed.
        </Alert>
      )}
      {statusMsg && <Alert variant="success">{statusMsg}</Alert>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <WidgetCard title="Recovery gate & startup validation" badge={environment}>
          <div className="flex flex-wrap items-center gap-2">
            <Badge
              variant={
                recoveryStatus?.gate.status === 'open' ? 'accent' : 'danger'
              }
            >
              Gate: {recoveryStatus?.gate.status ?? 'loading'}
            </Badge>
            <Badge
              variant={
                recoveryStatus?.startup_validation.backup_key_configured
                  ? 'outline'
                  : 'warning'
              }
            >
              Backup key:{' '}
              {recoveryStatus?.startup_validation.backup_key_configured
                ? 'configured'
                : 'missing'}
            </Badge>
          </div>
          <p className="m-0 text-sm text-muted">
            Ready for side effects:{' '}
            <strong className="text-ink">
              {recoveryStatus?.startup_validation.ready_for_side_effects ? 'Yes' : 'Blocked'}
            </strong>
          </p>
          {(recoveryStatus?.startup_validation.blockers ?? []).length > 0 && (
            <ul className="m-0 list-disc pl-5 text-xs text-danger">
              {(recoveryStatus?.startup_validation.blockers ?? []).map((b) => (
                <li key={b}>{b}</li>
              ))}
            </ul>
          )}
        </WidgetCard>

        <WidgetCard title="Backup policy & encryption" badge="Q386 / Q387">
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <label className="flex flex-col gap-1 text-xs font-medium text-muted">
              Cipher suite
              <NativeSelect
                aria-label="Backup cipher suite"
                value={cipherSuite}
                onChange={(e) => setCipherSuite(e.target.value as CipherSuite)}
              >
                <option value="aes-256-gcm">aes-256-gcm (default)</option>
                <option value="chacha20-poly1305">chacha20-poly1305</option>
              </NativeSelect>
            </label>
            <label className="flex flex-col gap-1 text-xs font-medium text-muted">
              RPO tier
              <NativeSelect
                aria-label="RPO tier"
                value={rpoTier}
                onChange={(e) => setRpoTier(e.target.value as RpoTier)}
              >
                <option value="standard">standard</option>
                <option value="enhanced">enhanced</option>
                <option value="pitr">pitr (PostgreSQL WAL)</option>
              </NativeSelect>
            </label>
          </div>
          <label className="flex items-center gap-2 text-xs text-muted">
            <input
              type="checkbox"
              checked={walEnabled}
              onChange={(e) => setWalEnabled(e.target.checked)}
            />
            Enable optional WAL/PITR metadata
          </label>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={handleSavePolicy}>
              Save policy
            </Button>
            <Button onClick={handleCreateBackup}>Create encrypted backup</Button>
          </div>
        </WidgetCard>
      </div>

      <WidgetCard title="Encrypted backups & manifest verification" badge={`${backups.length}`}>
        {backups.length === 0 ? (
          <p className="m-0 text-sm text-muted">No encrypted backups recorded yet.</p>
        ) : (
          <div className="flex flex-col gap-2">
            {backups.map((b) => (
              <div
                key={b.backup_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-border p-2 text-xs"
              >
                <div className="flex flex-col gap-0.5">
                  <strong className="text-ink">{b.backup_id}</strong>
                  <span className="text-muted">
                    {b.cipher_suite} · {b.rpo_tier} · KEK {b.kek_id} · {b.status}
                  </span>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => handleVerifyBackup(b.backup_id)}
                  >
                    Verify manifest
                  </Button>
                  <Button size="sm" onClick={() => handleRunDrill(b.backup_id)}>
                    Run isolated drill
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </WidgetCard>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <WidgetCard title="Post-restore reconciliation" badge="Q392">
          <p className="m-0 text-xs text-muted">
            Latest drill:{' '}
            <strong className="text-ink">{latestDrill?.drill_id ?? 'None'}</strong>
            {latestDrill && (
              <>
                {' '}
                · integrity {latestDrill.integrity_passed ? 'passed' : 'pending'} ·
                analytics deferred:{' '}
                {latestDrill.analytics_deferred_until_verified ? 'yes' : 'no'}
              </>
            )}
          </p>
          <Input
            aria-label="Reconciliation confirmation phrase"
            placeholder={expectedReactivate}
            value={reconcilePhrase}
            onChange={(e) => setReconcilePhrase(e.target.value)}
          />
          <Input
            aria-label="Reconciliation reason"
            placeholder="Reason for reactivating environment"
            value={reconcileReason}
            onChange={(e) => setReconcileReason(e.target.value)}
          />
          <Button onClick={handleReconcile}>Reconcile &amp; reactivate</Button>
        </WidgetCard>

        <WidgetCard title="Deployment gates & drain" badge={`${deployGates.length}`}>
          {deployGates.length === 0 ? (
            <p className="m-0 text-sm text-muted">No pending deployment gates.</p>
          ) : (
            <div className="flex flex-col gap-2">
              {deployGates.map((g) => (
                <div key={g.gate_id} className="flex flex-col gap-2 rounded border border-border p-2 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <strong className="text-ink">
                      {g.image_version} ({g.architectures.join(', ')})
                    </strong>
                    <Badge variant={g.status === 'approved' ? 'accent' : 'outline'}>
                      {g.status}
                    </Badge>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {g.status === 'pending' && (
                      <Button size="sm" variant="secondary" onClick={() => handleDrainGate(g.gate_id)}>
                        Mark drained
                      </Button>
                    )}
                    {g.status === 'drained' && (
                      <>
                        <Input
                          aria-label={`Deployment approval phrase for ${g.image_version}`}
                          placeholder={`DEPLOY ${environment.toUpperCase()} ${g.image_version}`}
                          value={deployPhrases[g.gate_id] ?? ''}
                          onChange={(e) =>
                            setDeployPhrases((prev) => ({
                              ...prev,
                              [g.gate_id]: e.target.value,
                            }))
                          }
                        />
                        <Button size="sm" onClick={() => handleApproveGate(g.gate_id, g.image_version)}>
                          Approve deploy
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </WidgetCard>
      </div>

      <WidgetCard title="Recovery audit trail (redacted)" badge={`${audits.length}`}>
        {audits.length === 0 ? (
          <p className="m-0 text-sm text-muted">No recovery audit events recorded.</p>
        ) : (
          <ul className="m-0 flex list-none flex-col gap-1 p-0 text-xs">
            {audits.slice(0, 8).map((ev) => (
              <li key={ev.event_id} className="flex flex-wrap justify-between gap-2 border-b border-border pb-1">
                <span className="text-ink">
                  {ev.event_type} ({ev.outcome})
                </span>
                <span className="text-muted">{ev.reason_code}</span>
              </li>
            ))}
          </ul>
        )}
      </WidgetCard>
    </div>
  )
}
