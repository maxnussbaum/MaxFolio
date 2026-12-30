import * as React from 'react'
import { Alert, Badge, Button, Input } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import {
  type OrderGraphDTO,
  useListOrderGraphs,
  useProposeOrderGraphReplan,
  useRunOrderGraphDst,
} from './generated/api'

function statusVariant(
  status: string,
): 'accent' | 'warning' | 'danger' | 'neutral' {
  switch (status) {
    case 'completed':
      return 'accent'
    case 'blocked_unknown':
      return 'danger'
    case 'reconciled':
    case 'partially_complete':
      return 'warning'
    default:
      return 'neutral'
  }
}

export function OrderGraphSection() {
  const graphsQuery = useListOrderGraphs({ limit: 50 }, { query: { retry: 1 } })
  const replanMutation = useProposeOrderGraphReplan()
  const dstMutation = useRunOrderGraphDst()

  const [seedInput, setSeedInput] = React.useState('42')
  const [message, setMessage] = React.useState<string | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const [dstReport, setDstReport] = React.useState<Record<string, unknown> | null>(null)

  const graphs = React.useMemo<OrderGraphDTO[]>(() => {
    const raw = graphsQuery.data?.data
    return Array.isArray(raw) ? raw : []
  }, [graphsQuery.data])

  const handleProposeReplan = React.useCallback(
    async (graph: OrderGraphDTO) => {
      setMessage(null)
      setError(null)
      try {
        await replanMutation.mutateAsync({
          graphId: graph.graph_id,
          data: {
            fence_token: graph.fencing_token,
            next_version: graph.plan_version + 1,
          },
        })
        setMessage(`Proposed remainder replan v${graph.plan_version + 1} for ${graph.graph_id}.`)
        await graphsQuery.refetch()
      } catch (err) {
        const status =
          err && typeof err === 'object' && 'response' in err
            ? (err as { response?: { status?: number } }).response?.status
            : undefined
        if (status === 409) {
          await graphsQuery.refetch()
          setError('Conflict: graph state was updated. Please retry with the latest fence token.')
          return
        }
        setError(err instanceof Error ? err.message : 'Failed to propose remainder replan')
      }
    },
    [graphsQuery, replanMutation],
  )

  const handleRunDst = React.useCallback(async () => {
    setMessage(null)
    setError(null)
    const trimmed = seedInput.trim()
    if (!/^\d+$/.test(trimmed)) {
      setError('Seed must be a non-negative integer.')
      return
    }
    const parsedSeed = Number(trimmed)
    if (!Number.isSafeInteger(parsedSeed)) {
      setError('Seed must be a non-negative safe integer.')
      return
    }
    try {
      const res = await dstMutation.mutateAsync({
        data: {
          seed: parsedSeed,
          drop_submit_bps: 5000,
          duplicate_fill_bps: 5000,
          cancel_partial_bps: 5000,
          stale_fence_attempt_bps: 5000,
        },
      })
      if (res.status === 200 && res.data) {
        setDstReport(res.data)
      } else {
        setError(`DST request returned status ${res.status}.`)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to run seeded order-graph DST')
    }
  }, [dstMutation, seedInput])

  return (
    <WidgetCard title="Durable Order Graphs (M10b)">
      <div className="flex flex-col gap-4">
        <p className="text-xs text-muted">
          Coordinates dependent and parallel branches, preserves reservations on unknown responses,
          and gates replans on reconciliation.
        </p>
        <div className="flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>DST seed</span>
            <Input
              aria-label="DST seed"
              value={seedInput}
              onChange={(e) => setSeedInput(e.target.value)}
            />
          </label>
          <Button
            type="button"
            variant="secondary"
            onClick={() => void handleRunDst()}
            disabled={dstMutation.isPending}
          >
            {dstMutation.isPending ? 'Running DST…' : 'Run seeded DST'}
          </Button>
        </div>

        {message ? <Alert variant="success">{message}</Alert> : null}
        {error ? <Alert variant="danger">{error}</Alert> : null}
        {graphsQuery.isError ? (
          <Alert variant="danger">Failed to load durable order graphs.</Alert>
        ) : null}

        {dstReport ? (
          <div
            className="rounded-md border border-border p-3 text-xs"
            data-testid="order-graph-dst-report"
          >
            <div className="flex items-center gap-2 font-medium">
              <span>DST Seed {String(dstReport.seed ?? '')}</span>
              <Badge variant={dstReport.passed ? 'accent' : 'danger'}>
                {dstReport.passed ? 'Passed' : 'Failed'}
              </Badge>
            </div>
            <p className="mt-1 text-muted">
              Dropped acks: {String(dstReport.submit_acks_dropped ?? 0)} · Blind retries blocked:{' '}
              {String(dstReport.blind_retries_blocked ?? 0)} · Fills deduped:{' '}
              {String(dstReport.fills_deduplicated ?? 0)} · Stale fences rejected:{' '}
              {String(dstReport.stale_fences_rejected ?? 0)}
            </p>
          </div>
        ) : null}

        {!graphsQuery.isError && graphs.length === 0 ? (
          <p className="text-xs text-muted">No durable order graphs recorded yet.</p>
        ) : (
          <div className="flex flex-col gap-3">
            {graphs.map((g) => (
              <div
                key={g.graph_id}
                className="flex flex-col gap-2 rounded-md border border-border p-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-medium">{g.graph_id}</span>
                    <Badge variant={statusVariant(g.status)}>{g.status}</Badge>
                    <Badge variant="neutral">{g.environment}</Badge>
                  </div>
                  <div className="flex items-center gap-2 text-muted">
                    <span>v{g.plan_version}</span>
                    <span>fence {g.fencing_token}</span>
                    <Button
                      type="button"
                      size="sm"
                      variant="secondary"
                      disabled={
                        g.status !== 'reconciled' ||
                        g.replan_proposal !== null ||
                        replanMutation.isPending
                      }
                      onClick={() => void handleProposeReplan(g)}
                    >
                      Propose remainder replan
                    </Button>
                  </div>
                </div>
                <p className="text-muted">
                  Ready orders:{' '}
                  {g.ready_order_ids.length > 0 ? g.ready_order_ids.join(', ') : 'none'}
                  {g.replan_proposal ? ' · Replan proposal attached' : ''}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </WidgetCard>
  )
}
