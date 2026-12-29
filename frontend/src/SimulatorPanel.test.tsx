import { fireEvent, render, screen, waitFor } from '@testing-library/react'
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
}))

import {
  cancelSimulatorOrder,
  fillSimulatorOrder,
  initSimulatorAccount,
  listSimulatorEvents,
  listSimulatorOrders,
  reconcileSimulatorAccount,
  submitSimulatorOrder,
} from './generated/api'

describe('SimulatorPanel', () => {
  beforeEach(() => {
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
})
