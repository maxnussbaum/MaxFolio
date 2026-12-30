import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PlanAuthorizationSection } from './PlanAuthorizationSection'

afterEach(cleanup)

const mockIssueMutateAsync = vi.fn()
const mockRevokeMutateAsync = vi.fn()
const mockAuthorizeMutateAsync = vi.fn()

vi.mock('./generated/api', () => ({
  useListPlanApprovals: () => ({
    data: {
      status: 200,
      data: [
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
      ],
    },
    refetch: vi.fn(),
  }),
  useListPlanAuthorizations: () => ({
    data: { status: 200, data: [] },
    refetch: vi.fn(),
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

describe('PlanAuthorizationSection', () => {
  it('renders authorization verdict with manual export manifest', async () => {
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
    expect(screen.getByRole('button', { name: 'Download export manifest' })).toBeTruthy()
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
        spendable_cash: '9500.00',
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
    expect(screen.getByText('global_emergency_stop_active')).toBeTruthy()
  })

  it('revokes an active approval from the table', async () => {
    mockRevokeMutateAsync.mockResolvedValueOnce({
      status: 200,
      data: {
        approval_id: 'apr-1',
        revoked: true,
      },
    })

    renderSection()
    fireEvent.click(screen.getByRole('button', { name: 'Revoke' }))

    await waitFor(() => {
      expect(mockRevokeMutateAsync).toHaveBeenCalledWith({
        approvalId: 'apr-1',
        data: expect.objectContaining({
          revoked_by: 'operator',
          reason: 'Revoked from Portfolio panel',
          revoked_at: expect.any(String),
        }),
      })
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
  })
})
