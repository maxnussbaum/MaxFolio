import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { InvestingPanel } from './InvestingPanel'

const mocks = vi.hoisted(() => ({
  cancel: vi.fn(),
  save: vi.fn(),
  batchStatus: 'scheduled' as string,
  scheduledFor: '2099-07-08T13:30:00Z' as string | null,
  cancellationCutoff: '2099-07-07T13:30:00Z' as string | null,
  emptyBatches: false,
}))

vi.mock('./generated/api', () => ({
  getGetDepositInvestmentPolicyQueryKey: () => ['deposit-policy'],
  getListDepositInvestmentBatchesQueryKey: () => ['deposit-batches'],
  useListAccounts: () => ({
    data: { status: 200, data: [{ account_id: 'acct-sim-1', environment: 'simulated', label: 'Paper account' }] },
  }),
  useListConsolidationRuns: () => ({
    data: { status: 200, data: [{ account_id: 'acct-sim-1', environment: 'simulated', consolidation_id: 'cons-1', selected_candidate: 'cash_only_deposit' }] },
  }),
  useListPlanAuthorizations: () => ({
    data: { status: 200, data: [{ account_id: 'acct-sim-1', environment: 'simulated', authorization_id: 'auth-1', authorized: true }] },
  }),
  useGetDepositInvestmentPolicy: () => ({
    data: { status: 200, data: [{ account_id: 'acct-sim-1', consolidation_template_id: 'cons-1', authorization_template_id: 'auth-1', calendar_id: 'SYNTH_EXCHANGE', session_kind: 'regular', cancellation_lead_seconds: 86400, cancellation_enabled: true, enabled: true, policy_version: 2, updated_at: '2026-07-01T12:00:00Z' }] },
  }),
  useListDepositInvestmentBatches: () => ({
    data: {
      status: 200,
      data: mocks.emptyBatches ? [] : [{
        account_id: 'acct-sim-1', batch_id: 'dib-1', calendar_hash: 'hash', calendar_id: 'SYNTH_EXCHANGE',
        cancellation_cutoff: mocks.cancellationCutoff, cancellation_enabled: true,
        created_at: '2099-07-06T13:00:00Z', currency: 'USD', deposit_event_ids: ['deposit-1', 'deposit-2'],
        environment: 'simulated', last_refusal_codes: [], order_graph_id: null, policy_version: 2,
        queued_amount: '250.00', scheduled_for: mocks.scheduledFor, status: mocks.batchStatus, updated_at: '2099-07-06T13:00:00Z',
      }],
    },
  }),
  usePutDepositInvestmentPolicy: () => ({ isPending: false, mutateAsync: mocks.save }),
  useCancelDepositInvestmentBatch: () => ({ isPending: false, mutateAsync: mocks.cancel }),
}))

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <InvestingPanel />
    </QueryClientProvider>,
  )
}

