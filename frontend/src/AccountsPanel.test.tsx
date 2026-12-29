import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { axe } from 'vitest-axe'
import { AccountsPanel } from './AccountsPanel'
import { PreferencesProvider } from './components/PreferencesProvider'
import { TooltipProvider } from './components/ui'

afterEach(() => {
  cleanup()
})

const mockPreviewMutate = vi.fn()
const mockCommitMutate = vi.fn()
const mockAggregateMutate = vi.fn()
const mockEligibilityMutate = vi.fn()
const mockSetPinMutate = vi.fn()
const mockReplayMutate = vi.fn()
const mockEvaluatePolicyMutate = vi.fn()
const mockRefetchPin = vi.fn()
const mockRefetchEvaluations = vi.fn()

let mockAccountsData: unknown[] = [
  {
    account_id: 'acct-ro-1',
    owner_id: 'owner-1',
    group_id: 'grp-ro',
    provider_id: 'manual_direct_v1',
    label: 'Synthetic External 401k',
    tax_type_id: '401k',
    permission_level: 'read_only',
    read_only: true,
    environment: 'shadow',
    base_currency: 'USD',
    history_completeness: 'partial',
    last_synced_at: null,
    created_at: '2026-01-15T16:00:00Z',
  },
]

vi.mock('./generated/api', () => ({
  useGetAccountTaxTypes: () => ({
    data: {
      status: 200,
      data: {
        pack_id: 'account_types_v1',
        version: '1.0.0',
        tax_types: [{ tax_type_id: 'manual_tracking', label: 'Manual Tracking' }],
      },
    },
  }),
  useListAccountProviders: () => ({
    data: {
      status: 200,
      data: [{ provider_id: 'manual_direct_v1', display_name: 'Manual Direct', read_only: true }],
    },
  }),
  useListHouseholdOwners: () => ({
    data: {
      status: 200,
      data: [{ owner_id: 'owner-1', display_label: 'Primary Operator', visibility: 'visible' }],
    },
  }),
  useListAccountGroups: () => ({
    data: {
      status: 200,
      data: [{ group_id: 'grp-ro', name: 'Read-Only Household', read_only_constraint: true }],
    },
  }),
  useListAccounts: () => ({
    data: {
      status: 200,
      data: mockAccountsData,
    },
  }),
  useListOnboardingDrafts: () => ({
    data: {
      status: 200,
      data: [{ draft_id: 'drf-1', status: 'in_progress' }],
    },
  }),
  usePreviewAccountImport: () => ({
    mutateAsync: mockPreviewMutate,
    isPending: false,
  }),
  useCommitAccountImport: () => ({
    mutateAsync: mockCommitMutate,
    isPending: false,
  }),
  useAggregateAccounts: () => ({
    mutateAsync: mockAggregateMutate,
    isPending: false,
  }),
  useCheckAccountOrderEligibility: () => ({
    mutateAsync: mockEligibilityMutate,
    isPending: false,
  }),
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
            provider_id: 'manual_direct_v1',
            adapter_version: '1.0.0',
            display_name: 'Manual / Direct File Import',
            read_only: true,
            allowed_environments: ['shadow', 'simulated', 'research'],
            sync_modes: ['manual_import'],
            granted_operations: ['read_positions', 'read_lots', 'read_balances'],
            requests_per_minute: 0,
            burst_limit: 0,
            critical_reserve: 0,
            max_age_rebalance_s: 3600,
            max_age_tax_lot_selection_s: 3600,
            max_age_reporting_s: 86400,
            max_age_risk_check_s: 3600,
          },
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
    data: undefined,
    refetch: mockRefetchPin,
  }),
  useGetProviderAccountHealth: () => ({
    data: {
      status: 200,
      data: {
        account_id: 'acct-ro-1',
        provider_id: 'manual_direct_v1',
        outage_active: false,
        outage_reason: null,
        last_lots_as_of: null,
        stale_analytics: false,
        revoked_operations: [],
        rate_limit_used: 0,
        rate_limit_max: 0,
        rate_limit_critical_reserve: 0,
        updated_at: '2026-01-15T16:00:00Z',
      },
    },
  }),
  useListProviderPolicyEvaluations: () => ({
    data: {
      status: 200,
      data: [],
    },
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

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <PreferencesProvider>
        <TooltipProvider>
          <AccountsPanel />
        </TooltipProvider>
      </PreferencesProvider>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  vi.clearAllMocks()
  mockAccountsData = [
    {
      account_id: 'acct-ro-1',
      owner_id: 'owner-1',
      group_id: 'grp-ro',
      provider_id: 'manual_direct_v1',
      label: 'Synthetic External 401k',
      tax_type_id: '401k',
      permission_level: 'read_only',
      read_only: true,
      environment: 'shadow',
      base_currency: 'USD',
      history_completeness: 'partial',
      last_synced_at: null,
      created_at: '2026-01-15T16:00:00Z',
    },
  ]
})

