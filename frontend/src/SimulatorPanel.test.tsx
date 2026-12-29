import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { SimulatorPanel } from './SimulatorPanel'

vi.mock('./generated/api', () => ({
  initSimulatorAccount: vi.fn(),
  listSimulatorOrders: vi.fn(),
  listSimulatorEvents: vi.fn(),
  submitSimulatorOrder: vi.fn(),
  fillSimulatorOrder: vi.fn(),
  cancelSimulatorOrder: vi.fn(),
  reconcileSimulatorAccount: vi.fn(),
  runSimulatorDst: vi.fn(),
}))

import {
  cancelSimulatorOrder,
  fillSimulatorOrder,
  initSimulatorAccount,
  listSimulatorEvents,
  listSimulatorOrders,
  reconcileSimulatorAccount,
  runSimulatorDst,
  submitSimulatorOrder,
} from './generated/api'

describe('SimulatorPanel', () => {
  beforeEach(() => {
    cleanup()
    vi.clearAllMocks()
    vi.mocked(listSimulatorOrders).mockResolvedValue({
      status: 200,
      data: [],
      headers: new Headers(),
    })
    vi.mocked(listSimulatorEvents).mockResolvedValue({
      status: 200,
      data: [],
      headers: new Headers(),
    })
  })

  it('initializes account, submits order, fills, cancels remainder, and reconciles', async () => {
    vi.mocked(initSimulatorAccount).mockResolvedValue({
      status: 200,
      data: {
        environment: 'simulated',
        account_id: 'sim-local-1',
        currency: 'USD',
        cash_balance: '100000.00',
        positions: {},
        seed: 42,
        sequence_no: 0,
        updated_at: '2026-01-15T15:00:00Z',
      },
      headers: new Headers(),
    })

    const createdOrder = {
      order_id: 'sim-ord-1',
      environment: 'simulated' as const,
      account_id: 'sim-local-1',
      sleeve_id: 'sleeve-default',
      decision_id: 'dec-sim-manual',
      client_order_id: 'sim-ui-1',
      instrument_id: 'inst-vti',
      symbol: 'VTI',
      side: 'buy' as const,
      order_type: 'market' as const,
      time_in_force: 'day' as const,
      ordered_qty: '10',
      filled_qty: '0',
      remaining_qty: '10',
      limit_price: null,
      status: 'accepted',
      provider_template_id: 'local_sim_v1',
      predicted_cost: {},
      realized_cost: null,
      depends_on: [],
      submission_unknown: false,
      updated_at: '2026-01-15T15:00:00Z',
    }
    vi.mocked(submitSimulatorOrder).mockResolvedValue({
      status: 200,
      data: createdOrder,
      headers: new Headers(),
    })
    vi.mocked(fillSimulatorOrder).mockResolvedValue({
      status: 200,
      data: {
        fill_id: 'sim-fill-1',
        order_id: 'sim-ord-1',
        sequence_no: 1,
        quantity: '5',
        price: '100.00',
        fee: '0.50',
        currency: 'USD',
        executed_at: '2026-01-15T15:01:00Z',
        idempotency_key: 'sim-ord-1:sim-fill-1',
        applied: true,
      },
      headers: new Headers(),
    })
    vi.mocked(cancelSimulatorOrder).mockResolvedValue({
      status: 200,
      data: {
        cancel_id: 'cxl-1',
        order_id: 'sim-ord-1',
        status: 'canceled',
        confirmed_filled_qty: '5',
        canceled_remainder_qty: '5',
        resolved_at: '2026-01-15T15:02:00Z',
      },
      headers: new Headers(),
    })
    vi.mocked(reconcileSimulatorAccount).mockResolvedValue({
      status: 200,
      data: {
        account_id: 'sim-local-1',
        environment: 'simulated',
        reconciled_order_ids: [],
        cash_balance: '99499.50',
        positions: { 'inst-vti': '5' },
        trade_count: 1,
        as_of: '2026-01-15T15:03:00Z',
      },
      headers: new Headers(),
    })

    render(<SimulatorPanel />)
    expect(screen.getByText('SIMULATED')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Init Account' }))
    await waitFor(() => {
      expect(screen.getByText(/Simulated account ready/)).toBeTruthy()
    })

    vi.mocked(listSimulatorOrders).mockResolvedValue({
      status: 200,
      data: [createdOrder],
      headers: new Headers(),
    })

    fireEvent.click(screen.getByRole('button', { name: 'Submit Synthetic Order' }))
    await waitFor(() => {
      expect(screen.getByText('sim-ord-1')).toBeTruthy()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Partial Fill' }))
    await waitFor(() => {
      expect(screen.getByText(/Applied fill sim-fill-1/)).toBeTruthy()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Cancel Remainder' }))
    await waitFor(() => {
      expect(screen.getByText(/Canceled remainder/)).toBeTruthy()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Reconcile' }))
    await waitFor(() => {
      expect(screen.getByText(/Reconciled simulated account/)).toBeTruthy()
    })
  })

  it('covers form controls, status badges, events, and error paths', async () => {
    const baseOrder = {
      order_id: 'sim-ord-1',
      environment: 'simulated' as const,
      account_id: 'sim-local-1',
      sleeve_id: 'sleeve-default',
      decision_id: 'dec-sim-manual',
      client_order_id: 'sim-ui-1',
      instrument_id: 'inst-vti',
      symbol: 'VTI',
      side: 'buy' as const,
      order_type: 'limit' as const,
      time_in_force: 'day' as const,
      ordered_qty: '10',
      filled_qty: '5',
      remaining_qty: '5',
      limit_price: '101.00',
      status: 'partially_filled',
      provider_template_id: 'local_sim_v1',
      predicted_cost: {},
      realized_cost: null,
      depends_on: [],
      submission_unknown: false,
      updated_at: '2026-01-15T15:00:00Z',
    }
    vi.mocked(listSimulatorOrders).mockResolvedValue({
      status: 200,
      data: [
        baseOrder,
        { ...baseOrder, order_id: 'sim-ord-2', status: 'filled', remaining_qty: '0' },
        { ...baseOrder, order_id: 'sim-ord-3', status: 'submitted_unknown', submission_unknown: true },
        { ...baseOrder, order_id: 'sim-ord-4', status: 'canceled' },
      ],
      headers: new Headers(),
    })
    vi.mocked(listSimulatorEvents).mockResolvedValue({
      status: 200,
      data: [
        {
          event_id: 'ev-1',
          environment: 'simulated',
          account_id: 'sim-local-1',
          order_id: 'sim-ord-1',
          event_type: 'fill_applied',
          sequence_no: 2,
          detail: {},
          recorded_at: '2026-01-15T15:01:00Z',
        },
      ],
      headers: new Headers(),
    })
    vi.mocked(initSimulatorAccount).mockRejectedValueOnce(new Error('init boom'))
    vi.mocked(submitSimulatorOrder).mockRejectedValueOnce(new Error('submit boom'))
    vi.mocked(fillSimulatorOrder).mockRejectedValueOnce(new Error('fill boom'))
    vi.mocked(cancelSimulatorOrder).mockRejectedValueOnce(new Error('cancel boom'))
    vi.mocked(reconcileSimulatorAccount).mockRejectedValueOnce(new Error('reconcile boom'))

    render(<SimulatorPanel />)
    await waitFor(() => {
      expect(screen.getByText(/fill_applied/)).toBeTruthy()
    })

    fireEvent.change(screen.getByLabelText('Simulator symbol'), { target: { value: 'BND' } })
    fireEvent.change(screen.getByLabelText('Simulator side'), { target: { value: 'sell' } })
    fireEvent.change(screen.getByLabelText('Simulator order type'), { target: { value: 'limit' } })
    fireEvent.change(screen.getByLabelText('Simulator quantity'), { target: { value: '2' } })
    fireEvent.change(screen.getByLabelText('Simulator price'), { target: { value: '75.00' } })
    fireEvent.change(screen.getByLabelText('Simulator fault mode'), {
      target: { value: 'crash_after_accept' },
    })
    fireEvent.change(screen.getByLabelText('Simulator fault mode'), {
      target: { value: 'none' },
    })

    fireEvent.click(screen.getByRole('button', { name: 'Init Account' }))
    await waitFor(() => expect(screen.getByText('init boom')).toBeTruthy())

    fireEvent.click(screen.getByRole('button', { name: 'Submit Synthetic Order' }))
    await waitFor(() => expect(screen.getByText('submit boom')).toBeTruthy())

    fireEvent.click(screen.getAllByRole('button', { name: 'Partial Fill' })[0]!)
    await waitFor(() => expect(screen.getByText('fill boom')).toBeTruthy())

    fireEvent.click(screen.getAllByRole('button', { name: 'Cancel Remainder' })[0]!)
    await waitFor(() => expect(screen.getByText('cancel boom')).toBeTruthy())

    fireEvent.click(screen.getByRole('button', { name: 'Reconcile' }))
    await waitFor(() => expect(screen.getByText('reconcile boom')).toBeTruthy())
  })

  it('runs a seeded DST check and renders pass and reproducing-seed failure states', async () => {
    vi.mocked(runSimulatorDst)
      .mockResolvedValueOnce({
        status: 200,
        data: {
          seed: 777,
          passed: true,
          orders_submitted: 6,
          fills_attempted: 12,
          fills_applied: 12,
          fills_deduplicated: 4,
          delayed_flushed: 3,
          submit_responses_dropped: 2,
          cancel_responses_dropped: 1,
          restarts_performed: 3,
          blind_retries_blocked: 4,
          approval_rejections: 4,
          baseline_cash: '195000.25',
          faulty_cash: '195000.25',
          baseline_positions: { 'inst-vti': '20' },
          faulty_positions: { 'inst-vti': '20' },
          baseline_filled_qty: { 'dst-ord-1': '5' },
          faulty_filled_qty: { 'dst-ord-1': '5' },
          baseline_trade_count: 12,
          faulty_trade_count: 12,
          fault_event_count: 9,
          steps: [],
          failure_reason: null,
        },
        headers: new Headers(),
      })
      .mockResolvedValueOnce({
        status: 200,
        data: {
          seed: 999,
          passed: false,
          orders_submitted: 6,
          fills_attempted: 12,
          fills_applied: 11,
          fills_deduplicated: 4,
          delayed_flushed: 2,
          submit_responses_dropped: 2,
          cancel_responses_dropped: 1,
          restarts_performed: 3,
          blind_retries_blocked: 4,
          approval_rejections: 4,
          baseline_cash: '195000.25',
          faulty_cash: '195100.25',
          baseline_positions: { 'inst-vti': '20' },
          faulty_positions: { 'inst-vti': '19' },
          baseline_filled_qty: { 'dst-ord-1': '5' },
          faulty_filled_qty: { 'dst-ord-1': '4' },
          baseline_trade_count: 12,
          faulty_trade_count: 11,
          fault_event_count: 9,
          steps: [],
          failure_reason: 'seed=999: cash mismatch: baseline=195000.25, faulty=195100.25',
        },
        headers: new Headers(),
      })

    render(<SimulatorPanel />)
    fireEvent.change(screen.getByLabelText('DST seed'), { target: { value: '777' } })
    fireEvent.click(screen.getByRole('button', { name: 'Run DST Check' }))

    await waitFor(() => {
      expect(screen.getByText('PASS · seed 777')).toBeTruthy()
      expect(screen.getAllByText(/195000\.25/)).toHaveLength(2)
    })

    fireEvent.change(screen.getByLabelText('DST seed'), { target: { value: '999' } })
    fireEvent.click(screen.getByRole('button', { name: 'Run DST Check' }))

    await waitFor(() => {
      expect(screen.getByText('FAIL · seed 999')).toBeTruthy()
      expect(screen.getByText(/seed=999: cash mismatch/)).toBeTruthy()
    })
  })
})
