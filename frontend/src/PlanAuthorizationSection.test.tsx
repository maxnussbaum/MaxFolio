import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PlanAuthorizationSection } from './PlanAuthorizationSection'

afterEach(cleanup)

const mockIssueMutateAsync = vi.fn()
const mockRevokeMutateAsync = vi.fn()
const mockAuthorizeMutateAsync = vi.fn()
const mockRefetchApprovals = vi.fn().mockResolvedValue(undefined)
const mockRefetchAuths = vi.fn().mockResolvedValue(undefined)

let mockApprovalsData = [
  {
    approval_id: 'apr-1',
    plan_hash: 'sha256:demo-plan',
    policy_version: 'auth_v1',
    policy_hash: 'sha256:demo-policy',
    environment: 'simulated',
    account_id: 'acct-sim-1',
    approved_by: 'operator',
    approval_kind: 'manual_plan',
    approved_at: '2026-01-15T15:00:00Z',
    expires_at: '2026-01-15T15:30:00Z',
    revoked: false,
    created_at: '2026-01-15T15:00:00Z',
  },
  {
    approval_id: 'apr-2',
    plan_hash: 'sha256:demo-plan-2',
    policy_version: 'auth_v1',
    policy_hash: 'sha256:demo-policy',
    environment: 'simulated',
    account_id: 'acct-sim-1',
    approved_by: 'operator',
    approval_kind: 'manual_plan',
    approved_at: '2026-01-15T15:00:00Z',
    expires_at: '2026-01-15T15:30:00Z',
    revoked: true,
    created_at: '2026-01-15T15:00:00Z',
  },
]

let mockAuthorizationsData = [
  {
    authorization_id: 'auth-sum-1',
    consolidation_id: 'cons-demo-1',
    plan_hash: 'sha256:demo-plan',
    approval_id: 'apr-1',
    policy_version: 'auth_v1',
    policy_hash: 'sha256:demo-policy',
    environment: 'simulated',
    account_id: 'acct-sim-1',
    authorized: true,
    refusal_codes: [] as string[],
    created_at: '2026-01-15T15:05:00Z',
  },
  {
    authorization_id: 'auth-sum-2',
    consolidation_id: 'cons-demo-1',
    plan_hash: 'sha256:demo-plan',
    approval_id: 'apr-2',
    policy_version: 'auth_v1',
    policy_hash: 'sha256:demo-policy',
    environment: 'simulated',
    account_id: 'acct-sim-1',
    authorized: false,
    refusal_codes: ['global_emergency_stop_active'],
    created_at: '2026-01-15T15:06:00Z',
  },
]

vi.mock('./generated/api', () => ({
  useListPlanApprovals: () => ({
    data: { status: 200, data: mockApprovalsData },
    refetch: mockRefetchApprovals,
  }),
  useListPlanAuthorizations: () => ({
    data: { status: 200, data: mockAuthorizationsData },
    refetch: mockRefetchAuths,
  }),
  useIssuePlanApproval: () => ({
    mutateAsync: mockIssueMutateAsync,
    isPending: false,
  }),
  useRevokePlanApproval: () => ({
    mutateAsync: mockRevokeMutateAsync,
    isPending: false,
  }),
  useAuthorizePlan: () => ({
    mutateAsync: mockAuthorizeMutateAsync,
    isPending: false,
  }),
}))

function renderSection() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <PlanAuthorizationSection />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.clearAllMocks()
  mockApprovalsData = [mockApprovalsData[0], mockApprovalsData[1]]
  mockAuthorizationsData = [mockAuthorizationsData[0], mockAuthorizationsData[1]]
})

