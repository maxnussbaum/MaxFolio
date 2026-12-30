import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PortfolioPanel } from './PortfolioPanel'

const mockBaseTemplate = {
  id: 'atpl-1',
  template_id: 'three_fund_passive',
  version: '1.0.0',
  name: 'Three-Fund Passive (Role-Based)',
  format: 'toml' as const,
  content_hash: 'a'.repeat(64),
  is_synthetic_template: true,
  provenance_source: 'maxfolio-canonical-three-fund-reference',
  cloned_from_template_id: null,
  cloned_from_version: null,
  cloned_from_hash: null,
  created_at: '2026-12-30T00:00:00Z',
  compiled: {
    template_id: 'three_fund_passive',
    version: '1.0.0',
    content_hash: 'a'.repeat(64),
    sleeve_default: true,
    is_synthetic_template: true,
    effective_scale: 4,
    rounding_policy: { kind: 'exact' },
    max_depth: 1,
    exposures: [
      {
        key: 'role:broad_bond',
        kind: 'role' as const,
        weight: { value: '0.2000', scale: 4 },
        source_node_ids: ['broad_bond'],
        role: 'broad_bond',
        instrument_class: null,
      },
      {
        key: 'role:intl_equity',
        kind: 'role' as const,
        weight: { value: '0.2000', scale: 4 },
        source_node_ids: ['intl_equity'],
        role: 'intl_equity',
        instrument_class: null,
      },
      {
        key: 'role:us_equity',
        kind: 'role' as const,
        weight: { value: '0.6000', scale: 4 },
        source_node_ids: ['us_equity'],
        role: 'us_equity',
        instrument_class: null,
      },
    ],
    look_through_exposures: null,
    cash_buffer_weight: null,
    unbound_roles: ['broad_bond', 'intl_equity', 'us_equity'],
    cloned_from_template_id: null,
    cloned_from_version: null,
    cloned_from_hash: null,
  },
}

const mockRefetch = vi.fn().mockResolvedValue(undefined)
const mockMutateAsync = vi.fn()

vi.mock('./generated/api', () => ({
  useListAllocationTemplates: () => ({
    data: { data: [mockBaseTemplate], status: 200, headers: new Headers() },
    isLoading: false,
    isError: false,
    refetch: mockRefetch,
  }),
  useCloneAllocationTemplate: () => ({
    mutateAsync: mockMutateAsync,
    isPending: false,
  }),
}))

function renderPanel() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <PortfolioPanel />
    </QueryClientProvider>,
  )
}

describe('PortfolioPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })
  afterEach(() => {
    cleanup()
  })

  it('renders role-based three-fund target exposures and unbound badge', () => {
    renderPanel()
    expect(screen.getByText(/no accounts or tickers bound/i)).toBeTruthy()
    expect(screen.getByText('role:us_equity')).toBeTruthy()
    expect(screen.getByText('0.6000')).toBeTruthy()
    expect(screen.getByText('3 unbound roles')).toBeTruthy()
  })

  it('clones template and shows lineage confirmation', async () => {
    mockMutateAsync.mockResolvedValueOnce({
      data: {
        ...mockBaseTemplate,
        id: 'atpl-2',
        template_id: 'three_fund_custom',
        version: '1.1.0',
        content_hash: 'b'.repeat(64),
        cloned_from_template_id: 'three_fund_passive',
        cloned_from_version: '1.0.0',
        cloned_from_hash: 'a'.repeat(64),
      },
      status: 200,
      headers: new Headers(),
    })

    renderPanel()
    fireEvent.click(screen.getByRole('button', { name: /clone template/i }))

    await waitFor(() => {
      expect(screen.getByText(/Cloned three_fund_custom@1\.1\.0/i)).toBeTruthy()
    })
    expect(mockMutateAsync).toHaveBeenCalledTimes(1)
    expect(mockRefetch).toHaveBeenCalledTimes(1)
  })

  it('displays fail-closed error when clone validation fails', async () => {
    mockMutateAsync.mockRejectedValueOnce({
      response: { data: { detail: 'weight sum mismatch: sum is 1.1000, expected 1.0000' } },
    })

    renderPanel()
    fireEvent.change(screen.getByLabelText('US Equity weight'), { target: { value: '0.8000' } })
    fireEvent.click(screen.getByRole('button', { name: /clone template/i }))

    await waitFor(() => {
      expect(screen.getByText(/weight sum mismatch/i)).toBeTruthy()
    })
  })
})
