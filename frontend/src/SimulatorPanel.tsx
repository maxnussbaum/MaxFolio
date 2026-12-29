import * as React from 'react'
import { Alert, Badge, Button, Input, NativeSelect } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import {
  cancelSimulatorOrder,
  fillSimulatorOrder,
  initSimulatorAccount,
  listSimulatorEvents,
  listSimulatorOrders,
  reconcileSimulatorAccount,
  runSimulatorDst,
  submitSimulatorOrder,
  type SimAccountDTO,
  type SimDstReportDTO,
  type SimEventDTO,
  type SimOrderDTO,
} from './generated/api'

const DEFAULT_ACCOUNT_ID = 'sim-local-1'

function statusVariant(status: string): 'neutral' | 'accent' | 'warning' | 'danger' | 'outline' {
  if (status === 'filled') return 'accent'
  if (status === 'submitted_unknown' || status === 'rejected') return 'danger'
  if (status === 'partially_filled' || status === 'cancel_pending') return 'warning'
  if (status === 'canceled') return 'outline'
  return 'neutral'
}

export function SimulatorPanel() {
  const [account, setAccount] = React.useState<SimAccountDTO | null>(null)
  const [orders, setOrders] = React.useState<SimOrderDTO[]>([])
  const [events, setEvents] = React.useState<SimEventDTO[]>([])
  const [symbol, setSymbol] = React.useState('VTI')
  const [side, setSide] = React.useState<'buy' | 'sell'>('buy')
  const [orderType, setOrderType] = React.useState<'market' | 'limit'>('market')
  const [quantity, setQuantity] = React.useState('10')
  const [price, setPrice] = React.useState('100.00')
  const [faultMode, setFaultMode] = React.useState<
    'none' | 'drop_submit_response' | 'crash_after_accept'
  >('none')
  const [message, setMessage] = React.useState<string | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const [busy, setBusy] = React.useState(false)
  const [dstSeed, setDstSeed] = React.useState('42')
  const [dstOrderCount, setDstOrderCount] = React.useState('6')
  const [dstReorderFills, setDstReorderFills] = React.useState(true)
  const [dstApprovalChecks, setDstApprovalChecks] = React.useState(true)
  const [dstReport, setDstReport] = React.useState<SimDstReportDTO | null>(null)

  const refresh = React.useCallback(async () => {
    let failed = false
    const [ordRes, evRes] = await Promise.all([
      listSimulatorOrders({ account_id: DEFAULT_ACCOUNT_ID }).catch((err) => {
        console.error('simulator orders refresh failed', err)
        failed = true
        return null
      }),
      listSimulatorEvents({ account_id: DEFAULT_ACCOUNT_ID, limit: 20 }).catch((err) => {
        console.error('simulator events refresh failed', err)
        failed = true
        return null
      }),
    ])
    if (ordRes?.status === 200) {
      setOrders(ordRes.data)
    }
    if (evRes?.status === 200) {
      setEvents(evRes.data)
    }
    if (failed) {
      setError('Failed to refresh simulator data.')
    }
  }, [])

  React.useEffect(() => {
    void refresh()
  }, [refresh])

  async function handleInitAccount() {
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      const res = await initSimulatorAccount({
        account_id: DEFAULT_ACCOUNT_ID,
        currency: 'USD',
        initial_cash: '100000.00',
        seed: 42,
        reset: false,
      })
      if (res.status === 200) {
        setAccount(res.data)
        setMessage(`Simulated account ready (${res.data.currency} ${res.data.cash_balance}).`)
        await refresh()
      } else {
        setError('Unable to initialize simulated account.')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to initialize simulated account.')
    } finally {
      setBusy(false)
    }
  }

  async function handleSubmitOrder(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      const clientOrderId = `sim-ui-${crypto.randomUUID()}`
      const res = await submitSimulatorOrder({
        account_id: DEFAULT_ACCOUNT_ID,
        client_order_id: clientOrderId,
        instrument_id: `inst-${symbol.trim().toLowerCase()}`,
        symbol: symbol.trim().toUpperCase(),
        side,
        order_type: orderType,
        quantity: quantity.trim(),
        limit_price: orderType === 'limit' ? price.trim() : null,
        expected_price: price.trim(),
        fault_mode: faultMode,
      })
      if (res.status === 200) {
        setMessage(`Order ${res.data.order_id} submitted (${res.data.status}).`)
        await refresh()
      } else {
        setError('Order submission rejected.')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Order submission failed.')
    } finally {
      setBusy(false)
    }
  }

  async function handlePartialFill(order: SimOrderDTO) {
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      const res = await fillSimulatorOrder(order.order_id, {
        quantity: order.remaining_qty,
        price: order.limit_price ?? price.trim(),
        fee: '0.50',
      })
      if (res.status === 200) {
        setMessage(`Applied fill ${res.data.fill_id} for ${res.data.quantity} shares.`)
        await refresh()
      } else {
        setError('Fill rejected.')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Fill failed.')
    } finally {
      setBusy(false)
    }
  }

  async function handleCancelRemainder(order: SimOrderDTO) {
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      const res = await cancelSimulatorOrder(order.order_id, {})
      if (res.status === 200) {
        setMessage(
          `Canceled remainder (${res.data.canceled_remainder_qty} shares); confirmed fills preserved (${res.data.confirmed_filled_qty}).`,
        )
        await refresh()
      } else {
        setError('Cancel rejected.')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Cancel failed.')
    } finally {
      setBusy(false)
    }
  }

  async function handleReconcile() {
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      const res = await reconcileSimulatorAccount({ account_id: DEFAULT_ACCOUNT_ID })
      if (res.status === 200) {
        setAccount((prev) =>
          prev
            ? {
                ...prev,
                cash_balance: res.data.cash_balance,
                positions: res.data.positions,
              }
            : prev,
        )
        setMessage(
          `Reconciled simulated account: cash ${res.data.cash_balance}, trades ${res.data.trade_count}, recovered ${res.data.reconciled_order_ids.length} unknown order(s).`,
        )
        await refresh()
      } else {
        setError('Reconciliation failed.')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reconciliation failed.')
    } finally {
      setBusy(false)
    }
  }

  async function handleRunDst() {
    setBusy(true)
    setError(null)
    setMessage(null)
    try {
      const seedRaw = dstSeed.trim()
      const orderCountRaw = dstOrderCount.trim()
      if (!/^\d+$/.test(seedRaw)) {
        setError('DST seed must be a non-negative integer.')
        return
      }
      const seedNum = Number(seedRaw)
      if (!Number.isSafeInteger(seedNum) || seedNum < 0) {
        setError('DST seed must be a non-negative safe integer.')
        return
      }
      if (!/^\d+$/.test(orderCountRaw)) {
        setError('DST order count must be between 1 and 50.')
        return
      }
      const orderCountNum = Number(orderCountRaw)
      if (!Number.isSafeInteger(orderCountNum) || orderCountNum < 1 || orderCountNum > 50) {
        setError('DST order count must be between 1 and 50.')
        return
      }
      const res = await runSimulatorDst({
        seed: seedNum,
        order_count: orderCountNum,
        max_fills_per_order: 3,
        initial_cash: '200000.00',
        drop_submit_bps: 3500,
        drop_cancel_bps: 3000,
        duplicate_fill_bps: 4000,
        delay_fill_bps: 4000,
        crash_restart_bps: 3500,
        reorder_fills: dstReorderFills,
        include_approval_checks: dstApprovalChecks,
      })
      if (res.status === 200) {
        setDstReport(res.data)
        setMessage(
          res.data.passed
            ? `DST check passed for seed ${res.data.seed}: baseline and fault-injected balances match.`
            : `DST check failed for seed ${res.data.seed}.`,
        )
      } else {
        setError('DST check rejected.')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'DST check failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <WidgetCard
      title="Local Brokerage Simulator (Simulated)"
      description="Deterministic synthetic execution sandbox. No live credentials or brokerage authority."
    >
      <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="accent">SIMULATED</Badge>
          <Button size="sm" variant="outline" disabled={busy} onClick={() => void handleInitAccount()}>
            Init Account
          </Button>
          <Button size="sm" variant="secondary" disabled={busy} onClick={() => void handleReconcile()}>
            Reconcile
          </Button>
        </div>
        {account && (
          <p className="m-0 text-sm text-muted">
            Account <strong>{account.account_id}</strong> · Cash:{' '}
            <strong>
              {account.currency} {account.cash_balance}
            </strong>
          </p>
        )}

        {error && (
          <Alert variant="danger" title="Simulator error">
            {error}
          </Alert>
        )}
        {message && (
          <Alert variant="info" title="Simulator update">
            {message}
          </Alert>
        )}

        <form className="grid gap-3 sm:grid-cols-6" onSubmit={(e) => void handleSubmitOrder(e)}>
          <label className="flex flex-col gap-1 text-xs text-muted">
            Symbol
            <Input
              aria-label="Simulator symbol"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            Side
            <NativeSelect
              aria-label="Simulator side"
              value={side}
              onChange={(e) => setSide(e.target.value === 'sell' ? 'sell' : 'buy')}
            >
              <option value="buy">Buy</option>
              <option value="sell">Sell</option>
            </NativeSelect>
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            Type
            <NativeSelect
              aria-label="Simulator order type"
              value={orderType}
              onChange={(e) => setOrderType(e.target.value === 'limit' ? 'limit' : 'market')}
            >
              <option value="market">Market</option>
              <option value="limit">Limit</option>
            </NativeSelect>
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            Quantity
            <Input
              aria-label="Simulator quantity"
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            Price
            <Input
              aria-label="Simulator price"
              value={price}
              onChange={(e) => setPrice(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            Fault injection
            <NativeSelect
              aria-label="Simulator fault mode"
              value={faultMode}
              onChange={(e) => {
                const v = e.target.value
                if (v === 'drop_submit_response' || v === 'crash_after_accept') {
                  setFaultMode(v)
                } else {
                  setFaultMode('none')
                }
              }}
            >
              <option value="none">None</option>
              <option value="drop_submit_response">Drop Submit Ack</option>
              <option value="crash_after_accept">Crash After Accept</option>
            </NativeSelect>
          </label>
          <div className="sm:col-span-6">
            <Button type="submit" size="sm" disabled={busy}>
              Submit Synthetic Order
            </Button>
          </div>
        </form>

        {orders.length === 0 ? (
          <p className="m-0 text-sm text-muted">No simulated orders recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-line text-xs text-muted">
                  <th className="py-2 pr-3">Order</th>
                  <th className="py-2 pr-3">Symbol</th>
                  <th className="py-2 pr-3">Side</th>
                  <th className="py-2 pr-3">Qty (Filled / Rem)</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {orders.map((ord) => (
                  <tr key={ord.order_id} className="border-b border-line">
                    <td className="py-2 pr-3 font-mono text-xs">{ord.order_id}</td>
                    <td className="py-2 pr-3">{ord.symbol}</td>
                    <td className="py-2 pr-3 uppercase">{ord.side}</td>
                    <td className="py-2 pr-3">
                      {ord.ordered_qty} ({ord.filled_qty} / {ord.remaining_qty})
                    </td>
                    <td className="py-2 pr-3">
                      <Badge variant={statusVariant(ord.status)}>{ord.status}</Badge>
                    </td>
                    <td className="py-2 text-right">
                      <div className="inline-flex gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={
                            busy ||
                            ord.submission_unknown ||
                            ord.status === 'filled' ||
                            ord.status === 'canceled'
                          }
                          onClick={() => void handlePartialFill(ord)}
                        >
                          Partial Fill
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={
                            busy ||
                            ord.submission_unknown ||
                            ord.status === 'filled' ||
                            ord.status === 'canceled'
                          }
                          onClick={() => void handleCancelRemainder(ord)}
                        >
                          Cancel Remainder
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {events.length > 0 && (
          <div className="text-xs text-muted">
            Latest event: <strong>{events[0]?.event_type}</strong> (seq {events[0]?.sequence_no})
          </div>
        )}

        <div className="flex flex-col gap-3 border-t border-line pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="m-0 text-sm font-medium">Deterministic Simulation Test (DST)</h3>
              <p className="m-0 text-xs text-muted">
                Compare clean baseline vs fault-injected, reordered, restarted runs from a single
                seed.
              </p>
            </div>
            {dstReport && (
              <Badge variant={dstReport.passed ? 'accent' : 'danger'}>
                {dstReport.passed ? `PASS · seed ${dstReport.seed}` : `FAIL · seed ${dstReport.seed}`}
              </Badge>
            )}
          </div>
          <div className="grid gap-3 sm:grid-cols-4">
            <label className="flex flex-col gap-1 text-xs text-muted">
              Seed
              <Input
                aria-label="DST seed"
                value={dstSeed}
                onChange={(e) => setDstSeed(e.target.value)}
              />
            </label>
            <label className="flex flex-col gap-1 text-xs text-muted">
              Orders
              <Input
                aria-label="DST order count"
                value={dstOrderCount}
                onChange={(e) => setDstOrderCount(e.target.value)}
              />
            </label>
            <label className="flex items-center gap-2 self-end pb-2 text-xs text-muted">
              <input
                type="checkbox"
                aria-label="DST reorder fills"
                checked={dstReorderFills}
                onChange={(e) => setDstReorderFills(e.target.checked)}
              />
              Reorder fills
            </label>
            <label className="flex items-center gap-2 self-end pb-2 text-xs text-muted">
              <input
                type="checkbox"
                aria-label="DST include approval checks"
                checked={dstApprovalChecks}
                onChange={(e) => setDstApprovalChecks(e.target.checked)}
              />
              Approval checks
            </label>
          </div>
          <div>
            <Button size="sm" variant="secondary" disabled={busy} onClick={() => void handleRunDst()}>
              Run DST Check
            </Button>
          </div>
          {dstReport && (
            <div className="flex flex-col gap-2 text-xs text-muted">
              <p className="m-0">
                Cash parity: baseline <strong>{dstReport.baseline_cash}</strong> vs faulty{' '}
                <strong>{dstReport.faulty_cash}</strong> · Trades:{' '}
                <strong>
                  {dstReport.baseline_trade_count}/{dstReport.faulty_trade_count}
                </strong>
              </p>
              <p className="m-0">
                Faults exercised: {dstReport.submit_responses_dropped} submit drop(s),{' '}
                {dstReport.cancel_responses_dropped} cancel drop(s),{' '}
                {dstReport.fills_deduplicated} duplicate/delayed skipped,{' '}
                {dstReport.restarts_performed} restart(s), {dstReport.blind_retries_blocked} blind
                retry block(s), {dstReport.approval_rejections} approval rejection(s).
              </p>
              {dstReport.failure_reason && (
                <Alert variant="danger" title="DST parity mismatch">
                  {dstReport.failure_reason}
                </Alert>
              )}
            </div>
          )}
        </div>
      </div>
    </WidgetCard>
  )
}
