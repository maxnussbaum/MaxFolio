import { afterEach, expect, test, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { OperationsPanel } from './OperationsPanel'

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const sampleDiagnostics = {
  environment: 'simulated',
  checked_at: '2026-12-27T16:00:00Z',
  layered_health: {
    environment: 'simulated',
    checked_at: '2026-12-27T16:00:00Z',
    core_readiness: true,
    execution_enabled: false,
    degraded_capabilities: [],
    blocking_capabilities: [],
    capabilities: [],
    resource_decision: {
      level: 'normal',
      memory_used_ratio: 0.4,
      disk_free_bytes: 1000000,
      persistence_writable: true,
      pause_research: false,
      block_side_effects: false,
      reasons: [],
    },
  },
  emergency_stop_active: false,
  emergency_stops: [
    {
      scope: 'global',
      active: false,
      reason: null,
      triggered_by: null,
      triggered_at: null,
      resumed_by: null,
      resumed_at: null,
      resume_reason: null,
      version: 0,
    },
    {
      scope: 'simulated',
      active: true,
      reason: 'Drill',
      triggered_by: 'operator',
      triggered_at: '2026-12-27T15:59:00Z',
      resumed_by: null,
      resumed_at: null,
      resume_reason: null,
      version: 1,
    },
  ],
  heartbeats: [
    {
      environment: 'simulated',
      service_name: 'worker',
      expected_interval_seconds: 30,
      last_seen_at: '2026-12-27T15:58:00Z',
      age_seconds: 120,
      overdue: true,
      missed_alert_sent: true,
    },
  ],
  open_incident_count: 1,
  schema_versions: { migration_head: '0013' },
  privacy_check: {
    financial_fields_blocked: true,
    replay_enabled: false,
    telemetry_mode: 'offline_simulated',
    allowlisted_key_count: 13,
  },
  optional_integrations: [],
  recent_history: [],
}

const sampleIncidents = [
  {
    incident_id: 'inc-1',
    environment: 'simulated',
    fingerprint: 'fp-1',
    category: 'heartbeat',
    component: 'worker',
    error_code: 'MISSING_HEARTBEAT',
    severity: 'error',
    impact: 'Service liveness unconfirmed',
    status: 'open',
    escalation_level: 1,
    occurrence_count: 2,
    sanitized_message: 'No heartbeat from worker',
    actionable_hint: 'Inspect worker logs',
    remediation_action: 'mark_capability_degraded',
    deep_link: '/operations/incidents/inc-1',
    correlation_id: 'corr-1',
    alert_suppressed: false,
    suppression_reason: null,
    first_seen_at: '2026-12-27T15:58:00Z',
    last_seen_at: '2026-12-27T16:00:00Z',
    resolved_at: null,
    resolution_reason: null,
  },
]

const sampleDigest = {
  template_name: 'daily_health',
  environment: 'simulated',
  generated_at: '2026-12-27T16:00:00Z',
  core_readiness: true,
  emergency_stop_active: false,
  open_incident_count: 1,
  overdue_heartbeat_count: 1,
  unresolved_summaries: ['[ERROR] worker/MISSING_HEARTBEAT (x2)'],
  next_scheduled_hint: '2026-12-28T16:00:00Z',
}

afterEach(() => {
  vi.restoreAllMocks()
})

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <OperationsPanel />
    </QueryClientProvider>,
  )
}

test('renders diagnostics, overdue heartbeat, digest, and resolves incident', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === 'string' ? input : input.toString()
      if (url.includes('/operations/diagnostics')) return jsonResponse(sampleDiagnostics)
      if (url.includes('/operations/incidents/inc-1/resolve') && init?.method === 'POST') {
        return jsonResponse({ ...sampleIncidents[0], status: 'resolved' })
      }
      if (url.includes('/operations/incidents')) return jsonResponse(sampleIncidents)
      if (url.includes('/operations/digest')) return jsonResponse(sampleDigest)
      if (url.includes('/operations/stops/trigger')) {
        return jsonResponse({ scope: 'simulated', active: true, version: 2 })
      }
      if (url.includes('/operations/stops/resume')) {
        return jsonResponse({ scope: 'simulated', active: false, version: 3 })
      }
      return jsonResponse({}, 404)
    }),
  )

  renderPanel()

  await waitFor(() => expect(screen.getByText('offline_simulated')).toBeTruthy())
  expect(screen.getByText('OVERDUE')).toBeTruthy()
  expect(screen.getByText(/MISSING_HEARTBEAT/)).toBeTruthy()
  expect(screen.getByText(/Digest \(daily_health\)/)).toBeTruthy()

  // Trigger emergency stop
  fireEvent.change(screen.getByPlaceholderText('Reason for stop'), {
    target: { value: 'Safety drill' },
  })
  fireEvent.click(screen.getByRole('button', { name: /Trigger emergency stop/i }))
  await waitFor(() =>
    expect(screen.getByText('Emergency stop latched for simulated.')).toBeTruthy(),
  )

  // Resume validation rejects wrong phrase client-side
  fireEvent.change(screen.getByPlaceholderText('RESUME SIMULATED'), {
    target: { value: 'WRONG' },
  })
  fireEvent.click(screen.getByRole('button', { name: /Resume scope/i }))
  await waitFor(() =>
    expect(screen.getByText(/Type exact confirmation phrase: RESUME SIMULATED/)).toBeTruthy(),
  )

  // Resume validation rejects empty reason client-side
  fireEvent.change(screen.getByPlaceholderText('RESUME SIMULATED'), {
    target: { value: 'RESUME SIMULATED' },
  })
  fireEvent.click(screen.getByRole('button', { name: /Resume scope/i }))
  await waitFor(() => expect(screen.getByText('Provide a reason to resume.')).toBeTruthy())

  // Valid resume clears latch
  fireEvent.change(screen.getByPlaceholderText('Reason to clear latch'), {
    target: { value: 'Drill finished' },
  })
  fireEvent.click(screen.getByRole('button', { name: /Resume scope/i }))
  await waitFor(() =>
    expect(screen.getByText('Emergency stop cleared for simulated.')).toBeTruthy(),
  )

  // Resolve incident
  fireEvent.click(screen.getByRole('button', { name: /^Resolve$/i }))
  await waitFor(() => expect(screen.getByText('Resolved incident inc-1.')).toBeTruthy())
})

test('fails closed to Unknown status when diagnostics returns 503', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => jsonResponse({ detail: 'Persistence unavailable' }, 503)),
  )

  renderPanel()

  await waitFor(() =>
    expect(screen.getByText('Unknown (diagnostics unavailable)')).toBeTruthy(),
  )
  expect(
    screen.getByText(/Diagnostics data unavailable — emergency stop state cannot be confirmed/i),
  ).toBeTruthy()
})

