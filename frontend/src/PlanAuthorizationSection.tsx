import * as React from 'react'
import { Alert, Badge, Button, Input } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import {
  type AuthorizationRefusalDTO,
  type PlanApprovalDTO,
  type PlanAuthorizationSummaryDTO,
  type PlanAuthorizationVerdictDTO,
  useAuthorizePlan,
  useIssuePlanApproval,
  useListPlanApprovals,
  useListPlanAuthorizations,
  useRevokePlanApproval,
} from './generated/api'

function formatApiError(err: unknown): string {
  if (err && typeof err === 'object' && 'response' in err) {
    const resp = (err as { response?: { data?: { detail?: unknown } } }).response
    if (resp?.data?.detail !== undefined) {
      return typeof resp.data.detail === 'string'
        ? resp.data.detail
        : JSON.stringify(resp.data.detail)
    }
  }
  if (err instanceof Error) return err.message
  return 'Plan authorization request failed'
}

function downloadManifestJson(verdict: PlanAuthorizationVerdictDTO): void {
  if (!verdict.manual_export) return
  const blob = new Blob([JSON.stringify(verdict.manual_export, null, 2)], {
    type: 'application/json',
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `${verdict.authorization_id}-manifest.json`
  link.click()
  URL.revokeObjectURL(url)
}

export function PlanAuthorizationSection() {
  const [consolidationId, setConsolidationId] = React.useState('cons-demo-1')
  const [planHash, setPlanHash] = React.useState('sha256:demo-plan')
  const [policyVersion, setPolicyVersion] = React.useState('auth_v1')
  const [policyHash, setPolicyHash] = React.useState('sha256:demo-policy')
  const [accountId, setAccountId] = React.useState('acct-sim-1')
  const [approvalId, setApprovalId] = React.useState('')
  const [cashOnlyMode, setCashOnlyMode] = React.useState(true)
  const [protectedSymbols, setProtectedSymbols] = React.useState('')
  const [maxPriceAgeS, setMaxPriceAgeS] = React.useState('300')
  const [maxPriceJumpBps, setMaxPriceJumpBps] = React.useState('200')
  const [requirePreclearance, setRequirePreclearance] = React.useState(true)
  const [preclearanceGranted, setPreclearanceGranted] = React.useState(true)
  const [requireOpenSession, setRequireOpenSession] = React.useState(false)
  const [allowEarlyClose, setAllowEarlyClose] = React.useState(true)
  const [verdict, setVerdict] = React.useState<PlanAuthorizationVerdictDTO | null>(null)
  const [statusMessage, setStatusMessage] = React.useState<string | null>(null)
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null)

  const approvalsQuery = useListPlanApprovals({ limit: 10 })
  const authorizationsQuery = useListPlanAuthorizations({ limit: 10 })
  const issueMutation = useIssuePlanApproval()
  const revokeMutation = useRevokePlanApproval()
  const authorizeMutation = useAuthorizePlan()

  const approvals: PlanApprovalDTO[] =
    approvalsQuery.data?.status === 200 ? approvalsQuery.data.data : []
  const authorizations: PlanAuthorizationSummaryDTO[] =
    authorizationsQuery.data?.status === 200 ? authorizationsQuery.data.data : []

  async function handleIssueApproval() {
    setErrorMessage(null)
    setStatusMessage(null)
    const now = new Date()
    const expires = new Date(now.getTime() + 30 * 60 * 1000)
    try {
      const resp = await issueMutation.mutateAsync({
        data: {
          plan_hash: planHash.trim(),
          policy_version: policyVersion.trim(),
          policy_hash: policyHash.trim(),
          environment: 'simulated',
          account_id: accountId.trim(),
          approved_by: 'operator',
          approval_kind: 'manual_plan',
          approved_at: now.toISOString(),
          expires_at: expires.toISOString(),
        },
      })
      if (resp.status !== 200) {
        setErrorMessage(`Failed to issue approval (HTTP ${String(resp.status)}).`)
        return
      }
      setApprovalId(resp.data.approval_id)
      setStatusMessage(`Issued immutable approval ${resp.data.approval_id}.`)
      await approvalsQuery.refetch()
    } catch (err) {
      setErrorMessage(formatApiError(err))
    }
  }

  async function handleRevokeApproval(targetId: string) {
    setErrorMessage(null)
    setStatusMessage(null)
    try {
      const resp = await revokeMutation.mutateAsync({
        approvalId: targetId,
        data: {
          revoked_by: 'operator',
          reason: 'Revoked from Portfolio panel',
          revoked_at: new Date().toISOString(),
        },
      })
      if (resp.status !== 200) {
        setErrorMessage(`Failed to revoke approval (HTTP ${String(resp.status)}).`)
        return
      }
      setStatusMessage(`Revoked approval ${targetId}.`)
      await approvalsQuery.refetch()
    } catch (err) {
      setErrorMessage(formatApiError(err))
    }
  }

  function parseNonNegInt(raw: string, label: string): number | null {
    const trimmed = raw.trim()
    if (!/^\d+$/.test(trimmed)) {
      setErrorMessage(`${label} must be a non-negative integer.`)
      return null
    }
    return Number(trimmed)
  }

  async function handleAuthorizePlan() {
    setErrorMessage(null)
    setStatusMessage(null)
    const parsedMaxPriceAge = parseNonNegInt(maxPriceAgeS, 'Max price age (s)')
    if (parsedMaxPriceAge === null) return
    const parsedMaxPriceJump = parseNonNegInt(maxPriceJumpBps, 'Max price jump (bps)')
    if (parsedMaxPriceJump === null) return

    const symbols = protectedSymbols
      .split(',')
      .map((s) => s.trim())
      .filter((s) => s.length > 0)
    try {
      const resp = await authorizeMutation.mutateAsync({
        data: {
          consolidation_id: consolidationId.trim(),
          plan_hash: planHash.trim(),
          environment: 'simulated',
          execution_mode: 'local_simulation',
          account_id: accountId.trim(),
          evaluated_at: new Date().toISOString(),
          approval_id: approvalId.trim() || null,
          orders: [],
          selected_candidate_is_do_nothing: true,
          policy: {
            policy_version: policyVersion.trim(),
            cash_only_mode: cashOnlyMode,
            protected_symbols: symbols,
            protected_instrument_ids: [],
            max_price_age_s: parsedMaxPriceAge,
            max_future_skew_s: 5,
            max_price_jump_bps: parsedMaxPriceJump,
            max_order_notional: '25000.00',
            max_plan_turnover_notional: '50000.00',
            max_order_count: 10,
            require_open_exchange_session: requireOpenSession,
            allow_early_close_session: allowEarlyClose,
            early_close_cutoff_buffer_s: 900,
            require_preclearance: requirePreclearance,
            require_explicit_live_approval: true,
          },
          balance_buckets: {
            settled_cash: '10000.00',
            open_order_reserved: '0',
            margin_debt: '0',
            cash_reserve: '500.00',
          },
          quote_freshness: [],
          preclearance_granted: preclearanceGranted,
        },
      })
      if (resp.status !== 200) {
        setErrorMessage(`Plan authorization failed (HTTP ${String(resp.status)}).`)
        return
      }
      const result = resp.data
      setVerdict(result)
      setStatusMessage(
        result.authorized
          ? `Plan authorized (${result.authorization_id}).`
          : `Plan refused (${result.refusal_codes.join(', ')}).`,
      )
      await authorizationsQuery.refetch()
    } catch (err) {
      setErrorMessage(formatApiError(err))
    }
  }

  return (
    <WidgetCard
      title="Plan Authorization Gate (M10a)"
      description="Fail-closed approval binding, policy controls, and emergency stops (UI form evaluates do_nothing plans; executable orders are evaluated via the API pending M10b order-entry UI)"
    >
      <div className="flex flex-col gap-4">
        <div className="grid gap-3 md:grid-cols-3">
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Consolidation ID</span>
            <Input
              aria-label="Consolidation ID"
              value={consolidationId}
              onChange={(e) => setConsolidationId(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Plan hash</span>
            <Input
              aria-label="Plan hash"
              value={planHash}
              onChange={(e) => setPlanHash(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Account ID</span>
            <Input
              aria-label="Account ID"
              value={accountId}
              onChange={(e) => setAccountId(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Policy version</span>
            <Input
              aria-label="Policy version"
              value={policyVersion}
              onChange={(e) => setPolicyVersion(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Policy hash</span>
            <Input
              aria-label="Policy hash"
              value={policyHash}
              onChange={(e) => setPolicyHash(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Approval ID</span>
            <Input
              aria-label="Approval ID"
              value={approvalId}
              onChange={(e) => setApprovalId(e.target.value)}
              placeholder="Optional or issue below"
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Protected symbols (comma-separated)</span>
            <Input
              aria-label="Protected symbols"
              value={protectedSymbols}
              onChange={(e) => setProtectedSymbols(e.target.value)}
              placeholder="e.g. VTI, BND"
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Max price age (s)</span>
            <Input
              aria-label="Max price age seconds"
              value={maxPriceAgeS}
              onChange={(e) => setMaxPriceAgeS(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Max price jump (bps)</span>
            <Input
              aria-label="Max price jump bps"
              value={maxPriceJumpBps}
              onChange={(e) => setMaxPriceJumpBps(e.target.value)}
            />
          </label>
        </div>

        <div className="flex flex-wrap gap-4 text-xs">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={cashOnlyMode}
              onChange={(e) => setCashOnlyMode(e.target.checked)}
            />
            <span>Cash-only mode</span>
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={requirePreclearance}
              onChange={(e) => setRequirePreclearance(e.target.checked)}
            />
            <span>Require preclearance</span>
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={preclearanceGranted}
              onChange={(e) => setPreclearanceGranted(e.target.checked)}
            />
            <span>Preclearance granted</span>
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={requireOpenSession}
              onChange={(e) => setRequireOpenSession(e.target.checked)}
            />
            <span>Require open exchange session</span>
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={allowEarlyClose}
              onChange={(e) => setAllowEarlyClose(e.target.checked)}
            />
            <span>Allow early-close session</span>
          </label>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="secondary"
            onClick={() => void handleIssueApproval()}
            disabled={issueMutation.isPending}
          >
            {issueMutation.isPending ? 'Issuing…' : 'Issue approval'}
          </Button>
          <Button
            type="button"
            onClick={() => void handleAuthorizePlan()}
            disabled={authorizeMutation.isPending}
          >
            {authorizeMutation.isPending ? 'Authorizing…' : 'Authorize plan'}
          </Button>
        </div>

        {statusMessage ? (
          <Alert variant={verdict && !verdict.authorized ? 'danger' : 'success'}>
            {statusMessage}
          </Alert>
        ) : null}
        {errorMessage ? <Alert variant="danger">{errorMessage}</Alert> : null}

        {verdict ? (
          <div className="flex flex-col gap-2 rounded-md border border-border p-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Badge variant={verdict.authorized ? 'accent' : 'danger'}>
                  {verdict.authorized ? 'AUTHORIZED' : 'REFUSED'}
                </Badge>
                <span className="font-mono">{verdict.authorization_id}</span>
              </div>
              {verdict.manual_export ? (
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => downloadManifestJson(verdict)}
                >
                  Download export manifest
                </Button>
              ) : null}
            </div>
            <div className="text-muted">
              Spendable cash: {verdict.spendable_cash ?? 'n/a'} · Buy notional:{' '}
              {verdict.total_buy_notional} · Turnover: {verdict.total_turnover_notional}
            </div>
            {verdict.refusals.length > 0 ? (
              <ul className="flex flex-col gap-1">
                {verdict.refusals.map((r: AuthorizationRefusalDTO, idx: number) => (
                  <li key={`${r.precedence}-${r.code}-${r.instrument_id ?? 'plan'}-${String(idx)}`}>
                    <Badge variant="danger">{r.precedence}</Badge>{' '}
                    <span className="font-mono">{r.code}</span> ({r.requirement_id}):{' '}
                    {r.message}
                  </li>
                ))}
              </ul>
            ) : null}
            {verdict.manual_export ? (
              <div className="font-mono text-muted">
                Export hash: {verdict.manual_export.export_hash}
              </div>
            ) : null}
          </div>
        ) : null}

        {approvals.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border text-muted">
                  <th className="py-1 pr-2">Approval</th>
                  <th className="py-1 pr-2">Plan hash</th>
                  <th className="py-1 pr-2">Policy</th>
                  <th className="py-1 pr-2">Status</th>
                  <th className="py-1">Action</th>
                </tr>
              </thead>
              <tbody>
                {approvals.map((a) => (
                  <tr key={a.approval_id} className="border-b border-border/50">
                    <td className="py-1 pr-2 font-mono">{a.approval_id}</td>
                    <td className="py-1 pr-2 font-mono">{a.plan_hash}</td>
                    <td className="py-1 pr-2 font-mono">{a.policy_version}</td>
                    <td className="py-1 pr-2">
                      <Badge variant={a.revoked ? 'danger' : 'accent'}>
                        {a.revoked ? 'revoked' : 'active'}
                      </Badge>
                    </td>
                    <td className="py-1">
                      {!a.revoked ? (
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() => void handleRevokeApproval(a.approval_id)}
                          disabled={revokeMutation.isPending}
                        >
                          Revoke
                        </Button>
                      ) : (
                        <span className="text-muted">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}

        {authorizations.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border text-muted">
                  <th className="py-1 pr-2">Authorization</th>
                  <th className="py-1 pr-2">Result</th>
                  <th className="py-1 pr-2">Refusals</th>
                  <th className="py-1">Created</th>
                </tr>
              </thead>
              <tbody>
                {authorizations.map((row) => (
                  <tr key={row.authorization_id} className="border-b border-border/50">
                    <td className="py-1 pr-2 font-mono">{row.authorization_id}</td>
                    <td className="py-1 pr-2">
                      <Badge variant={row.authorized ? 'accent' : 'danger'}>
                        {row.authorized ? 'authorized' : 'refused'}
                      </Badge>
                    </td>
                    <td className="py-1 pr-2 font-mono">
                      {row.refusal_codes.length > 0 ? row.refusal_codes.join(', ') : 'none'}
                    </td>
                    <td className="py-1 text-muted">{row.created_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>
    </WidgetCard>
  )
}