describe('PlanAuthorizationSection', () => {
  it('renders authorization verdict with manual export manifest and triggers download', async () => {
    const createObjectURL = vi.fn().mockReturnValue('blob:mock-url')
    const revokeObjectURL = vi.fn()
    vi.stubGlobal('URL', { ...URL, createObjectURL, revokeObjectURL })

    mockAuthorizeMutateAsync.mockResolvedValueOnce({
      status: 200,
      data: {
        authorized: true,
        authorization_id: 'auth-ok-1',
        plan_hash: 'sha256:demo-plan',
        policy_version: 'auth_v1',
        policy_hash: 'sha256:demo-policy',
        environment: 'simulated',
        account_id: 'acct-sim-1',
        evaluated_at: '2026-01-15T15:05:00Z',
        refusal_codes: [],
        refusals: [],
        spendable_cash: '9500.00',
        total_buy_notional: '0',
        total_turnover_notional: '0',
        manual_export: {
          schema_version: 'plan_auth_v1',
          authorization_id: 'auth-ok-1',
          consolidation_id: 'cons-demo-1',
          plan_hash: 'sha256:demo-plan',
          policy_version: 'auth_v1',
          policy_hash: 'sha256:demo-policy',
          environment: 'simulated',
          account_id: 'acct-sim-1',
          evaluated_at: '2026-01-15T15:05:00Z',
          orders: [],
          export_hash: 'sha256:export-123',
        },
      },
    })

    renderSection()
    fireEvent.click(screen.getByRole('button', { name: 'Authorize plan' }))

    await waitFor(() => {
      expect(screen.getByText('AUTHORIZED')).toBeTruthy()
    })
    expect(screen.getByText(/sha256:export-123/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Download export manifest' }))
    expect(createObjectURL).toHaveBeenCalledTimes(1)
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:mock-url')
    vi.unstubAllGlobals()
  })

  it('renders precedence-ordered refusals when authorization fails closed', async () => {
    mockAuthorizeMutateAsync.mockResolvedValueOnce({
      status: 200,
      data: {
        authorized: false,
        authorization_id: 'auth-fail-1',
        plan_hash: 'sha256:demo-plan',
        policy_version: 'auth_v1',
        policy_hash: 'sha256:demo-policy',
        environment: 'simulated',
        account_id: 'acct-sim-1',
        evaluated_at: '2026-01-15T15:05:00Z',
        refusal_codes: ['global_emergency_stop_active'],
        refusals: [
          {
            code: 'global_emergency_stop_active',
            precedence: 'emergency_stop',
            requirement_id: 'Q165',
            message: 'global emergency stop is active',
          },
        ],
        spendable_cash: null,
        total_buy_notional: '0',
        total_turnover_notional: '0',
        manual_export: null,
      },
    })

    renderSection()
    fireEvent.click(screen.getByRole('button', { name: 'Authorize plan' }))

    await waitFor(() => {
      expect(screen.getByText('REFUSED')).toBeTruthy()
    })
    expect(screen.getByText('emergency_stop')).toBeTruthy()
    expect(screen.getAllByText('global_emergency_stop_active').length).toBeGreaterThanOrEqual(2)
  })

  it('issues, revokes, and handles non-200 and thrown API errors across all mutations', async () => {
    renderSection()

    // Edit form fields and checkboxes
    fireEvent.change(screen.getByLabelText('Consolidation ID'), { target: { value: 'cons-2' } })
    fireEvent.change(screen.getByLabelText('Plan hash'), { target: { value: 'sha256:p2' } })
    fireEvent.change(screen.getByLabelText('Account ID'), { target: { value: 'acct-2' } })
    fireEvent.change(screen.getByLabelText('Policy version'), { target: { value: 'auth_v2' } })
    fireEvent.change(screen.getByLabelText('Policy hash'), { target: { value: 'sha256:pol2' } })
    fireEvent.change(screen.getByLabelText('Approval ID'), { target: { value: 'apr-x' } })
    fireEvent.change(screen.getByLabelText('Protected symbols'), { target: { value: 'VTI, BND' } })
    fireEvent.change(screen.getByLabelText('Max price age seconds'), { target: { value: '0' } })
    fireEvent.change(screen.getByLabelText('Max price jump bps'), { target: { value: '0' } })
    for (const cb of screen.getAllByRole('checkbox')) {
      fireEvent.click(cb)
    }

    // Issue success
    mockIssueMutateAsync.mockResolvedValueOnce({ status: 200, data: { approval_id: 'apr-new' } })
    fireEvent.click(screen.getByRole('button', { name: 'Issue approval' }))
    await waitFor(() => {
      expect(screen.getByText('Issued immutable approval apr-new.')).toBeTruthy()
    })

    // Issue non-200
    mockIssueMutateAsync.mockResolvedValueOnce({ status: 409, data: {} })
    fireEvent.click(screen.getByRole('button', { name: 'Issue approval' }))
    await waitFor(() => {
      expect(screen.getByText('Failed to issue approval (HTTP 409).')).toBeTruthy()
    })

    // Issue thrown response detail (string & object)
    mockIssueMutateAsync.mockRejectedValueOnce({ response: { data: { detail: 'conflict detail' } } })
    fireEvent.click(screen.getByRole('button', { name: 'Issue approval' }))
    await waitFor(() => {
      expect(screen.getByText('conflict detail')).toBeTruthy()
    })

    // Revoke success
    mockRevokeMutateAsync.mockResolvedValueOnce({ status: 200, data: { approval_id: 'apr-1', revoked: true } })
    fireEvent.click(screen.getByRole('button', { name: 'Revoke' }))
    await waitFor(() => {
      expect(screen.getByText('Revoked approval apr-1.')).toBeTruthy()
    })

    // Revoke non-200
    mockRevokeMutateAsync.mockResolvedValueOnce({ status: 404, data: {} })
    fireEvent.click(screen.getByRole('button', { name: 'Revoke' }))
    await waitFor(() => {
      expect(screen.getByText('Failed to revoke approval (HTTP 404).')).toBeTruthy()
    })

    // Revoke thrown Error
    mockRevokeMutateAsync.mockRejectedValueOnce(new Error('network down'))
    fireEvent.click(screen.getByRole('button', { name: 'Revoke' }))
    await waitFor(() => {
      expect(screen.getByText('network down')).toBeTruthy()
    })

    // Authorize non-200
    mockAuthorizeMutateAsync.mockResolvedValueOnce({ status: 422, data: {} })
    fireEvent.click(screen.getByRole('button', { name: 'Authorize plan' }))
    await waitFor(() => {
      expect(screen.getByText('Plan authorization failed (HTTP 422).')).toBeTruthy()
    })

    // Authorize thrown object detail & unknown error
    mockAuthorizeMutateAsync.mockRejectedValueOnce({ response: { data: { detail: { code: 'bad' } } } })
    fireEvent.click(screen.getByRole('button', { name: 'Authorize plan' }))
    await waitFor(() => {
      expect(screen.getByText('{"code":"bad"}')).toBeTruthy()
    })

    mockAuthorizeMutateAsync.mockRejectedValueOnce('unknown')
    fireEvent.click(screen.getByRole('button', { name: 'Authorize plan' }))
    await waitFor(() => {
      expect(screen.getByText('Plan authorization request failed')).toBeTruthy()
    })
  })

  it('rejects invalid numeric policy input instead of widening defaults', async () => {
    mockAuthorizeMutateAsync.mockClear()
    renderSection()
    fireEvent.change(screen.getByLabelText('Max price age seconds'), {
      target: { value: 'abc' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Authorize plan' }))

    await waitFor(() => {
      expect(screen.getByText('Max price age (s) must be a non-negative integer.')).toBeTruthy()
    })
    expect(mockAuthorizeMutateAsync).not.toHaveBeenCalled()

    fireEvent.change(screen.getByLabelText('Max price age seconds'), {
      target: { value: '0' },
    })
    fireEvent.change(screen.getByLabelText('Max price jump bps'), {
      target: { value: '-5' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Authorize plan' }))
    await waitFor(() => {
      expect(screen.getByText('Max price jump (bps) must be a non-negative integer.')).toBeTruthy()
    })
    expect(mockAuthorizeMutateAsync).not.toHaveBeenCalled()
  })
})
