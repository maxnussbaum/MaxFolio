import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MaintenancePanel } from './MaintenancePanel'

function makeResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  })
}

const sampleBackup = {
  backup_id: 'bkp-1',
  environment: 'simulated',
  status: 'verified',
  cipher_suite: 'aes-256-gcm',
  kek_id: 'abcd1234',
  schema_revision: '0018',
  content_sha256: 'abc',
  ciphertext_sha256: 'def',
  chunk_count: 1,
  chunk_size_bytes: 65536,
  manifest_hmac: 'hmac',
  rpo_tier: 'standard',
  wal_lsn: null,
  wal_segment: null,
  components: ['database'],
  destination_statuses: [],
  source_host: 'local',
  bundle_path: '/tmp/bkp-1',
  created_at: '2026-12-28T12:00:00Z',
  verified_at: '2026-12-28T12:01:00Z',
}

const sampleDrill = {
  drill_id: 'drill-1',
  backup_id: 'bkp-1',
  source_environment: 'simulated',
  target_environment: 'simulated',
  isolated_target: true,
  status: 'completed',
  manifest_verified: true,
  integrity_passed: true,
  analytics_deferred_until_verified: true,
  reconciliation_required: true,
  safe_workflows_resumed: [],
  unsafe_workflows_held: ['wf-1'],
  failure_reason: null,
  started_at: '2026-12-28T12:02:00Z',
  completed_at: '2026-12-28T12:02:05Z',
  reconciled_at: null,
}

const sampleGates = [
  {
    gate_id: 'gate-pending',
    environment: 'simulated',
    image_version: '0.2.0',
    architectures: ['amd64', 'arm64'],
    schema_revision: '0018',
    drain_completed: false,
    rollback_version: '0.1.0',
    rollback_backup_id: null,
    approval_phrase: null,
    approved_by: null,
    status: 'pending',
    created_at: '2026-12-28T12:00:00Z',
    approved_at: null,
  },
  {
    gate_id: 'gate-drained',
    environment: 'simulated',
    image_version: '0.3.0',
    architectures: ['amd64', 'arm64'],
    schema_revision: '0018',
    drain_completed: true,
    rollback_version: '0.2.0',
    rollback_backup_id: null,
    approval_phrase: null,
    approved_by: null,
    status: 'drained',
    created_at: '2026-12-28T12:01:00Z',
    approved_at: null,
  },
]

