import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MaintenancePanel } from './MaintenancePanel'

function makeResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  })
}

describe('MaintenancePanel', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input)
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
              latest_backup: null,
              latest_drill: null,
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
        if (url.includes('/api/v1/recovery/backups')) {
          return Promise.resolve(
            makeResponse([
              {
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
              },
            ]),
          )
        }
        if (url.includes('/api/v1/recovery/drills')) {
          return Promise.resolve(
            makeResponse([
              {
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
    expect(screen.getByRole('button', { name: /Reconcile & reactivate/i })).toBeTruthy()
    expect(screen.getByRole('button', { name: /Create encrypted backup/i })).toBeTruthy()
  })
})