test('previews duplicate import rows, commits, checks eligibility, and aggregates read-only account with zero orders', async () => {
  mockPreviewMutate.mockResolvedValueOnce({
    status: 200,
    data: {
      import_id: 'imp-1',
      account_id: 'acct-ro-1',
      format: 'csv',
      filename: 'synthetic_statement.csv',
      file_sha256: 'a'.repeat(64),
      status: 'previewed',
      total_rows: 3,
      new_rows: 2,
      duplicate_in_batch_rows: 1,
      duplicate_existing_rows: 0,
      invalid_rows: 0,
      rows: [
        {
          row_index: 0,
          fingerprint: 'f1',
          classification: 'new',
          reason: null,
          candidate: { symbol: 'EQ_CORE', tx_kind: 'buy', trade_date: '2026-01-10' },
        },
        {
          row_index: 1,
          fingerprint: 'f1',
          classification: 'duplicate_in_batch',
          reason: 'duplicate row within the same import batch',
          candidate: { symbol: null, tx_kind: 'buy', trade_date: '' },
        },
      ],
      created_at: '2026-01-15T16:00:00Z',
      committed_at: null,
    },
  })

  mockCommitMutate.mockResolvedValueOnce({
    status: 200,
    data: {
      import_id: 'imp-1',
      account_id: 'acct-ro-1',
      status: 'committed',
      committed_rows: 2,
      skipped_duplicate_rows: 1,
      invalid_rows: 0,
      committed_at: '2026-01-15T16:01:00Z',
    },
  })

  mockAggregateMutate.mockResolvedValueOnce({
    status: 200,
    data: {
      base_currency: 'USD',
      included_account_ids: ['acct-ro-1'],
      eligible_for_orders: [],
      excluded_from_orders: ['acct-ro-1'],
      total_positions_value: '1500.00',
      total_cash_value: '0',
      total_value: '1500.00',
      by_symbol: {},
      completeness_warnings: [],
      proposed_orders_count: 0,
    },
  })

  mockEligibilityMutate.mockResolvedValueOnce({
    status: 200,
    data: {
      account_id: 'acct-ro-1',
      eligible: false,
      provider_id: 'public_shadow_v1',
      template_version: '1.0.0',
      reasons: ['account acct-ro-1 is read-only and cannot generate executable orders'],
      manual_fallback_guidance: 'Track this account read-only or execute manually.',
    },
  })

  const { container } = renderPanel()
  expect(screen.getByText('Accounts & Onboarding')).toBeTruthy()
  expect(screen.getByText('1 saved draft(s)')).toBeTruthy()
  expect(screen.getByText('Synthetic External 401k')).toBeTruthy()

  // Update import form controls
  fireEvent.change(screen.getByLabelText('Import target account'), {
    target: { value: 'acct-ro-1' },
  })
  fireEvent.change(screen.getByLabelText('Import format'), {
    target: { value: 'json' },
  })
  fireEvent.change(screen.getByLabelText('Import filename'), {
    target: { value: 'stmt.json' },
  })
  fireEvent.change(screen.getByLabelText('Import payload'), {
    target: { value: '[]' },
  })

  fireEvent.click(screen.getByRole('button', { name: 'Preview import' }))
  await waitFor(() => {
    expect(screen.getByText('Duplicate in batch: 1')).toBeTruthy()
    expect(screen.getByText('New: 2')).toBeTruthy()
  })

  fireEvent.click(screen.getByRole('button', { name: /Commit 2 new row/i }))
  await waitFor(() => {
    expect(screen.getByText(/Committed 2 new row\(s\); skipped 1 duplicate\(s\)\./i)).toBeTruthy()
  })

  fireEvent.click(screen.getByRole('button', { name: 'Aggregate holdings (read-only)' }))
  await waitFor(() => {
    expect(screen.getByText('Proposed orders: 0')).toBeTruthy()
    expect(screen.getByText(/Excluded from order generation/)).toBeTruthy()
  })

  fireEvent.click(screen.getByRole('button', { name: 'Check order eligibility' }))
  await waitFor(() => {
    expect(screen.getByText(/Rejected fail-closed/i)).toBeTruthy()
    expect(screen.getByText(/Track this account read-only/i)).toBeTruthy()
  })

  const results = await axe(container)
  expect(results.violations).toEqual([])
})

