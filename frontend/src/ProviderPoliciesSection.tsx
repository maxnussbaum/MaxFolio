import * as React from 'react'
import { Alert, Badge, Button, NativeSelect } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import {
  type ContractReplayReport,
  type ProviderPolicyEvaluateRequestOperation,
  type ProviderPolicyEvaluationDTO,
  useEvaluateProviderPolicy,
  useGetProviderAccountHealth,
  useGetProviderAdapterPin,
  useListProviderPolicyEvaluations,
  useListProviderTemplatePack,
  useRunProviderContractReplay,
  useSetProviderAdapterPin,
} from './generated/api'

const FORBIDDEN_MONEY_MOVEMENT_OPS = ['bank_transfer', 'deposit', 'withdraw'] as const
const POLICY_OPERATIONS: ProviderPolicyEvaluateRequestOperation[] = [
  'read_positions',
  'read_lots',
  'read_balances',
  'submit_order',
  'cancel_order',
  'liquidate',
  'bank_transfer',
  'deposit',
  'withdraw',
  'margin_borrow',
]

export interface ProviderPoliciesSectionProps {
  accountId: string
  providerId: string
}

export function ProviderPoliciesSection({
  accountId,
  providerId,
}: ProviderPoliciesSectionProps) {
  const [selectedOperation, setSelectedOperation] =
    React.useState<ProviderPolicyEvaluateRequestOperation>('submit_order')
  const [policyNotice, setPolicyNotice] = React.useState<string | null>(null)
  const [policyError, setPolicyError] = React.useState<string | null>(null)
  const [lastEval, setLastEval] = React.useState<ProviderPolicyEvaluationDTO | null>(null)
  const [replayReport, setReplayReport] = React.useState<ContractReplayReport | null>(null)

  React.useEffect(() => {
    setLastEval(null)
    setPolicyNotice(null)
    setPolicyError(null)
  }, [accountId])

  const templatePackQuery = useListProviderTemplatePack({ query: { retry: 1 } })
  const pinQuery = useGetProviderAdapterPin(accountId, {
    query: { enabled: Boolean(accountId), retry: false },
  })
  const healthQuery = useGetProviderAccountHealth(accountId, {
    query: { enabled: Boolean(accountId), retry: 1 },
  })
  const evaluationsQuery = useListProviderPolicyEvaluations(accountId, {
    query: { enabled: Boolean(accountId), retry: 1 },
  })

  const setPinMutation = useSetProviderAdapterPin()
  const replayMutation = useRunProviderContractReplay()
  const evaluateMutation = useEvaluateProviderPolicy()

  const templatePack = templatePackQuery.data?.status === 200 ? templatePackQuery.data.data : null
  const activeTemplate =
    templatePack?.providers.find((entry) => entry.provider_id === providerId) ?? null
  const pin = pinQuery.data?.status === 200 ? pinQuery.data.data : null
  const health = healthQuery.data?.status === 200 ? healthQuery.data.data : null
  const evaluations = evaluationsQuery.data?.status === 200 ? evaluationsQuery.data.data : []

  const pinMatches =
    Boolean(pin && activeTemplate) && pin?.pinned_version === activeTemplate?.adapter_version

  const handlePinCurrentVersion = async () => {
    if (!accountId) {
      return
    }
    setPolicyNotice(null)
    setPolicyError(null)
    try {
      const resp = await setPinMutation.mutateAsync({
        accountId,
        data: { provider_id: providerId || null, pinned_by: 'operator_ui' },
      })
      if (resp.status === 200) {
        setPolicyNotice(
          `Pinned ${resp.data.provider_id} v${resp.data.pinned_version} after server-side contract fixture replay passed.`,
        )
        void pinQuery.refetch()
      } else {
        setPolicyError('Unable to pin adapter version; contract fixture replay did not pass.')
      }
    } catch {
      setPolicyError('Pinning failed. Confirm contract fixtures pass for this provider.')
    }
  }

  const handleRunContractReplay = async () => {
    setPolicyNotice(null)
    setPolicyError(null)
    try {
      const resp = await replayMutation.mutateAsync()
      if (resp.status === 200) {
        setReplayReport(resp.data)
      }
    } catch {
      setPolicyError('Contract fixture replay failed to run.')
    }
  }

  const handleEvaluatePolicy = async () => {
    if (!accountId) {
      return
    }
    setPolicyNotice(null)
    setPolicyError(null)
    try {
      const resp = await evaluateMutation.mutateAsync({
        accountId,
        data: {
          operation: selectedOperation,
          decision_type: selectedOperation === 'read_positions' || selectedOperation === 'read_balances'
            ? 'reporting'
            : 'rebalance',
          priority: 'normal',
        },
      })
      if (resp.status === 200) {
        setLastEval(resp.data)
        void evaluationsQuery.refetch()
      }
    } catch {
      setPolicyError('Provider policy evaluation failed.')
    }
  }

  return (
    <WidgetCard
      title="Provider Policies & Contract Gates"
      description="Pinned adapter versions, operation permissions, rate-limit reserves, outage/freshness status, and contract fixture replay (M08b)."
    >
      <div className="flex flex-col gap-4">
        {!accountId ? (
          <Alert variant="info">
            Select or create an account to inspect adapter pins, operation policies, and evaluation
            history.
          </Alert>
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Badge variant={pinMatches ? 'neutral' : 'outline'}>
                {pin
                  ? pinMatches
                    ? `Pinned v${pin.pinned_version}`
                    : `Pin mismatch (v${pin.pinned_version} != v${activeTemplate?.adapter_version ?? '?'})`
                  : 'Unpinned'}
              </Badge>
              {activeTemplate && (
                <Badge variant="outline">Template v{activeTemplate.adapter_version}</Badge>
              )}
              {health?.outage_active && <Badge variant="outline">Outage active</Badge>}
              {health?.stale_analytics && <Badge variant="outline">Stale analytics</Badge>}
              {activeTemplate && (
                <span className="text-muted">
                  Rate limit: {health?.rate_limit_used ?? 0} / {activeTemplate.requests_per_minute}{' '}
                  RPM (reserve {activeTemplate.critical_reserve})
                </span>
              )}
            </div>

            {activeTemplate && (
              <div className="flex flex-wrap gap-1.5 text-xs">
                {POLICY_OPERATIONS.map((op) => {
                  const isForbidden = FORBIDDEN_MONEY_MOVEMENT_OPS.includes(
                    op as (typeof FORBIDDEN_MONEY_MOVEMENT_OPS)[number],
                  )
                  const isRevoked = health?.revoked_operations.includes(op) ?? false
                  const isGranted = activeTemplate.granted_operations.some(
                    (granted) => granted === op,
                  )
                  const allowed = !isForbidden && !isRevoked && isGranted
                  return (
                    <Badge key={op} variant={allowed ? 'neutral' : 'outline'}>
                      {op}:{' '}
                      {isForbidden
                        ? 'always refused'
                        : isRevoked
                          ? 'revoked'
                          : isGranted
                            ? 'granted'
                            : 'refused'}
                    </Badge>
                  )
                })}
              </div>
            )}

            <div className="flex flex-wrap items-end gap-2">
              <label className="flex flex-col gap-1 text-xs">
                <span className="text-muted">Operation to evaluate</span>
                <NativeSelect
                  aria-label="Policy operation"
                  value={selectedOperation}
                  onChange={(e) =>
                    setSelectedOperation(e.target.value as ProviderPolicyEvaluateRequestOperation)
                  }
                >
                  {POLICY_OPERATIONS.map((op) => (
                    <option key={op} value={op}>
                      {op}
                    </option>
                  ))}
                </NativeSelect>
              </label>
              <Button
                type="button"
                size="sm"
                disabled={evaluateMutation.isPending}
                onClick={() => void handleEvaluatePolicy()}
              >
                Evaluate policy
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={setPinMutation.isPending}
                onClick={() => void handlePinCurrentVersion()}
              >
                Pin current version
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={replayMutation.isPending}
                onClick={() => void handleRunContractReplay()}
              >
                Run contract replay
              </Button>
            </div>

            {policyNotice && (
              <Alert variant="info" role="status">
                {policyNotice}
              </Alert>
            )}
            {policyError && (
              <Alert variant="warning" role="alert">
                {policyError}
              </Alert>
            )}

            {lastEval && (
              <Alert variant={lastEval.allowed ? 'info' : 'warning'} role="status">
                <div className="flex flex-col gap-1 text-xs">
                  <strong>
                    {lastEval.allowed ? 'Allowed' : 'Refused fail-closed'} — {lastEval.operation} (
                    {lastEval.decision_type})
                    {lastEval.stale_analytics ? ' · stale analytics' : ''}
                  </strong>
                  {lastEval.refusal_codes.length > 0 && (
                    <span>Codes: {lastEval.refusal_codes.join(', ')}</span>
                  )}
                  {lastEval.reasons.map((reason) => (
                    <span key={`${reason.code}-${reason.requirement_id}`}>
                      [{reason.requirement_id}] {reason.message}
                    </span>
                  ))}
                  {lastEval.manual_fallback_guidance && (
                    <span className="text-muted">{lastEval.manual_fallback_guidance}</span>
                  )}
                </div>
              </Alert>
            )}

            {replayReport && (
              <div className="rounded border border-line bg-bg/50 p-3 text-xs">
                <div className="flex flex-wrap items-center gap-2 font-medium">
                  <span>Contract replay ({replayReport.fixture_pack_id}):</span>
                  <Badge variant={replayReport.all_passed ? 'neutral' : 'outline'}>
                    {replayReport.passed}/{replayReport.total} passed
                  </Badge>
                  {replayReport.failed > 0 && (
                    <span className="text-muted">{replayReport.failed} failed</span>
                  )}
                </div>
              </div>
            )}

            {evaluations.length > 0 && (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-line text-muted">
                      <th className="py-1 pr-2 font-medium">Operation</th>
                      <th className="py-1 pr-2 font-medium">Decision</th>
                      <th className="py-1 pr-2 font-medium">Result</th>
                      <th className="py-1 font-medium">Refusal codes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {evaluations.map((ev) => (
                      <tr key={ev.evaluation_id} className="border-b border-line/40">
                        <td className="py-1 pr-2 font-mono">{ev.operation}</td>
                        <td className="py-1 pr-2">{ev.decision_type}</td>
                        <td className="py-1 pr-2">
                          <Badge variant={ev.allowed ? 'neutral' : 'outline'}>
                            {ev.allowed ? 'allowed' : 'refused'}
                          </Badge>
                        </td>
                        <td className="py-1 text-muted">
                          {ev.refusal_codes.length > 0 ? ev.refusal_codes.join(', ') : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </div>
    </WidgetCard>
  )
}
