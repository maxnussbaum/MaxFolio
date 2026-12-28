import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Alert, Badge, Button, Input } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import {
  getGetSecurityStatusQueryKey,
  getListMachineIdentitiesQueryKey,
  getListSecurityAuditEventsQueryKey,
  getListSecuritySessionsQueryKey,
  getListVaultSecretsMetadataQueryKey,
  useBootstrapOwner,
  useCheckCredentialAccess,
  useClearSecurityLockdown,
  useGetSecurityStatus,
  useListMachineIdentities,
  useListSecurityAuditEvents,
  useListSecuritySessions,
  useListVaultSecretsMetadata,
  useLoginOwner,
  useLogoutOwner,
  useReauthenticateOwner,
  useRevokeMachineIdentity,
  useRevokeSecuritySession,
  useRevokeVaultSecret,
  useTriggerSecurityLockdown,
} from './generated/api'

const UNLOCK_PHRASE = 'UNLOCK SYSTEM'

export function SettingsPanel() {
  const queryClient = useQueryClient()
  const [password, setPassword] = useState('')
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null)
  const [lockdownReason, setLockdownReason] = useState('')
  const [unlockPhrase, setUnlockPhrase] = useState('')
  const [unlockReason, setUnlockReason] = useState('')
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionMessage, setActionMessage] = useState<string | null>(null)
  const [isolationResult, setIsolationResult] = useState<string | null>(null)

  const statusQuery = useGetSecurityStatus({ query: { retry: 1 } })
  const sessionsQuery = useListSecuritySessions({ query: { retry: 1 } })
  const identitiesQuery = useListMachineIdentities({ query: { retry: 1 } })
  const secretsQuery = useListVaultSecretsMetadata({ query: { retry: 1 } })
  const auditQuery = useListSecurityAuditEvents({ limit: 25 }, { query: { retry: 1 } })

  const bootstrapOwner = useBootstrapOwner()
  const loginOwner = useLoginOwner()
  const logoutOwner = useLogoutOwner()
  const reauthOwner = useReauthenticateOwner()
  const revokeSession = useRevokeSecuritySession()
  const revokeIdentity = useRevokeMachineIdentity()
  const revokeSecret = useRevokeVaultSecret()
  const triggerLockdown = useTriggerSecurityLockdown()
  const clearLockdown = useClearSecurityLockdown()
  const checkCredentialAccess = useCheckCredentialAccess()

  const invalidateAll = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: getGetSecurityStatusQueryKey() }),
      queryClient.invalidateQueries({ queryKey: getListSecuritySessionsQueryKey() }),
      queryClient.invalidateQueries({ queryKey: getListMachineIdentitiesQueryKey() }),
      queryClient.invalidateQueries({ queryKey: getListVaultSecretsMetadataQueryKey() }),
      queryClient.invalidateQueries({ queryKey: getListSecurityAuditEventsQueryKey({ limit: 25 }) }),
    ])
  }

  const securityStatus = statusQuery.data?.status === 200 ? statusQuery.data.data : null
  const sessions = sessionsQuery.data?.status === 200 ? sessionsQuery.data.data : []
  const identities = identitiesQuery.data?.status === 200 ? identitiesQuery.data.data : []
  const secrets = secretsQuery.data?.status === 200 ? secretsQuery.data.data : []
  const auditEvents = auditQuery.data?.status === 200 ? auditQuery.data.data : []

  const handleBootstrap = async () => {
    setActionError(null)
    setActionMessage(null)
    if (password.length < 12) {
      setActionError('Password must be at least 12 characters.')
      return
    }
    try {
      const resp = await bootstrapOwner.mutateAsync({
        data: { password, require_auth: true },
      })
      if (resp.status !== 200) {
        setActionError('Bootstrap failed or owner is already configured.')
        return
      }
      setRecoveryCodes(resp.data.recovery_codes)
      setPassword('')
      setActionMessage('Owner password configured. Save offline recovery codes now.')
      await invalidateAll()
    } catch {
      setActionError('Bootstrap failed.')
    }
  }

  const handleLogin = async () => {
    setActionError(null)
    setActionMessage(null)
    try {
      const resp = await loginOwner.mutateAsync({
        data: { password, client_label: 'web-ui' },
      })
      if (resp.status !== 200) {
        setActionError('Sign-in failed.')
        return
      }
      setPassword('')
      setActionMessage('Signed in.')
      await invalidateAll()
    } catch {
      setActionError('Sign-in failed.')
    }
  }

  const handleReauth = async () => {
    setActionError(null)
    setActionMessage(null)
    try {
      const resp = await reauthOwner.mutateAsync({ data: { password } })
      if (resp.status !== 200) {
        setActionError('Step-up re-authentication failed.')
        return
      }
      setPassword('')
      setActionMessage('Step-up re-authentication verified.')
      await invalidateAll()
    } catch {
      setActionError('Step-up re-authentication failed.')
    }
  }

  const handleLogout = async () => {
    setActionError(null)
    setActionMessage(null)
    try {
      await logoutOwner.mutateAsync()
      setActionMessage('Session revoked and signed out.')
      await invalidateAll()
    } catch {
      setActionError('Sign-out failed.')
    }
  }

  const handleTriggerLockdown = async () => {
    setActionError(null)
    setActionMessage(null)
    const reason = lockdownReason.trim() || 'Operator triggered persistent lockdown'
    try {
      const resp = await triggerLockdown.mutateAsync({ data: { reason } })
      if (resp.status !== 200) {
        setActionError('Failed to engage lockdown.')
        return
      }
      setLockdownReason('')
      setActionMessage('Persistent lockdown engaged.')
      await invalidateAll()
    } catch {
      setActionError('Failed to engage lockdown.')
    }
  }

  const handleClearLockdown = async () => {
    setActionError(null)
    setActionMessage(null)
    if (unlockPhrase.trim() !== UNLOCK_PHRASE) {
      setActionError(`Type "${UNLOCK_PHRASE}" to clear persistent lockdown.`)
      return
    }
    if (!unlockReason.trim()) {
      setActionError('A non-empty reason is required to clear lockdown.')
      return
    }
    try {
      const resp = await clearLockdown.mutateAsync({
        data: { confirmation_phrase: unlockPhrase.trim(), reason: unlockReason.trim() },
      })
      if (resp.status !== 200) {
        setActionError('Lockdown clear denied (step-up re-authentication may be required).')
        return
      }
      setUnlockPhrase('')
      setUnlockReason('')
      setActionMessage('Persistent lockdown cleared.')
      await invalidateAll()
    } catch {
      setActionError('Lockdown clear failed.')
    }
  }

  const handleTestIsolation = async () => {
    setIsolationResult(null)
    try {
      const resp = await checkCredentialAccess.mutateAsync({
        data: {
          caller_environment: 'research',
          caller_role: 'research_worker',
          secret_environment: 'live',
          secret_purpose: 'broker_live',
        },
      })
      if (resp.status === 200) {
        setIsolationResult(resp.data.allowed ? 'UNEXPECTED ALLOW' : `Denied as expected: ${resp.data.reason}`)
        await queryClient.invalidateQueries({
          queryKey: getListSecurityAuditEventsQueryKey({ limit: 25 }),
        })
      }
    } catch {
      setIsolationResult('Policy check unavailable.')
    }
  }

  return (
    <section className="flex flex-col gap-5" aria-label="Security settings">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="m-0 text-xl font-semibold">Security &amp; Owner Access</h1>
          <p className="m-0 text-xs text-muted">
            Remote authentication, revocable sessions, research credential isolation, and persistent lockdown (M23a).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={securityStatus?.remote_access_requires_auth ? 'accent' : 'warning'}>
            Remote auth: {securityStatus?.remote_access_requires_auth ? 'required' : 'checking'}
          </Badge>
          <Badge variant={securityStatus?.lockdown.active ? 'danger' : 'accent'}>
            Lockdown: {securityStatus?.lockdown.active ? 'active' : 'clear'}
          </Badge>
        </div>
      </div>

      {actionError && <Alert variant="danger">{actionError}</Alert>}
      {actionMessage && <Alert variant="success">{actionMessage}</Alert>}
      {recoveryCodes && (
        <Alert variant="warning">
          <div className="flex flex-col gap-2">
            <strong>Save these single-use offline recovery codes now (shown once):</strong>
            <ul className="m-0 grid grid-cols-2 gap-1 pl-4 font-mono text-xs">
              {recoveryCodes.map((code) => (
                <li key={code}>{code}</li>
              ))}
            </ul>
            <Button size="sm" variant="outline" onClick={() => setRecoveryCodes(null)}>
              I saved my recovery codes
            </Button>
          </div>
        </Alert>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <WidgetCard title="Owner Authentication" description="Single-owner model (Q407) with Argon2id password">
          <div className="flex flex-col gap-3 text-xs">
            <div className="flex flex-wrap gap-2">
              <Badge variant="neutral">Mode: {securityStatus?.auth_mode ?? 'unknown'}</Badge>
              <Badge variant={securityStatus?.bootstrapped ? 'accent' : 'warning'}>
                {securityStatus?.bootstrapped ? 'Bootstrapped' : 'Not bootstrapped'}
              </Badge>
              <Badge variant="neutral">
                Visibility: {securityStatus?.household_visibility.visibility ?? 'owner_only'}
              </Badge>
            </div>
            <label className="flex flex-col gap-1">
              <span className="text-muted">Owner password (min 12 chars)</span>
              <Input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
                autoComplete="current-password"
              />
            </label>
            <div className="flex flex-wrap gap-2">
              {!securityStatus?.bootstrapped ? (
                <Button size="sm" onClick={() => void handleBootstrap()}>
                  Bootstrap owner
                </Button>
              ) : (
                <>
                  <Button size="sm" onClick={() => void handleLogin()}>
                    Sign in
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => void handleReauth()}>
                    Step-up reauth
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => void handleLogout()}>
                    Sign out
                  </Button>
                </>
              )}
            </div>
          </div>
        </WidgetCard>

        <WidgetCard title="Persistent Lockdown" description="Survives restarts until explicitly cleared with step-up auth">
          <div className="flex flex-col gap-3 text-xs">
            {securityStatus?.lockdown.active && (
              <Alert variant="danger">
                Active reason: {securityStatus.lockdown.reason || 'locked'}
              </Alert>
            )}
            <div className="flex gap-2">
              <Input
                aria-label="Lockdown reason"
                value={lockdownReason}
                onChange={(e) => setLockdownReason(e.target.value)}
                placeholder="Reason to engage lockdown"
              />
              <Button size="sm" variant="outline" onClick={() => void handleTriggerLockdown()}>
                Engage
              </Button>
            </div>
            <div className="flex flex-col gap-2 border-t border-line pt-2">
              <Input
                aria-label="Unlock confirmation phrase"
                value={unlockPhrase}
                onChange={(e) => setUnlockPhrase(e.target.value)}
                placeholder={`Type ${UNLOCK_PHRASE}`}
              />
              <div className="flex gap-2">
                <Input
                  aria-label="Clear lockdown reason"
                  value={unlockReason}
                  onChange={(e) => setUnlockReason(e.target.value)}
                  placeholder="Reason to clear lockdown"
                />
                <Button size="sm" onClick={() => void handleClearLockdown()}>
                  Clear
                </Button>
              </div>
            </div>
          </div>
        </WidgetCard>

        <WidgetCard title="Active Sessions" description={`${sessions.length} active revocable sessions`}>
          {sessions.length === 0 ? (
            <p className="m-0 text-xs text-muted">No active sessions.</p>
          ) : (
            <ul className="m-0 flex list-none flex-col gap-2 p-0 text-xs">
              {sessions.map((s) => (
                <li key={s.session_id} className="flex items-center justify-between gap-2 border-b border-line pb-2">
                  <span>
                    {s.client_label} ({s.is_remote ? 'remote' : 'local'})
                  </span>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      void (async () => {
                        setActionError(null)
                        try {
                          const resp = await revokeSession.mutateAsync({ sessionId: s.session_id })
                          if (resp.status !== 200) {
                            setActionError('Failed to revoke session.')
                            return
                          }
                          await invalidateAll()
                        } catch {
                          setActionError('Failed to revoke session.')
                        }
                      })()
                    }}
                  >
                    Revoke
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </WidgetCard>

        <WidgetCard title="Credential Isolation & Vault" description="AES-256-GCM metadata only (plaintext never exposed)">
          <div className="flex flex-col gap-3 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="accent">Research isolation: {securityStatus?.research_credential_isolation ?? 'fail_closed'}</Badge>
              <Badge variant="neutral">Secrets: {secrets.length}</Badge>
              <Badge variant="neutral">Machine IDs: {identities.length}</Badge>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm" variant="outline" onClick={() => void handleTestIsolation()}>
                Test research credential denial
              </Button>
              {isolationResult && <span className="text-muted">{isolationResult}</span>}
            </div>
            {secrets.length > 0 && (
              <ul className="m-0 flex list-none flex-col gap-1 p-0">
                {secrets.map((sec) => (
                  <li key={sec.secret_id} className="flex items-center justify-between gap-2 border-b border-line pb-1">
                    <span>
                      {sec.name} v{sec.key_version} [{sec.environment}/{sec.status}]
                    </span>
                    {sec.status === 'active' && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          void (async () => {
                            setActionError(null)
                            try {
                              const resp = await revokeSecret.mutateAsync({ secretId: sec.secret_id })
                              if (resp.status !== 200) {
                                setActionError('Failed to revoke secret (step-up re-authentication may be required).')
                                return
                              }
                              await invalidateAll()
                            } catch {
                              setActionError('Failed to revoke secret.')
                            }
                          })()
                        }}
                      >
                        Revoke
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {identities.length > 0 && (
              <ul className="m-0 flex list-none flex-col gap-1 p-0">
                {identities.map((mid) => (
                  <li key={mid.identity_id} className="flex items-center justify-between gap-2 border-b border-line pb-1">
                    <span>
                      {mid.name} [{mid.environment}]
                    </span>
                    {!mid.revoked_at && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          void (async () => {
                            setActionError(null)
                            try {
                              const resp = await revokeIdentity.mutateAsync({ identityId: mid.identity_id })
                              if (resp.status !== 200) {
                                setActionError('Failed to revoke machine identity.')
                                return
                              }
                              await invalidateAll()
                            } catch {
                              setActionError('Failed to revoke machine identity.')
                            }
                          })()
                        }}
                      >
                        Revoke
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </WidgetCard>
      </div>

      <WidgetCard title="Security Audit Log" description="Append-only redacted metadata (Q418, Q434)">
        {auditEvents.length === 0 ? (
          <p className="m-0 text-xs text-muted">No security audit events recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-line text-muted">
                  <th className="py-1 pr-3">Event</th>
                  <th className="py-1 pr-3">Outcome</th>
                  <th className="py-1 pr-3">Environment</th>
                  <th className="py-1 pr-3">Reason</th>
                </tr>
              </thead>
              <tbody>
                {auditEvents.map((ev) => (
                  <tr key={ev.event_id} className="border-b border-line/50">
                    <td className="py-1 pr-3 font-mono">{ev.event_type}</td>
                    <td className="py-1 pr-3">{ev.outcome}</td>
                    <td className="py-1 pr-3">{ev.environment}</td>
                    <td className="py-1 pr-3">{ev.reason_code}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </WidgetCard>
    </section>
  )
}
