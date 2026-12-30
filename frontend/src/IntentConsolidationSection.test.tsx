import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { IntentConsolidationSection } from './IntentConsolidationSection'

const mockRefetch = vi.fn()
const mockMutateAsync = vi.fn()

const mockResult = {
  schema_version: '1.0.0',
  consolidation_id: 'cons_demo_1',
  input_hash: 'a'.repeat(64),
  plan_hash: 'b'.repeat(64),
  selected_candidate: 'full_rebalance' as const,
  selected: {
    candidate_kind: 'full_rebalance' as const,
    solver_name: 'full_rebalance_v1',
    is_feasible: true,
    total_turnover_notional: '4000.000000',
    gross_order_count: 4,
    net_external_order_count: 0,
    internal_transfer_count: 2,
    estimated_trading_cost: '0.000000',
    estimated_tax_cost: '45.000000',
    estimated_total_after_cost: '45.000000',
    residual_drift_bps: 0,
    risk: {
      model_name: 'parametric_variance_es_stub_v1',
      portfolio_variance_bps_sq: '612500.00',
      portfolio_volatility_bps: '782.62',
      expected_shortfall_bps: '2200.00',
      max_single_weight_bps: 5000,
      breached_limits: [],
    },
    tax: {
      estimated_st_gain: '0.000000',
      estimated_lt_gain: '300.000000',
      estimated_st_loss: '0.000000',
      estimated_lt_loss: '0.000000',
      estimated_tax_cost: '45.000000',
      lots_used: ['lot_a_bnd', 'lot_b_vti'],
    },
    netted_orders: [],
    internal_transfers: [
      {
        from_sleeve_id: 'sleeve_a',
        to_sleeve_id: 'sleeve_b',
        environment: 'simulated' as const,
        account_id: 'acct_sim_1',
        instrument_id: 'BND_SYN',
        currency: 'USD',
        quantity: '10',
        reference_price: '100',
        estimated_cost_saved: '2.400000',
      },
    ],
    conflicts: [],
    rejection_reasons: [],
  },
  rejected_candidates: [
    {
      candidate_kind: 'do_nothing' as const,
      solver_name: 'do_nothing_v1',
      is_feasible: true,
      total_turnover_notional: '0.000000',
      gross_order_count: 0,
      net_external_order_count: 0,
      internal_transfer_count: 0,
      estimated_trading_cost: '0.000000',
      estimated_tax_cost: '0.000000',
      estimated_total_after_cost: '0.000000',
      residual_drift_bps: 10000,
      risk: {
        model_name: 'parametric_variance_es_stub_v1',
        portfolio_variance_bps_sq: '612500.00',
        portfolio_volatility_bps: '782.62',
        expected_shortfall_bps: '2200.00',
        max_single_weight_bps: 5000,
        breached_limits: [],
      },
      tax: {
        estimated_st_gain: '0.000000',
        estimated_lt_gain: '0.000000',
        estimated_st_loss: '0.000000',
        estimated_lt_loss: '0.000000',
        estimated_tax_cost: '0.000000',
        lots_used: [],
      },
      netted_orders: [],
      internal_transfers: [],
      conflicts: [],
      rejection_reasons: [
        {
          code: 'hard_risk_limit_breached',
          precedence: 'hard_risk' as const,
          explanation: 'exceeded limit',
        },
      ],
    },
  ],
  conflicts: [
    {
      conflict_id: 'net:simulated:acct_sim_1:BND_SYN',
      kind: 'opposing_intention_netted',
      precedence: 'discretionary_objective' as const,
      resolution: 'netted_internally' as const,
      affected_sleeves: ['sleeve_a', 'sleeve_b'],
      instrument_id: 'BND_SYN',
      explanation: 'netted compatible opposing intentions on BND_SYN',
    },
  ],
  hard_blocked_sleeves: [],
  warnings: [],
}

vi.mock('./generated/api', () => ({
  useListConsolidationRuns: () => ({
    data: {
      status: 200,
      data: [
        {
          consolidation_id: 'cons_saved_1',
          environment: 'simulated',
          account_id: 'acct_sim_1',
          selected_candidate: 'full_rebalance',
          input_hash: 'c'.repeat(64),
          plan_hash: 'd'.repeat(64),
          created_at: '2026-12-30T00:00:00Z',
        },
      ],
    },
    isLoading: false,
    isError: false,
    refetch: mockRefetch,
  }),
  useConsolidateIntentions: () => ({
    mutateAsync: mockMutateAsync,
    isPending: false,
  }),
}))

function renderSection() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <IntentConsolidationSection />
    </QueryClientProvider>,
  )
}

describe('IntentConsolidationSection', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockRefetch.mockResolvedValue({})
  })

  afterEach(() => {
    cleanup()
  })

  it('renders controls and recent consolidation runs', () => {
    renderSection()
    expect(screen.getByText('Intention Consolidation & Netting')).toBeTruthy()
    expect(screen.getByText(/cons_saved_1/)).toBeTruthy()
    expect(screen.getByText('Consolidate intentions')).toBeTruthy()
  })

  it('runs consolidation and displays candidate table, transfers, and conflicts', async () => {
    mockMutateAsync.mockResolvedValueOnce({ status: 200, data: mockResult })
    renderSection()

    fireEvent.click(screen.getByRole('button', { name: 'Consolidate intentions' }))

    await waitFor(() => {
      expect(screen.getByText('Selected: full_rebalance')).toBeTruthy()
    })
    expect(screen.getByText('Virtual internal transfers')).toBeTruthy()
    expect(screen.getByText(/sleeve_a → sleeve_b/)).toBeTruthy()
    expect(screen.getByText('Precedence & conflicts')).toBeTruthy()
    expect(screen.getByText(/hard_risk_limit_breached/)).toBeTruthy()
    expect(mockRefetch).toHaveBeenCalled()
  })

  it('displays error alert when consolidation fails', async () => {
    mockMutateAsync.mockRejectedValueOnce(new Error('network boom'))
    renderSection()

    fireEvent.click(screen.getByRole('button', { name: 'Consolidate intentions' }))

    await waitFor(() => {
      expect(screen.getByText('network boom')).toBeTruthy()
    })
  })
})
