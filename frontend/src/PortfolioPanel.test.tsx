import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PortfolioPanel } from './PortfolioPanel'
import { type AllocationTemplateRecordResponse } from './generated/api'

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

let mockQueryState: {
  data: { data: AllocationTemplateRecordResponse[]; status: number; headers: Headers } | undefined
  isLoading: boolean
  isError: boolean
  refetch: typeof mockRefetch
} = {
  data: { data: [mockBaseTemplate], status: 200, headers: new Headers() },
  isLoading: false,
  isError: false,
  refetch: mockRefetch,
}

vi.mock('./generated/api', () => ({
  useListAllocationTemplates: () => mockQueryState,
  useCloneAllocationTemplate: () => ({
    mutateAsync: mockMutateAsync,
    isPending: false,
  }),
  useListConsolidationRuns: () => ({
    data: { status: 200, data: [] },
    isLoading: false,
    isError: false,
    refetch: vi.fn(),
  }),
  useConsolidateIntentions: () => ({
    mutateAsync: vi.fn(),
    isPending: false,
  }),
  useListPlanApprovals: () => ({
    data: { status: 200, data: [] },
    isLoading: false,
    isError: false,
    refetch: vi.fn(),
  }),
  useListPlanAuthorizations: () => ({
    data: { status: 200, data: [] },
    isLoading: false,
    isError: false,
    refetch: vi.fn(),
  }),
  useIssuePlanApproval: () => ({
    mutateAsync: vi.fn(),
    isPending: false,
  }),
  useRevokePlanApproval: () => ({
    mutateAsync: vi.fn(),
    isPending: false,
  }),
  useAuthorizePlan: () => ({
    mutateAsync: vi.fn(),
    isPending: false,
  }),
  useListOrderGraphs: () => ({
    data: { status: 200, data: [] },
    isLoading: false,
    isError: false,
    refetch: vi.fn(),
  }),
  useProposeOrderGraphReplan: () => ({
    mutateAsync: vi.fn(),
    isPending: false,
  }),
  useRunOrderGraphDst: () => ({
    mutateAsync: vi.fn(),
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
    mockQueryState = {
      data: { data: [mockBaseTemplate], status: 200, headers: new Headers() },
      isLoading: false,
      isError: false,
      refetch: mockRefetch,
    }
  })
  afterEach(() => {
    cleanup()
  })

  it('renders role-based three-fund target exposures and unbound badge', () => {
    renderPanel()
    expect(screen.getByText(/no accounts or tickers bound/i).textContent).toContain(
      'no accounts or tickers bound',
    )
    expect(screen.getByText('role:us_equity').textContent).toBe('role:us_equity')
    expect(screen.getByText('0.6000').textContent).toBe('0.6000')
    expect(screen.getByText('3 unbound roles').textContent).toContain('3 unbound roles')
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
    fireEvent.change(screen.getByLabelText('New template ID'), {
      target: { value: 'three_fund_custom' },
    })
    fireEvent.change(screen.getByLabelText('New version'), { target: { value: '1.1.0' } })
    fireEvent.change(screen.getByLabelText('Display name'), { target: { value: '' } })
    fireEvent.change(screen.getByLabelText('Intl Equity weight'), { target: { value: '0.2000' } })
    fireEvent.change(screen.getByLabelText('Broad Bond weight'), { target: { value: '0.1000' } })
    fireEvent.click(screen.getByRole('button', { name: /clone template/i }))

    await waitFor(() => {
      expect(screen.getByText(/Cloned three_fund_custom@1\.1\.0/i).textContent).toContain(
        'three_fund_custom@1.1.0',
      )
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
      expect(screen.getByText(/weight sum mismatch/i).textContent).toContain('weight sum mismatch')
    })
  })

  it('handles loading, error, empty, lineage, cash buffer, and non-200 branches', async () => {
    mockQueryState = { data: undefined, isLoading: true, isError: false, refetch: mockRefetch }
    const { unmount: u1 } = renderPanel()
    expect(screen.getByText(/Loading templates/i).textContent).toContain('Loading')
    u1()

    mockQueryState = { data: undefined, isLoading: false, isError: true, refetch: mockRefetch }
    const { unmount: u2 } = renderPanel()
    expect(screen.getByText(/Failed to load allocation templates/i).textContent).toContain('Failed')
    u2()

    mockQueryState = {
      data: { data: [], status: 200, headers: new Headers() },
      isLoading: false,
      isError: false,
      refetch: mockRefetch,
    }
    const { unmount: u3 } = renderPanel()
    expect(screen.getByText(/No templates available/i).textContent).toContain('No templates')
    u3()

    const clonedTpl = {
      ...mockBaseTemplate,
      template_id: 'three_fund_cloned',
      version: '2.0.0',
      is_synthetic_template: false,
      cloned_from_template_id: 'three_fund_passive',
      cloned_from_version: '1.0.0',
      cloned_from_hash: 'c'.repeat(64),
      compiled: {
        ...mockBaseTemplate.compiled,
        sleeve_default: false,
        unbound_roles: [],
        cash_buffer_weight: { value: '0.0500', scale: 4 },
      },
    }
    mockQueryState = {
      data: { data: [clonedTpl], status: 200, headers: new Headers() },
      isLoading: false,
      isError: false,
      refetch: mockRefetch,
    }
    renderPanel()
    expect(screen.getByText(/Cloned from:/i).textContent).toContain('three_fund_passive@1.0.0')
    expect(screen.getByText(/Cash reserve buffer: 0\.0500/i).textContent).toContain('0.0500')
    expect(screen.getByText('multi-sleeve').textContent).toBe('multi-sleeve')

    mockMutateAsync.mockResolvedValueOnce({ status: 409, data: undefined, headers: new Headers() })
    fireEvent.click(screen.getByRole('button', { name: /clone template/i }))
    await waitFor(() => {
      expect(screen.getByText(/Clone request returned status 409/i).textContent).toContain('409')
    })

    mockMutateAsync.mockRejectedValueOnce(new Error('network boom'))
    fireEvent.click(screen.getByRole('button', { name: /clone template/i }))
    await waitFor(() => {
      expect(screen.getByText(/network boom/i).textContent).toContain('network boom')
    })

    mockMutateAsync.mockRejectedValueOnce({ response: { data: { detail: ['bad'] } } })
    fireEvent.click(screen.getByRole('button', { name: /clone template/i }))
    await waitFor(() => {
      expect(screen.getByText(/\["bad"\]/).textContent).toContain('bad')
    })

    mockMutateAsync.mockRejectedValueOnce('unknown')
    fireEvent.click(screen.getByRole('button', { name: /clone template/i }))
    await waitFor(() => {
      expect(screen.getByText(/Request failed/i).textContent).toContain('Request failed')
    })

    fireEvent.change(screen.getByLabelText('Active template version'), {
      target: { value: 'three_fund_cloned@2.0.0' },
    })
  })
})