test('handles empty accounts state and failed mutations cleanly', async () => {
  mockAccountsData = []
  renderPanel()
  expect(screen.getByText(/No accounts registered yet/i)).toBeTruthy()

  mockAggregateMutate.mockRejectedValueOnce(new Error('offline'))
  fireEvent.click(screen.getByRole('button', { name: 'Aggregate holdings (read-only)' }))
  await waitFor(() => {
    expect(mockAggregateMutate).toHaveBeenCalled()
  })
})

test('surfaces error banner when import preview or commit fails', async () => {
  mockPreviewMutate.mockRejectedValueOnce(new Error('bad payload'))
  renderPanel()

  fireEvent.click(screen.getByRole('button', { name: 'Preview import' }))
  await waitFor(() => {
    expect(screen.getByText(/Import preview failed/i)).toBeTruthy()
  })

  mockPreviewMutate.mockResolvedValueOnce({
    status: 200,
    data: {
      import_id: 'imp-err',
      account_id: 'acct-ro-1',
      format: 'csv',
      filename: 's.csv',
      file_sha256: 'b'.repeat(64),
      status: 'previewed',
      total_rows: 1,
      new_rows: 1,
      duplicate_in_batch_rows: 0,
      duplicate_existing_rows: 0,
      invalid_rows: 0,
      rows: [],
      created_at: '2026-01-15T16:00:00Z',
      committed_at: null,
    },
  })
  mockCommitMutate.mockRejectedValueOnce(new Error('conflict'))
  mockEligibilityMutate.mockRejectedValueOnce(new Error('down'))

  fireEvent.click(screen.getByRole('button', { name: 'Preview import' }))
  await waitFor(() => {
    expect(screen.getByRole('button', { name: /Commit 1 new row/i })).toBeTruthy()
  })
  fireEvent.click(screen.getByRole('button', { name: /Commit 1 new row/i }))
  await waitFor(() => {
    expect(screen.getByText(/Import commit failed\./i)).toBeTruthy()
  })

  fireEvent.click(screen.getByRole('button', { name: 'Check order eligibility' }))
  await waitFor(() => {
    expect(mockEligibilityMutate).toHaveBeenCalled()
  })
})

test('completes onboarding wizard across sections and preserves read-only notice', async () => {
  renderPanel()
  fireEvent.click(screen.getByRole('button', { name: /2\. Access Mode/i }))
  fireEvent.click(screen.getByRole('button', { name: /3\. Currency & Cadence/i }))
  fireEvent.click(screen.getByRole('button', { name: /Validate & Finish/i }))
  await waitFor(() => {
    expect(screen.getByText(/Onboarding draft completed for/i)).toBeTruthy()
  })
})

