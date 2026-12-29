import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { axe } from 'vitest-axe'
import { AccountsPanel } from './AccountsPanel'
import { PreferencesProvider } from './components/PreferencesProvider'
import { TooltipProvider } from './components/ui'

const mockPreviewMutate = vi.fn()
const mockCommitMutate = vi.fn()
const mockAggregateMutate = vi.fn()
const mockEligibilityMutate = vi.fn()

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
      data: [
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
      ],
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

test('previews duplicate import rows and aggregates read-only account with zero orders', async () => {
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
          candidate: { symbol: 'EQ_CORE', tx_kind: 'buy', trade_date: '2026-01-10' },
        },
      ],
      created_at: '2026-01-15T16:00:00Z',
      committed_at: null,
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

  const { container } = renderPanel()
  expect(screen.getByText('Accounts & Onboarding')).toBeTruthy()
  expect(screen.getByText('1 saved draft(s)')).toBeTruthy()
  expect(screen.getByText('Synthetic External 401k')).toBeTruthy()

  fireEvent.click(screen.getByRole('button', { name: 'Preview import' }))
  await waitFor(() => {
    expect(screen.getByText('Duplicate in batch: 1')).toBeTruthy()
    expect(screen.getByText('New: 2')).toBeTruthy()
  })

  fireEvent.click(screen.getByRole('button', { name: 'Aggregate holdings (read-only)' }))
  await waitFor(() => {
    expect(screen.getByText('Proposed orders: 0')).toBeTruthy()
    expect(screen.getByText(/Excluded from order generation/)).toBeTruthy()
  })

  const results = await axe(container)
  expect(results.violations).toEqual([])
})
