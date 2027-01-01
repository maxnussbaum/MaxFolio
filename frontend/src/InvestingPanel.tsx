import * as React from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Alert, Button, Input, NativeSelect } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import {
  getGetDepositInvestmentPolicyQueryKey,
  getListDepositInvestmentBatchesQueryKey,
  type DepositInvestmentBatchDTO,
  type DepositInvestmentPolicyInputDTO,
  type DepositInvestmentPolicyInputDTOSessionKind,
  useCancelDepositInvestmentBatch,
  useGetDepositInvestmentPolicy,
  useListAccounts,
  useListConsolidationRuns,
  useListDepositInvestmentBatches,
  useListPlanAuthorizations,
  usePutDepositInvestmentPolicy,
} from './generated/api'

const SESSION_KINDS: DepositInvestmentPolicyInputDTOSessionKind[] = [
  'regular',
  'pre_market',
  'after_hours',
  'auction',
  'extended',
]

function formatWindow(value: string | null): string {
  if (!value) return 'Waiting for a covered calendar session'
  return new Date(value).toLocaleString()
}

export function InvestingPanel() {
  const queryClient = useQueryClient()
  const [accountId, setAccountId] = React.useState('')
  const [consolidationTemplateId, setConsolidationTemplateId] = React.useState('')
  const [authorizationTemplateId, setAuthorizationTemplateId] = React.useState('')
  const [calendarId, setCalendarId] = React.useState('SIFMA_US')
  const [sessionKind, setSessionKind] = React.useState<DepositInvestmentPolicyInputDTOSessionKind>('regular')
  const [leadHours, setLeadHours] = React.useState('24')
  const [cancellationEnabled, setCancellationEnabled] = React.useState(true)
  const [enabled, setEnabled] = React.useState(true)
  const [message, setMessage] = React.useState<string | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const previousAccountId = React.useRef('')
  const syncedPolicyKey = React.useRef('')
  const currentAccountId = React.useRef('')
  const [clockMs, setClockMs] = React.useState<number>(() => Date.now())

  React.useEffect(() => {
    currentAccountId.current = accountId
  }, [accountId])

  React.useEffect(() => {
    const timer = window.setInterval(() => setClockMs(Date.now()), 30_000)
    return () => window.clearInterval(timer)
  }, [])

  const accountsQuery = useListAccounts({ query: { retry: 1 } })
  const consolidationQuery = useListConsolidationRuns({ limit: 200 }, { query: { retry: 1 } })
  const authorizationQuery = useListPlanAuthorizations({ limit: 200 }, { query: { retry: 1 } })
  const policyQuery = useGetDepositInvestmentPolicy(
    accountId ? { account_id: accountId } : undefined,
    { query: { retry: 1 } },
  )
  const batchesQuery = useListDepositInvestmentBatches(
    accountId ? { account_id: accountId, limit: 200 } : { limit: 200 },
    { query: { retry: 1, refetchInterval: 15_000 } },
  )
  const putPolicy = usePutDepositInvestmentPolicy()
  const cancelBatch = useCancelDepositInvestmentBatch()

  const accounts = React.useMemo(
    () =>
      accountsQuery.data?.status === 200
        ? accountsQuery.data.data.filter((item) => item.environment === 'simulated')
        : [],
    [accountsQuery.data],
  )
  const runs = React.useMemo(
    () =>
      consolidationQuery.data?.status === 200
        ? consolidationQuery.data.data.filter(
            (item) => item.environment === 'simulated' && item.account_id === accountId,
          )
        : [],
    [consolidationQuery.data, accountId],
  )
  const authorizations = React.useMemo(
    () =>
      authorizationQuery.data?.status === 200
        ? authorizationQuery.data.data.filter(
            (item) => item.environment === 'simulated' && item.account_id === accountId,
          )
        : [],
    [authorizationQuery.data, accountId],
  )
  const policy = React.useMemo(
    () =>
      policyQuery.data?.status === 200
        ? policyQuery.data.data.find((item) => item.account_id === accountId)
        : undefined,
    [policyQuery.data, accountId],
  )
  const batches: DepositInvestmentBatchDTO[] =
    batchesQuery.data?.status === 200 ? batchesQuery.data.data : []
  const queryError =
    accountsQuery.isError ||
    consolidationQuery.isError ||
    authorizationQuery.isError ||
    policyQuery.isError ||
    batchesQuery.isError ||
    (accountsQuery.data !== undefined && accountsQuery.data.status !== 200) ||
    (consolidationQuery.data !== undefined && consolidationQuery.data.status !== 200) ||
    (authorizationQuery.data !== undefined && authorizationQuery.data.status !== 200) ||
    (policyQuery.data !== undefined && policyQuery.data.status !== 200) ||
    (batchesQuery.data !== undefined && batchesQuery.data.status !== 200)

  React.useEffect(() => {
    if (!accountId && accounts.length > 0) setAccountId(accounts[0]?.account_id ?? '')
  }, [accountId, accounts])

  React.useEffect(() => {
    const accountChanged = previousAccountId.current !== accountId
    previousAccountId.current = accountId
    if (accountChanged) {
      setMessage(null)
      setError(null)
    }
    const policyKey =
      policy && policy.account_id === accountId
        ? `${accountId}:${String(policy.policy_version)}:${policy.updated_at}`
        : ''
    if (policy && policy.account_id === accountId) {
      if (accountChanged || syncedPolicyKey.current !== policyKey) {
        syncedPolicyKey.current = policyKey
        setConsolidationTemplateId(policy.consolidation_template_id)
        setAuthorizationTemplateId(policy.authorization_template_id)
        setCalendarId(policy.calendar_id)
        setSessionKind(policy.session_kind ?? 'regular')
        setLeadHours(String((policy.cancellation_lead_seconds ?? 86_400) / 3600))
        setCancellationEnabled(policy.cancellation_enabled ?? true)
        setEnabled(policy.enabled ?? true)
      }
    } else {
      syncedPolicyKey.current = ''
      setConsolidationTemplateId((current) =>
        runs.some((item) => item.consolidation_id === current)
          ? current
          : runs[0]?.consolidation_id ?? '',
      )
      setAuthorizationTemplateId((current) =>
        authorizations.some((item) => item.authorization_id === current)
          ? current
          : authorizations[0]?.authorization_id ?? '',
      )
      if (accountChanged) {
        setCalendarId('SIFMA_US')
        setSessionKind('regular')
        setLeadHours('24')
        setCancellationEnabled(true)
        setEnabled(true)
      }
    }
  }, [accountId, authorizations, policy, runs])

  const refresh = async (targetAccountId: string) => {
    await Promise.all([
      queryClient.invalidateQueries({
        queryKey: getGetDepositInvestmentPolicyQueryKey(
          targetAccountId ? { account_id: targetAccountId } : undefined,
        ),
      }),
      queryClient.invalidateQueries({
        queryKey: getListDepositInvestmentBatchesQueryKey(
          targetAccountId ? { account_id: targetAccountId, limit: 200 } : { limit: 200 },
        ),
      }),
    ])
  }

  async function savePolicy(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setMessage(null)
    const submittedAccountId = accountId
    const trimmedCalendarId = calendarId.trim()
    const trimmedLeadHours = leadHours.trim()
    const hours = Number(trimmedLeadHours)
    if (!submittedAccountId || !consolidationTemplateId || !authorizationTemplateId) {
      setError('Choose an account and both simulated pipeline templates.')
      return
    }
    if (!trimmedCalendarId) {
      setError('Exchange calendar ID is required.')
      return
    }
    if (!trimmedLeadHours || !Number.isFinite(hours) || hours < 0 || hours > 168) {
      setError('Cancellation lead must be between 0 and 168 hours.')
      return
    }
    const data: DepositInvestmentPolicyInputDTO = {
      environment: 'simulated',
      account_id: submittedAccountId,
      consolidation_template_id: consolidationTemplateId,
      authorization_template_id: authorizationTemplateId,
      calendar_id: trimmedCalendarId,
      session_kind: sessionKind,
      cancellation_lead_seconds: Math.round(hours * 3600),
      cancellation_enabled: cancellationEnabled,
      enabled,
    }
    try {
      const response = await putPolicy.mutateAsync({ data })
      if (currentAccountId.current !== submittedAccountId) return
      if (response.status !== 200) {
        setError(`Policy could not be saved (HTTP ${String(response.status)}).`)
        return
      }
      setMessage(`Saved policy version ${response.data.policy_version}.`)
      await refresh(submittedAccountId)
    } catch (cause) {
      if (currentAccountId.current !== submittedAccountId) return
      setError(cause instanceof Error ? cause.message : 'Policy could not be saved.')
    }
  }

  async function cancel(batchId: string) {
    setError(null)
    setMessage(null)
    const submittedAccountId = accountId
    try {
      const response = await cancelBatch.mutateAsync({ batchId })
      if (currentAccountId.current !== submittedAccountId) return
      if (response.status !== 200) {
        setError(`Batch could not be cancelled (HTTP ${String(response.status)}).`)
        return
      }
      setMessage(response.data.cancelled ? 'Deposit batch cancelled.' : 'Deposit batch was already cancelled.')
      await refresh(submittedAccountId)
    } catch (cause) {
      if (currentAccountId.current !== submittedAccountId) return
      setError(cause instanceof Error ? cause.message : 'Batch cancellation failed.')
    }
  }

  return (
    <section aria-labelledby="investing-title" className="space-y-4">
      <div>
        <h1 id="investing-title" className="text-2xl font-semibold">Investing</h1>
        <p className="mt-1 text-sm text-muted">
          Configure when settled deposit events enter the simulated investing pipeline.
        </p>
      </div>

      {queryError && (
        <Alert role="alert" variant="danger">
          Unable to load deposit investment data. Retry or check backend availability.
        </Alert>
      )}

      <WidgetCard title="Deposit investment policy" description="Each deposit keeps its ledger event identity. The scheduled plan is capped to queued deposits and reassessed with current data.">
        <form className="grid gap-4 md:grid-cols-2" onSubmit={savePolicy}>
          <label className="grid gap-1 text-sm">
            Simulated account
            <NativeSelect aria-label="Simulated account" value={accountId} onChange={(event) => setAccountId(event.target.value)}>
              <option value="">Choose an account</option>
              {accounts.map((item) => <option key={item.account_id} value={item.account_id}>{item.label} · {item.account_id}</option>)}
            </NativeSelect>
          </label>
          <label className="grid gap-1 text-sm">
            Consolidation template
            <NativeSelect aria-label="Consolidation template" value={consolidationTemplateId} onChange={(event) => setConsolidationTemplateId(event.target.value)}>
              <option value="">Choose a simulated run</option>
              {runs.map((item) => <option key={item.consolidation_id} value={item.consolidation_id}>{item.consolidation_id} · {item.selected_candidate}</option>)}
            </NativeSelect>
          </label>
          <label className="grid gap-1 text-sm">
            Authorization policy template
            <NativeSelect aria-label="Authorization policy template" value={authorizationTemplateId} onChange={(event) => setAuthorizationTemplateId(event.target.value)}>
              <option value="">Choose a simulated evaluation</option>
              {authorizations.map((item) => <option key={item.authorization_id} value={item.authorization_id}>{item.authorization_id} · {item.authorized ? 'authorized' : 'denied'}</option>)}
            </NativeSelect>
          </label>
          <label className="grid gap-1 text-sm">
            Exchange calendar ID
            <Input aria-label="Exchange calendar ID" value={calendarId} onChange={(event) => setCalendarId(event.target.value)} required />
          </label>
          <label className="grid gap-1 text-sm">
            Session window
            <NativeSelect aria-label="Session window" value={sessionKind} onChange={(event) => setSessionKind(event.target.value as DepositInvestmentPolicyInputDTOSessionKind)}>
              {SESSION_KINDS.map((kind) => <option key={kind} value={kind}>{kind.replaceAll('_', ' ')}</option>)}
            </NativeSelect>
          </label>
          <label className="grid gap-1 text-sm">
            Cancellation lead (hours)
            <Input aria-label="Cancellation lead (hours)" type="number" min="0" max="168" step="1" value={leadHours} onChange={(event) => setLeadHours(event.target.value)} />
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={cancellationEnabled} onChange={(event) => setCancellationEnabled(event.target.checked)} />
            Allow cancellation before the cutoff
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={enabled} onChange={(event) => setEnabled(event.target.checked)} />
            Queue eligible settled deposits
          </label>
          <div className="md:col-span-2">
            <Button type="submit" disabled={putPolicy.isPending || accounts.length === 0}>
              {putPolicy.isPending ? 'Saving…' : 'Save deposit policy'}
            </Button>
          </div>
        </form>
        {policy && <p className="mt-3 text-sm text-muted">Current policy version {policy.policy_version}, updated {new Date(policy.updated_at).toLocaleString()}.</p>}
        {message && <Alert className="mt-3" role="status">{message}</Alert>}
        {error && <Alert className="mt-3" role="alert" variant="danger">{error}</Alert>}
      </WidgetCard>

      <WidgetCard title="Pending runs and history" description="Scheduled runs can be cancelled before the stored cutoff. A run waiting for calendar coverage can be cancelled until a window is assigned.">
        {batches.length === 0 ? (
          <p className="text-sm text-muted">No deposit batches for this account yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <caption className="sr-only">Deposit investment batch history</caption>
              <thead><tr><th scope="col">Status</th><th scope="col">Queued</th><th scope="col">Window</th><th scope="col">Cancel cutoff</th><th scope="col">Deposits</th><th scope="col">Details</th><th scope="col">Action</th></tr></thead>
              <tbody>
                {batches.map((batch) => {
                  const canCancel = batch.cancellation_enabled && (
                    (batch.status === 'awaiting_reassessment' && batch.scheduled_for === null) ||
                    (batch.status === 'scheduled' && batch.cancellation_cutoff !== null && clockMs < Date.parse(batch.cancellation_cutoff))
                  )
                  return (
                    <tr key={batch.batch_id} className="border-t border-line align-top">
                      <td className="py-2">{batch.status.replaceAll('_', ' ')}</td>
                      <td className="py-2">{batch.queued_amount} {batch.currency}</td>
                      <td className="py-2">{formatWindow(batch.scheduled_for)}</td>
                      <td className="py-2">{formatWindow(batch.cancellation_cutoff)}</td>
                      <td className="py-2">{batch.deposit_event_ids.length}</td>
                      <td className="py-2">{batch.order_graph_id ?? (batch.last_refusal_codes.join(', ') || '—')}</td>
                      <td className="py-2">{canCancel ? <Button type="button" size="sm" variant="outline" disabled={cancelBatch.isPending} onClick={() => void cancel(batch.batch_id)}>Cancel</Button> : '—'}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </WidgetCard>
    </section>
  )
}