describe('InvestingPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.batchStatus = 'scheduled'
    mocks.scheduledFor = '2099-07-08T13:30:00Z'
    mocks.cancellationCutoff = '2099-07-07T13:30:00Z'
    mocks.emptyBatches = false
  })
  afterEach(cleanup)

  it('shows deposit policy, scheduled window, event count, and cancel action', () => {
    renderPanel()

    expect(screen.getByRole('heading', { name: 'Investing' })).toBeTruthy()
    expect(screen.getByLabelText('Cancellation lead (hours)')).toBeTruthy()
    expect(screen.getByText('250.00 USD')).toBeTruthy()
    expect(screen.getByText('2')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeTruthy()
  })

  it('cancels a batch and reports the saved state', async () => {
    mocks.cancel.mockResolvedValue({
      status: 200,
      data: {
        cancelled: true,
        batch: { batch_id: 'dib-1', status: 'cancelled' },
      },
    })
    renderPanel()
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    await waitFor(() => expect(mocks.cancel).toHaveBeenCalledWith({ batchId: 'dib-1' }))
    const status = await screen.findByRole('status')
    expect(status.textContent).toContain('Deposit batch cancelled.')
  })

  it('allows cancelling a batch while waiting for a covered calendar session', () => {
    mocks.batchStatus = 'awaiting_reassessment'
    mocks.scheduledFor = null
    mocks.cancellationCutoff = null

    renderPanel()

    expect(screen.getByRole('button', { name: 'Cancel' })).toBeTruthy()
  })

  it('saves a policy and refreshes the current account history', async () => {
    mocks.save.mockResolvedValue({
      status: 200,
      data: { policy_version: 3 },
    })
    renderPanel()
    fireEvent.click(screen.getByRole('button', { name: 'Save deposit policy' }))

    expect((await screen.findByRole('status')).textContent).toContain(
      'Saved policy version 3.',
    )
    expect(mocks.save).toHaveBeenCalledWith({
      data: expect.objectContaining({
        account_id: 'acct-sim-1',
        cancellation_lead_seconds: 86_400,
        cancellation_enabled: true,
        enabled: true,
      }),
    })
  })

  it('reports policy HTTP failures and thrown errors', async () => {
    mocks.save.mockResolvedValueOnce({ status: 503, data: {} })
    const { unmount } = renderPanel()
    fireEvent.click(screen.getByRole('button', { name: 'Save deposit policy' }))
    expect((await screen.findByRole('alert')).textContent).toContain(
      'Policy could not be saved (HTTP 503).',
    )

    unmount()
    mocks.save.mockRejectedValueOnce(new Error('network unavailable'))
    renderPanel()
    fireEvent.click(screen.getByRole('button', { name: 'Save deposit policy' }))
    expect((await screen.findByRole('alert')).textContent).toContain(
      'network unavailable',
    )
  })

  it('reports cancellation HTTP failures and thrown errors', async () => {
    mocks.cancel.mockResolvedValueOnce({ status: 409, data: {} })
    const { unmount } = renderPanel()
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect((await screen.findByRole('alert')).textContent).toContain(
      'Batch could not be cancelled (HTTP 409).',
    )

    unmount()
    mocks.cancel.mockRejectedValueOnce(new Error('cancel unavailable'))
    renderPanel()
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect((await screen.findByRole('alert')).textContent).toContain(
      'cancel unavailable',
    )
  })

  it('shows an empty state when there are no deposit batches', () => {
    mocks.emptyBatches = true
    renderPanel()

    expect(screen.getByText('No deposit batches for this account yet.')).toBeTruthy()
  })

  it('preserves user edits to an existing saved policy and submits the updated values', async () => {
    mocks.save.mockResolvedValue({
      status: 200,
      data: { policy_version: 3 },
    })
    renderPanel()

    const calendarInput = screen.getByLabelText('Exchange calendar ID') as HTMLInputElement
    const leadInput = screen.getByLabelText('Cancellation lead (hours)') as HTMLInputElement
    fireEvent.change(calendarInput, { target: { value: 'SIFMA_US' } })
    fireEvent.change(leadInput, { target: { value: '12' } })

    expect(calendarInput.value).toBe('SIFMA_US')
    expect(leadInput.value).toBe('12')

    fireEvent.click(screen.getByRole('button', { name: 'Save deposit policy' }))

    await waitFor(() =>
      expect(mocks.save).toHaveBeenCalledWith({
        data: expect.objectContaining({
          calendar_id: 'SIFMA_US',
          cancellation_lead_seconds: 43_200,
        }),
      }),
    )
  })

  it('rejects a whitespace-only exchange calendar ID', async () => {
    renderPanel()
    const calendarInput = screen.getByLabelText('Exchange calendar ID') as HTMLInputElement
    fireEvent.change(calendarInput, { target: { value: '   ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save deposit policy' }))

    expect((await screen.findByRole('alert')).textContent).toContain(
      'Exchange calendar ID is required.',
    )
    expect(mocks.save).not.toHaveBeenCalled()
  })

  it('rejects an empty cancellation lead instead of submitting 0', async () => {
    renderPanel()
    const leadInput = screen.getByLabelText('Cancellation lead (hours)') as HTMLInputElement
    fireEvent.change(leadInput, { target: { value: '' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save deposit policy' }))

    expect((await screen.findByRole('alert')).textContent).toContain(
      'Cancellation lead must be between 0 and 168 hours.',
    )
    expect(mocks.save).not.toHaveBeenCalled()
  })
})

