import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { ProviderPoliciesSection } from './ProviderPoliciesSection'

afterEach(() => {
  cleanup()
})

const mockSetPinMutate = vi.fn()
const mockReplayMutate = vi.fn()
const mockEvaluatePolicyMutate = vi.fn()
const mockRefetchPin = vi.fn()
const mockRefetchEvaluations = vi.fn()

let mockPinData: { status: number; data: Record<string, unknown> } | undefined
let mockHealthData: { status: number; data: Record<string, unknown> } | undefined
let mockEvaluationsData: { status: number; data: Record<string, unknown>[] } | undefined

vi.mock('./generated/api', () => ({
  useListProviderTemplatePack: () => ({
    data: {
      status: 200,
      data: {
        pack_id: 'provider_templates_v1',
        version: '1.0.0',
        content_hash: 'a'.repeat(64),
        is_synthetic: true,
        providers: [
          {
            provider_id: 'alpaca_paper_v1',
            adapter_version: '1.0.0',
            display_name: 'Alpaca Paper',
            read_only: false,
            allowed_environments: ['simulated'],
            sync_modes: ['polling'],
            granted_operations: [
              'read_positions',
              'read_lots',
              'read_balances',
              'submit_order',
              'cancel_order',
              'liquidate',
            ],
            requests_per_minute: 60,
            burst_limit: 10,
            critical_reserve: 15,
            max_age_rebalance_s: 300,
            max_age_tax_lot_selection_s: 300,
            max_age_reporting_s: 86400,
            max_age_risk_check_s: 300,
          },
        ],
      },
    },
  }),
  useGetProviderAdapterPin: () => ({
    data: mockPinData,
    refetch: mockRefetchPin,
  }),
  useGetProviderAccountHealth: () => ({
    data: mockHealthData,
  }),
  useListProviderPolicyEvaluations: () => ({
    data: mockEvaluationsData,
    refetch: mockRefetchEvaluations,
  }),
  useSetProviderAdapterPin: () => ({
    mutateAsync: mockSetPinMutate,
    isPending: false,
  }),
  useRunProviderContractReplay: () => ({
    mutateAsync: mockReplayMutate,
    isPending: false,
  }),
  useEvaluateProviderPolicy: () => ({
    mutateAsync: mockEvaluatePolicyMutate,
    isPending: false,
  }),
}))

function renderSection(accountId: string, providerId = 'alpaca_paper_v1') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <ProviderPoliciesSection accountId={accountId} providerId={providerId} />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.clearAllMocks()
  mockPinData = undefined
  mockHealthData = {
    status: 200,
    data: {
      account_id: 'acct-1',
      provider_id: 'alpaca_paper_v1',
      outage_active: false,
      outage_reason: null,
      last_lots_as_of: null,
      stale_analytics: false,
      revoked_operations: [],
      rate_limit_used: 0,
      rate_limit_max: 60,
      rate_limit_critical_reserve: 15,
      updated_at: '2026-01-15T16:00:00Z',
    },
  }
  mockEvaluationsData = { status: 200, data: [] }
})

test('renders empty-state guidance when no account is selected', () => {
  renderSection('', '')
  expect(
    screen.getByText(/Select or create an account to inspect adapter pins/i),
  ).toBeTruthy()
})

test('renders pinned match, outage, stale, revoked op, and evaluation history rows', () => {
  mockPinData = {
    status: 200,
    data: {
      pin_id: 'pin-1',
      account_id: 'acct-1',
      provider_id: 'alpaca_paper_v1',
      pinned_version: '1.0.0',
      template_pack_hash: 'a'.repeat(64),
      pinned_by: 'operator',
      fixture_replay_hash: 'b'.repeat(64),
      pinned_at: '2026-01-15T16:00:00Z',
    },
  }
  mockHealthData = {
    status: 200,
    data: {
      account_id: 'acct-1',
      provider_id: 'alpaca_paper_v1',
      outage_active: true,
      outage_reason: 'simulated timeout',
      last_lots_as_of: null,
      stale_analytics: true,
      revoked_operations: ['submit_order'],
      rate_limit_used: 45,
      rate_limit_max: 60,
      rate_limit_critical_reserve: 15,
      updated_at: '2026-01-15T16:00:00Z',
    },
  }
  mockEvaluationsData = {
    status: 200,
    data: [
      {
        evaluation_id: 'ev-1',
        account_id: 'acct-1',
        provider_id: 'alpaca_paper_v1',
        template_version: '1.0.0',
        pinned_version: '1.0.0',
        operation: 'read_positions',
        decision_type: 'reporting',
        allowed: true,
        stale_analytics: true,
        refusal_codes: [],
        reasons: [],
        manual_fallback_guidance: null,
        sanitized_payload_hash: null,
        evaluated_at: '2026-01-15T16:00:00Z',
      },
      {
        evaluation_id: 'ev-2',
        account_id: 'acct-1',
        provider_id: 'alpaca_paper_v1',
        template_version: '1.0.0',
        pinned_version: '1.0.0',
        operation: 'submit_order',
        decision_type: 'rebalance',
        allowed: false,
        stale_analytics: true,
        refusal_codes: ['permission_revoked'],
        reasons: [],
        manual_fallback_guidance: 'Execute manually.',
        sanitized_payload_hash: null,
        evaluated_at: '2026-01-15T16:00:01Z',
      },
    ],
  }

  renderSection('acct-1')
  expect(screen.getByText('Pinned v1.0.0')).toBeTruthy()
  expect(screen.getByText('Outage active')).toBeTruthy()
  expect(screen.getByText('Stale analytics')).toBeTruthy()
  expect(screen.getByText('submit_order: revoked')).toBeTruthy()
  expect(screen.getByText('allowed')).toBeTruthy()
  expect(screen.getByText('refused')).toBeTruthy()
  expect(screen.getByText('permission_revoked')).toBeTruthy()
})

