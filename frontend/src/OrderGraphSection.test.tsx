import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { OrderGraphSection } from './OrderGraphSection'

const mockRefetch = vi.fn()
const mockProposeMutate = vi.fn()
const mockDstMutate = vi.fn()

vi.mock('./generated/api', () => ({
  useListOrderGraphs: () => ({
    data: {
      status: 200,
      data: [
        {
          graph_id: 'graph-unknown-1',
          parent_graph_id: null,
          plan_authorization_id: 'auth-1',
          plan_hash: 'hash-1',
          plan_version: 1,
          environment: 'simulated',
          account_id: 'acct-sim-1',
          fencing_token: 2,
          status: 'blocked_unknown',
          ready_order_ids: ['ord-c'],
          state: {},
          replan_proposal: null,
          created_at: '2026-01-15T15:00:00Z',
          updated_at: '2026-01-15T15:00:05Z',
        },
        {
          graph_id: 'graph-reconciled-1',
          parent_graph_id: null,
          plan_authorization_id: 'auth-2',
          plan_hash: 'hash-2',
          plan_version: 1,
          environment: 'simulated',
          account_id: 'acct-sim-1',
          fencing_token: 3,
          status: 'reconciled',
          ready_order_ids: [],
          state: {},
          replan_proposal: null,
          created_at: '2026-01-15T15:00:00Z',
          updated_at: '2026-01-15T15:00:10Z',
        },
      ],
    },
    refetch: mockRefetch,
  }),
  useProposeOrderGraphReplan: () => ({
    mutateAsync: mockProposeMutate,
    isPending: false,
  }),
  useRunOrderGraphDst: () => ({
    mutateAsync: mockDstMutate,
    isPending: false,
  }),
}))

describe('OrderGraphSection', () => {
  afterEach(() => {
    cleanup()
  })

  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('disables replan for blocked_unknown and enables it for reconciled graphs', async () => {
    mockProposeMutate.mockResolvedValue({ status: 200, data: {} })
    render(<OrderGraphSection />)

    expect(screen.getByText('graph-unknown-1')).toBeTruthy()
    expect(screen.getByText('blocked_unknown')).toBeTruthy()
    expect(screen.getByText('graph-reconciled-1')).toBeTruthy()

    const buttons = screen.getAllByRole('button', { name: /propose remainder replan/i })
    expect((buttons[0] as HTMLButtonElement).disabled).toBe(true)
    expect((buttons[1] as HTMLButtonElement).disabled).toBe(false)

    fireEvent.click(buttons[1]!)
    await waitFor(() => {
      expect(mockProposeMutate).toHaveBeenCalledWith({
        graphId: 'graph-reconciled-1',
        data: { fence_token: 3, next_version: 2 },
      })
    })
  })

  it('runs seeded DST and displays the report', async () => {
    mockDstMutate.mockResolvedValue({
      status: 200,
      data: {
        seed: 42,
        passed: true,
        submit_acks_dropped: 1,
        blind_retries_blocked: 1,
        fills_deduplicated: 1,
        stale_fences_rejected: 1,
      },
    })
    render(<OrderGraphSection />)

    fireEvent.click(screen.getByRole('button', { name: /run seeded dst/i }))
    await waitFor(() => {
      expect(screen.getByTestId('order-graph-dst-report')).toBeTruthy()
    })
    expect(screen.getByText('Passed')).toBeTruthy()
  })

  it('rejects non-numeric seed input and surfaces non-200 DST responses', async () => {
    mockDstMutate.mockResolvedValue({ status: 503, data: null })
    render(<OrderGraphSection />)

    fireEvent.change(screen.getByLabelText('DST seed'), { target: { value: '42abc' } })
    fireEvent.click(screen.getByRole('button', { name: /run seeded dst/i }))
    expect(screen.getByText('Seed must be a non-negative integer.')).toBeTruthy()
    expect(mockDstMutate).not.toHaveBeenCalled()

    fireEvent.change(screen.getByLabelText('DST seed'), { target: { value: '42' } })
    fireEvent.click(screen.getByRole('button', { name: /run seeded dst/i }))
    await waitFor(() => {
      expect(screen.getByText('DST request returned status 503.')).toBeTruthy()
    })
  })
})