describe('MaintenancePanel', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input)
        const method = init?.method ?? 'GET'
        if (url.includes('/api/v1/recovery/status')) {
          return Promise.resolve(
            makeResponse({
              environment: 'simulated',
              gate: {
                environment: 'simulated',
                status: 'reconciliation_required',
                reason: 'post_restore_drill:drill-1',
                backup_id: 'bkp-1',
                drill_id: 'drill-1',
                updated_by: 'operator',
                updated_at: '2026-12-28T12:00:00Z',
              },
              policy: {
                environment: 'simulated',
                cipher_suite: 'aes-256-gcm',
                chunk_size_bytes: 65536,
                retention_days: 30,
                rpo_tier: 'standard',
                wal_enabled: false,
                file_mounts: [],
                destinations: [],
                updated_at: '2026-12-28T12:00:00Z',
              },
              latest_backup: sampleBackup,
              latest_drill: sampleDrill,
              startup_validation: {
                environment: 'simulated',
                schema_matches: true,
                backup_key_configured: true,
                backup_key_distinct_from_vault: true,
                gate_status: 'reconciliation_required',
                ready_for_side_effects: false,
                blockers: ['recovery_gate_reconciliation_required'],
                checked_at: '2026-12-28T12:00:00Z',
              },
            }),
          )
        }
        if (url.includes('/api/v1/recovery/policies') && method === 'PUT') {
          return Promise.resolve(
            makeResponse({
              environment: 'simulated',
              cipher_suite: 'chacha20-poly1305',
              chunk_size_bytes: 65536,
              retention_days: 30,
              rpo_tier: 'pitr',
              wal_enabled: true,
              file_mounts: [],
              destinations: [],
              updated_at: '2026-12-28T12:05:00Z',
            }),
          )
        }
        if (url.includes('/api/v1/recovery/backups/bkp-1/verify')) {
          return Promise.resolve(makeResponse(sampleBackup))
        }
        if (url.includes('/api/v1/recovery/backups') && method === 'POST') {
          return Promise.resolve(makeResponse({ ...sampleBackup, backup_id: 'bkp-2' }))
        }
        if (url.includes('/api/v1/recovery/backups')) {
          return Promise.resolve(makeResponse([sampleBackup]))
        }
        if (url.includes('/api/v1/recovery/drills') && method === 'POST') {
          return Promise.resolve(makeResponse(sampleDrill))
        }
        if (url.includes('/api/v1/recovery/drills')) {
          return Promise.resolve(makeResponse([sampleDrill]))
        }
        if (url.includes('/api/v1/recovery/reconcile')) {
          return Promise.resolve(
            makeResponse({
              environment: 'simulated',
              status: 'open',
              reason: 'Verified rows',
              backup_id: 'bkp-1',
              drill_id: 'drill-1',
              updated_by: 'operator',
              updated_at: '2026-12-28T12:06:00Z',
            }),
          )
        }
        if (url.includes('/api/v1/recovery/deployment-gates/gate-pending/drain')) {
          return Promise.resolve(makeResponse({ ...sampleGates[0], status: 'drained', drain_completed: true }))
        }
        if (url.includes('/api/v1/recovery/deployment-gates/gate-drained/approve')) {
          return Promise.resolve(makeResponse({ ...sampleGates[1], status: 'approved' }))
        }
        if (url.includes('/api/v1/recovery/deployment-gates')) {
          return Promise.resolve(makeResponse(sampleGates))
        }
        if (url.includes('/api/v1/recovery/audit-events')) {
          return Promise.resolve(
            makeResponse([
              {
                event_id: 'raud-1',
                event_type: 'backup_created',
                actor_id: 'operator',
                environment: 'simulated',
                outcome: 'allowed',
                reason_code: 'encrypted_bundle_stored',
                redacted_metadata: {},
                created_at: '2026-12-28T12:00:00Z',
              },
            ]),
          )
        }
        return Promise.resolve(makeResponse([]))
      }),
    )
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('renders recovery gate, encrypted backup entry, and reconciliation controls', async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={qc}>
        <MaintenancePanel environment="simulated" />
      </QueryClientProvider>,
    )

    expect(await screen.findByText(/Gate: reconciliation_required/i)).toBeTruthy()
    expect(await screen.findByText('bkp-1')).toBeTruthy()
    expect(await screen.findByText(/drill-1/i)).toBeTruthy()
    expect(await screen.findByText(/backup_created/i)).toBeTruthy()
    expect(screen.getByRole('button', { name: /Reconcile & reactivate/i })).toBeTruthy()
    expect(screen.getByRole('button', { name: /Create encrypted backup/i })).toBeTruthy()
  })

  it('exercises policy save, backup create/verify, drill, reconcile, drain, and deploy approval flows', async () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={qc}>
        <MaintenancePanel environment="simulated" />
      </QueryClientProvider>,
    )

    await screen.findByText('bkp-1')

    // Change policy fields & save
    fireEvent.change(screen.getByLabelText('Backup cipher suite'), {
      target: { value: 'chacha20-poly1305' },
    })
    fireEvent.change(screen.getByLabelText('RPO tier'), {
      target: { value: 'pitr' },
    })
    fireEvent.click(screen.getByRole('checkbox', { name: /Enable optional WAL\/PITR metadata/i }))
    fireEvent.click(screen.getByRole('button', { name: /Save policy/i }))
    expect(await screen.findByText(/Saved backup policy/i)).toBeTruthy()

    // Create backup, verify manifest, run drill
    fireEvent.click(screen.getByRole('button', { name: /Create encrypted backup/i }))
    expect(await screen.findByText(/Encrypted backup created: bkp-2/i)).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: /Verify manifest/i }))
    expect(await screen.findByText(/Manifest verified for bkp-1/i)).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: /Run isolated drill/i }))
    expect(await screen.findByText(/Restore drill completed/i)).toBeTruthy()

    // Validation guards on reconciliation phrase & reason
    fireEvent.click(screen.getByRole('button', { name: /Reconcile & reactivate/i }))
    expect(await screen.findByText(/Type exact phrase: REACTIVATE SIMULATED/i)).toBeTruthy()

    fireEvent.change(screen.getByLabelText('Reconciliation confirmation phrase'), {
      target: { value: 'REACTIVATE SIMULATED' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Reconcile & reactivate/i }))
    expect(await screen.findByText(/Provide an explicit reconciliation reason/i)).toBeTruthy()

    fireEvent.change(screen.getByLabelText('Reconciliation reason'), {
      target: { value: 'Verified synthetic rows' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Reconcile & reactivate/i }))
    expect(await screen.findByText(/Recovery gate reopened/i)).toBeTruthy()

    // Drain pending gate & approve drained gate (with phrase validation)
    fireEvent.click(screen.getByRole('button', { name: /Mark drained/i }))
    expect(await screen.findByText(/Drain completed for gate-pending/i)).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: /Approve deploy/i }))
    expect(await screen.findByText(/Type exact approval phrase: DEPLOY SIMULATED 0.3.0/i)).toBeTruthy()

    fireEvent.change(screen.getByLabelText('Deployment approval phrase for 0.3.0'), {
      target: { value: 'DEPLOY SIMULATED 0.3.0' },
    })
    fireEvent.click(screen.getByRole('button', { name: /Approve deploy/i }))
    await waitFor(() => {
      expect(screen.getByText(/Deployment 0.3.0 approved/i)).toBeTruthy()
    })
  })
})