test('renders pin mismatch badge and handles failed pin, replay, and evaluate calls', async () => {
  mockPinData = {
    status: 200,
    data: {
      pin_id: 'pin-old',
      account_id: 'acct-1',
      provider_id: 'alpaca_paper_v1',
      pinned_version: '0.9.0',
      template_pack_hash: 'a'.repeat(64),
      pinned_by: 'operator',
      fixture_replay_hash: 'b'.repeat(64),
      pinned_at: '2026-01-15T16:00:00Z',
    },
  }
  mockSetPinMutate.mockResolvedValueOnce({ status: 422, data: {} })
  mockReplayMutate.mockRejectedValueOnce(new Error('network'))
  mockEvaluatePolicyMutate.mockRejectedValueOnce(new Error('boom'))

  renderSection('acct-1')
  expect(screen.getByText(/Pin mismatch \(v0\.9\.0 != v1\.0\.0\)/i)).toBeTruthy()

  fireEvent.click(screen.getByRole('button', { name: 'Pin current version' }))
  await waitFor(() => {
    expect(screen.getByText(/Unable to pin adapter version/i)).toBeTruthy()
  })

  mockSetPinMutate.mockRejectedValueOnce(new Error('fail'))
  fireEvent.click(screen.getByRole('button', { name: 'Pin current version' }))
  await waitFor(() => {
    expect(screen.getByText(/Pinning failed/i)).toBeTruthy()
  })

  fireEvent.click(screen.getByRole('button', { name: 'Run contract replay' }))
  await waitFor(() => {
    expect(screen.getByText(/Contract fixture replay failed to run/i)).toBeTruthy()
  })

  fireEvent.click(screen.getByRole('button', { name: 'Evaluate policy' }))
  await waitFor(() => {
    expect(screen.getByText(/Provider policy evaluation failed/i)).toBeTruthy()
  })
})

test('shows failed replay count and clears stale evaluation banner when account changes', async () => {
  mockEvaluatePolicyMutate.mockResolvedValueOnce({
    status: 200,
    data: {
      evaluation_id: 'ev-a',
      account_id: 'acct-1',
      provider_id: 'alpaca_paper_v1',
      template_version: '1.0.0',
      pinned_version: null,
      operation: 'read_positions',
      decision_type: 'reporting',
      allowed: true,
      stale_analytics: true,
      refusal_codes: [],
      reasons: [],
      manual_fallback_guidance: null,
      sanitized_payload_hash: null,
      evaluated_at: '2026-01-15T16:00:00Z',
    },
  })
  mockReplayMutate.mockResolvedValueOnce({
    status: 200,
    data: {
      fixture_pack_id: 'provider_contract_fixtures_v1',
      schema_version: '1.0',
      fixture_hash: 'c'.repeat(64),
      total: 16,
      passed: 15,
      failed: 1,
      all_passed: false,
      outcomes: [],
    },
  })

  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const { rerender } = render(
    <QueryClientProvider client={client}>
      <ProviderPoliciesSection accountId="acct-1" providerId="alpaca_paper_v1" />
    </QueryClientProvider>,
  )

  fireEvent.change(screen.getByLabelText('Policy operation'), {
    target: { value: 'read_positions' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Evaluate policy' }))
  await waitFor(() => {
    expect(screen.getByText(/Allowed — read_positions \(reporting\) · stale analytics/i)).toBeTruthy()
  })

  fireEvent.click(screen.getByRole('button', { name: 'Run contract replay' }))
  await waitFor(() => {
    expect(screen.getByText('15/16 passed')).toBeTruthy()
    expect(screen.getByText('1 failed')).toBeTruthy()
  })

  rerender(
    <QueryClientProvider client={client}>
      <ProviderPoliciesSection accountId="acct-2" providerId="alpaca_paper_v1" />
    </QueryClientProvider>,
  )
  await waitFor(() => {
    expect(screen.queryByText(/Allowed — read_positions/i)).toBeNull()
  })
})