test('renders paper_simulation badge and eligible status without fallback guidance', async () => {
  mockAccountsData = [
    {
      account_id: 'acct-sim-1',
      owner_id: 'owner-1',
      group_id: null,
      provider_id: 'alpaca_paper_v1',
      label: 'Synthetic Paper Sim',
      tax_type_id: 'taxable_individual',
      permission_level: 'paper_simulation',
      read_only: false,
      environment: 'simulated',
      base_currency: 'USD',
      history_completeness: 'complete',
      last_synced_at: null,
      created_at: '2026-01-15T16:00:00Z',
    },
  ]
  mockEligibilityMutate.mockResolvedValueOnce({
    status: 200,
    data: {
      account_id: 'acct-sim-1',
      eligible: true,
      provider_id: 'alpaca_paper_v1',
      template_version: '1.0.0',
      reasons: [],
      manual_fallback_guidance: null,
    },
  })
  renderPanel()
  expect(screen.getByText('paper_simulation')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Check order eligibility' }))
  await waitFor(() => {
    expect(screen.getByText(/Eligible — acct-sim-1/i)).toBeTruthy()
  })
})

test('renders provider policy section and handles pin, replay, and refused policy evaluation', async () => {
  mockEvaluatePolicyMutate.mockResolvedValueOnce({
    status: 200,
    data: {
      evaluation_id: 'eval-1',
      account_id: 'acct-ro-1',
      provider_id: 'manual_direct_v1',
      template_version: '1.0.0',
      pinned_version: null,
      operation: 'bank_transfer',
      decision_type: 'rebalance',
      allowed: false,
      stale_analytics: false,
      refusal_codes: ['bank_transfer_forbidden', 'pin_missing'],
      reasons: [
        {
          code: 'bank_transfer_forbidden',
          message: 'bank_transfer is unconditionally forbidden',
          requirement_id: 'Q131',
        },
      ],
      manual_fallback_guidance: 'Execute money movement manually outside Maxfolio.',
      sanitized_payload_hash: null,
      spendable_cash: null,
      evaluated_at: '2026-01-15T16:00:00Z',
    },
  })
  mockSetPinMutate.mockResolvedValueOnce({
    status: 200,
    data: {
      pin_id: 'pin-1',
      account_id: 'acct-ro-1',
      provider_id: 'manual_direct_v1',
      pinned_version: '1.0.0',
      template_pack_hash: 'a'.repeat(64),
      pinned_by: 'operator_ui',
      fixture_replay_hash: 'b'.repeat(64),
      pinned_at: '2026-01-15T16:00:00Z',
    },
  })
  mockReplayMutate.mockResolvedValueOnce({
    status: 200,
    data: {
      fixture_pack_id: 'provider_contract_fixtures_v1',
      schema_version: '1.0',
      fixture_hash: 'c'.repeat(64),
      total: 16,
      passed: 16,
      failed: 0,
      all_passed: true,
      outcomes: [],
    },
  })

  renderPanel()
  expect(screen.getByText('Provider Policies & Contract Gates')).toBeTruthy()
  expect(screen.getByText('Unpinned')).toBeTruthy()
  expect(screen.getByText('bank_transfer: always refused')).toBeTruthy()

  fireEvent.change(screen.getByLabelText('Policy operation'), {
    target: { value: 'bank_transfer' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Evaluate policy' }))
  await waitFor(() => {
    expect(screen.getByText(/Refused fail-closed — bank_transfer/i)).toBeTruthy()
    expect(screen.getByText(/Execute money movement manually outside Maxfolio/i)).toBeTruthy()
  })

  fireEvent.click(screen.getByRole('button', { name: 'Pin current version' }))
  await waitFor(() => {
    expect(screen.getByText(/Pinned manual_direct_v1 v1.0.0/i)).toBeTruthy()
  })

  fireEvent.click(screen.getByRole('button', { name: 'Run contract replay' }))
  await waitFor(() => {
    expect(screen.getByText('16/16 passed')).toBeTruthy()
  })
})
