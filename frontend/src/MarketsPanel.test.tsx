import { expect, test, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MarketsPanel } from './MarketsPanel'

const mockLookThrough = vi.fn()

vi.mock('./generated/api', () => ({
  useListInstruments: () => ({
    data: {
      status: 200,
      data: [{ instrument_id: 'inst_synth_eq', primary_venue_mic: 'XNYS' }],
    },
  }),
  useGetPriceCoverage: () => ({
    data: {
      status: 200,
      data: {
        instrument_id: 'inst_synth_eq',
        start_date: '2024-05-20',
        end_date: '2024-05-31',
        as_of_known_at: null,
        expected_open_sessions: 9,
        observed_sessions: 3,
        completeness_ratio: 0.3333,
        synthetic_bar_count: 3,
        proxy_session_count: 1,
        unresolved_conflict_count: 1,
        quarantined_record_count: 1,
        gaps: [{ date: '2024-05-27', gap_kind: 'expected_holiday' }],
        downstream_impact: {},
      },
    },
  }),
  useListPriceConflicts: () => ({
    data: {
      status: 200,
      data: [
        {
          conflict_id: 'cnf_1',
          instrument_id: 'inst_synth_eq',
          existing_bar_id: 'b1',
          candidate_bar_id: 'b2',
          session_date: '2024-05-24',
          granularity: 'daily',
          venue_mic: 'XNYS',
          diff_json: [{ field: 'close_str', existing: '100', candidate: '100.5' }],
          detected_at: '2024-05-24T20:05:00Z',
          resolution_status: 'unresolved',
        },
      ],
    },
  }),
  useListPriceQuarantine: () => ({
    data: {
      status: 200,
      data: [
        {
          quarantine_id: 'q_1',
          provider_id: 'synth_prov_a',
          schema_version: '9.9',
          reason_code: 'schema_version_mismatch',
          detail: 'expected 1.0',
          quarantined_at: '2024-05-24T20:05:00Z',
        },
      ],
    },
  }),
  useListPriceRetentionPolicies: () => ({
    data: {
      status: 200,
      data: [
        {
          policy_id: 'pol_1',
          provider_id: 'synth_prov_a',
          retention_limit_days: 30,
          export_allowed: false,
          redistribution_allowed: false,
          effective_from: '2024-01-01',
          effective_until: null,
          reason: 'Synthetic restriction',
          manifest_hash: '0'.repeat(64),
          known_at: '2024-01-01T00:00:00Z',
          created_at: '2024-01-01T00:00:00Z',
        },
      ],
    },
  }),
  useResolveHoldingsLookThrough: () => mockLookThrough(),
  useListMacroSeries: () => ({
    data: {
      status: 200,
      data: [
        {
          series_id: 'synth_cpi_yoy',
          series_kind: 'economic_indicator',
          name: 'Synthetic CPI YoY',
          unit: 'percent',
          frequency: 'monthly',
          provider_id: 'synth_prov_a',
          tenor_months: null,
          reference_series_id: null,
          currency: 'USD',
          known_at: '2024-01-01T00:00:00Z',
          is_synthetic: true,
          content_hash: 'a'.repeat(64),
        },
      ],
    },
  }),
  useGetMacroVintages: () => ({
    data: {
      status: 200,
      data: [
        {
          observation_id: 'mobs_r2',
          series_id: 'synth_cpi_yoy',
          provider_id: 'synth_prov_a',
          observation_period: '2024-05-01',
          value_str: '3.35',
          revision_number: 2,
          release_kind: 'revised',
          is_revised: true,
          first_release_value_str: '3.2',
          delta_from_first_release_str: '0.15',
          effective_at: '2024-05-31T00:00:00Z',
          published_at: '2024-07-11T12:30:00Z',
          known_at: '2024-07-11T12:35:00Z',
          is_synthetic: true,
        },
      ],
    },
  }),
}))

test('renders price coverage, holdings look-through, macro vintages, conflicts, quarantine, and retention policies', () => {
  mockLookThrough.mockReturnValue({
    data: {
      status: 200,
      data: {
        root_instrument_id: 'inst_synth_eq',
        as_of_known_at: '2024-06-01T00:00:00Z',
        max_depth: 16,
        max_depth_reached: 2,
        leaf_exposures: [
          {
            instrument_id: 'synth_leaf_common',
            weight_str: '0.4',
            asset_class: 'equity',
            sector: 'technology',
            region: 'US',
            source_paths: [
              ['inst_synth_fof', 'inst_synth_etf_a', 'synth_leaf_common'],
              ['inst_synth_fof', 'inst_synth_etf_b', 'synth_leaf_common'],
            ],
          },
        ],
        disclosed_weight_str: '0.9',
        unknown_exposure_str: '0.1',
        total_weight_str: '1',
        undisclosed_nodes: [
          {
            instrument_id: 'inst_synth_etf_b',
            weight_str: '0.1',
            reason: 'partial_disclosure_residual',
            path: ['inst_synth_fof', 'inst_synth_etf_b'],
          },
        ],
        used_snapshot_ids: ['hsnap_1'],
      },
    },
  })

  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MarketsPanel />
    </QueryClientProvider>,
  )
  expect(screen.getByText(/33\.3%/)).toBeTruthy()
  expect(screen.getByText(/expected_holiday/)).toBeTruthy()
  expect(screen.getByText(/close_str: 100 vs 100\.5/)).toBeTruthy()
  expect(screen.getByText(/schema_version_mismatch/)).toBeTruthy()
  expect(screen.getByText(/export: denied/)).toBeTruthy()
  expect(screen.getAllByText(/synth_leaf_common/).length).toBeGreaterThan(0)
  expect(screen.getByText(/partial_disclosure_residual/)).toBeTruthy()
  expect(screen.getByText(/\[revised\]/)).toBeTruthy()
  expect(screen.getByText(/delta: 0\.15/)).toBeTruthy()
})

test('renders cycle detection alert when look-through returns HTTP 422', () => {
  mockLookThrough.mockReturnValue({
    data: {
      status: 422,
      data: {
        detail: 'cycle detected in nested holdings: inst_a -> inst_b -> inst_a',
      },
    },
  })

  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MarketsPanel />
    </QueryClientProvider>,
  )
  expect(screen.getByRole('alert').textContent).toContain(
    'inst_a -> inst_b -> inst_a',
  )
})
