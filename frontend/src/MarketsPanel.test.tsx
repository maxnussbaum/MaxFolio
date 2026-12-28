import { expect, test, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MarketsPanel } from './MarketsPanel'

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
}))

test('renders price coverage, gaps, conflicts, quarantine, and retention policies', () => {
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
})
