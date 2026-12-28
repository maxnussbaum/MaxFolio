import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { SettingsPanel } from './SettingsPanel'

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

const baseStatus = {
  auth_mode: 'local_optional',
  bootstrapped: false,
  auth_required: false,
  remote_access_requires_auth: true,
  lockdown: {
    active: false,
    reason: '',
    triggered_by: '',
    triggered_at: null,
    cleared_by: null,
    cleared_at: null,
  },
  active_session_count: 1,
  active_machine_identity_count: 1,
  active_secret_count: 1,
  household_visibility: {
    owner_id: 'owner',
    visibility: 'owner_only',
    multi_owner_enabled: false,
  },
  research_credential_isolation: 'fail_closed',
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

function renderPanel() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <SettingsPanel />
    </QueryClientProvider>,
  )
}

test('renders security posture, lockdown validation, and research isolation check', async () => {
  const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url
    if (url.includes('/api/v1/security/status')) return jsonResponse(baseStatus)
    if (url.includes('/api/v1/security/sessions')) {
      return jsonResponse([
        {
          session_id: 'sess-1',
          client_label: 'laptop',
          is_remote: false,
          reauthenticated_at: '2026-12-28T12:00:00Z',
          expires_at: '2026-12-28T20:00:00Z',
          revoked_at: null,
          created_at: '2026-12-28T12:00:00Z',
        },
      ])
    }
    if (url.includes('/api/v1/security/machine-identities')) return jsonResponse([])
    if (url.includes('/api/v1/security/secrets')) return jsonResponse([])
    if (url.includes('/api/v1/security/audit-events')) {
      return jsonResponse([
        {
          event_id: 'sec-1',
          event_type: 'auth_denied',
          actor_kind: 'anonymous',
          actor_id: 'remote',
          environment: 'system',
          outcome: 'denied',
          reason_code: 'missing_or_invalid_auth',
          redacted_metadata: {},
          correlation_id: null,
          created_at: '2026-12-28T12:00:00Z',
        },
      ])
    }
    if (url.includes('/api/v1/security/check-credential-access')) {
      return jsonResponse({
        allowed: false,
        reason: 'Research context is unconditionally denied non-research or execution credentials',
      })
    }
    return jsonResponse({}, 404)
  })

  renderPanel()

  await waitFor(() => {
    expect(screen.getByText(/Remote auth: required/i)).toBeTruthy()
    expect(screen.getByText(/Lockdown: clear/i)).toBeTruthy()
    expect(screen.getByText(/laptop \(local\)/i)).toBeTruthy()
    expect(screen.getByText('auth_denied')).toBeTruthy()
  })

  fireEvent.click(screen.getByRole('button', { name: 'Clear' }))
  expect(screen.getByText(/Type "UNLOCK SYSTEM"/i)).toBeTruthy()

  fireEvent.change(screen.getByLabelText('Unlock confirmation phrase'), {
    target: { value: 'UNLOCK SYSTEM' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Clear' }))
  expect(screen.getByText(/A non-empty reason is required/i)).toBeTruthy()

  fireEvent.click(screen.getByRole('button', { name: /Test research credential denial/i }))
  await waitFor(() => {
    expect(screen.getByText(/Denied as expected/i)).toBeTruthy()
  })
  expect(fetchSpy).toHaveBeenCalled()
})

test('handles bootstrap with recovery codes, lockdown engage, and clear success', async () => {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url
    if (url.includes('/api/v1/security/status')) return jsonResponse(baseStatus)
    if (url.includes('/api/v1/security/sessions')) return jsonResponse([])
    if (url.includes('/api/v1/security/machine-identities')) return jsonResponse([])
    if (url.includes('/api/v1/security/secrets')) return jsonResponse([])
    if (url.includes('/api/v1/security/audit-events')) return jsonResponse([])
    if (url.includes('/api/v1/security/bootstrap')) {
      return jsonResponse({
        account: {
          bootstrapped: true,
          auth_required: true,
          reauth_window_seconds: 300,
          locked_until: null,
          bootstrap_completed_at: '2026-12-28T12:00:00Z',
        },
        recovery_codes: ['aaa-bbb-ccc', 'ddd-eee-fff'],
      })
    }
    if (url.includes('/api/v1/security/lockdown/trigger')) {
      return jsonResponse({
        active: true,
        reason: 'drill',
        triggered_by: 'owner',
        triggered_at: '2026-12-28T12:00:00Z',
        cleared_by: null,
        cleared_at: null,
      })
    }
    if (url.includes('/api/v1/security/lockdown/clear')) {
      return jsonResponse({
        active: false,
        reason: 'cleared: done',
        triggered_by: 'owner',
        triggered_at: '2026-12-28T12:00:00Z',
        cleared_by: 'owner',
        cleared_at: '2026-12-28T12:05:00Z',
      })
    }
    return jsonResponse({}, 404)
  })

  renderPanel()
  await waitFor(() => expect(screen.getByRole('button', { name: 'Bootstrap owner' })).toBeTruthy())

  // Short password rejected client-side
  fireEvent.change(screen.getByPlaceholderText('Enter password'), { target: { value: 'short' } })
  fireEvent.click(screen.getByRole('button', { name: 'Bootstrap owner' }))
  expect(screen.getByText(/at least 12 characters/i)).toBeTruthy()

  // Valid bootstrap displays recovery codes and allows dismissing them
  fireEvent.change(screen.getByPlaceholderText('Enter password'), {
    target: { value: 'correct-horse-battery-staple' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Bootstrap owner' }))
  await waitFor(() => {
    expect(screen.getByText('aaa-bbb-ccc')).toBeTruthy()
    expect(screen.getByText(/Owner password configured/i)).toBeTruthy()
  })
  fireEvent.click(screen.getByRole('button', { name: /I saved my recovery codes/i }))
  expect(screen.queryByText('aaa-bbb-ccc')).toBeNull()

  // Engage lockdown
  fireEvent.change(screen.getByLabelText('Lockdown reason'), { target: { value: 'drill' } })
  fireEvent.click(screen.getByRole('button', { name: 'Engage' }))
  await waitFor(() => expect(screen.getByText(/Persistent lockdown engaged/i)).toBeTruthy())

  // Clear lockdown
  fireEvent.change(screen.getByLabelText('Unlock confirmation phrase'), {
    target: { value: 'UNLOCK SYSTEM' },
  })
  fireEvent.change(screen.getByLabelText('Clear lockdown reason'), { target: { value: 'done' } })
  fireEvent.click(screen.getByRole('button', { name: 'Clear' }))
  await waitFor(() => expect(screen.getByText(/Persistent lockdown cleared/i)).toBeTruthy())
})

test('handles sign-in, step-up reauth, sign-out, and revoke actions with error feedback', async () => {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url
    if (url.includes('/api/v1/security/status')) {
      return jsonResponse({
        ...baseStatus,
        bootstrapped: true,
        auth_required: true,
        lockdown: { ...baseStatus.lockdown, active: true, reason: 'incident' },
      })
    }
    if (url.includes('/api/v1/security/sessions/sess-1/revoke')) return jsonResponse({}, 500)
    if (url.includes('/api/v1/security/sessions')) {
      return jsonResponse([
        {
          session_id: 'sess-1',
          client_label: 'desktop',
          is_remote: true,
          reauthenticated_at: '2026-12-28T12:00:00Z',
          expires_at: '2026-12-28T20:00:00Z',
          revoked_at: null,
          created_at: '2026-12-28T12:00:00Z',
        },
      ])
    }
    if (url.includes('/api/v1/security/secrets/vsec-1/revoke')) return jsonResponse({ secret_id: 'vsec-1' })
    if (url.includes('/api/v1/security/secrets')) {
      return jsonResponse([
        {
          secret_id: 'vsec-1',
          name: 'api_key',
          environment: 'research',
          purpose: 'market_data_readonly',
          key_version: 1,
          status: 'active',
          rotated_from_id: null,
          created_at: '2026-12-28T12:00:00Z',
          revoked_at: null,
        },
      ])
    }
    if (url.includes('/api/v1/security/machine-identities/mid-1/revoke')) return jsonResponse({ identity_id: 'mid-1' })
    if (url.includes('/api/v1/security/machine-identities')) {
      return jsonResponse([
        {
          identity_id: 'mid-1',
          name: 'research-bot',
          environment: 'research',
          scopes: ['research_read'],
          expires_at: '2027-01-28T12:00:00Z',
          revoked_at: null,
          last_used_at: null,
          created_at: '2026-12-28T12:00:00Z',
        },
      ])
    }
    if (url.includes('/api/v1/security/audit-events')) return jsonResponse([])
    if (url.includes('/api/v1/security/login')) return jsonResponse({ session: {} })
    if (url.includes('/api/v1/security/reauth')) return jsonResponse({ session_id: 'sess-1' })
    if (url.includes('/api/v1/security/logout')) return jsonResponse({ status: 'logged_out' })
    return jsonResponse({}, 404)
  })

  renderPanel()
  await waitFor(() => {
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeTruthy()
    expect(screen.getByText(/Active reason: incident/i)).toBeTruthy()
  })

  fireEvent.change(screen.getByPlaceholderText('Enter password'), {
    target: { value: 'valid-owner-password' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
  await waitFor(() => expect(screen.getByText('Signed in.')).toBeTruthy())

  fireEvent.change(screen.getByPlaceholderText('Enter password'), {
    target: { value: 'valid-owner-password' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Step-up reauth' }))
  await waitFor(() => expect(screen.getByText(/Step-up re-authentication verified/i)).toBeTruthy())

  fireEvent.click(screen.getByRole('button', { name: 'Sign out' }))
  await waitFor(() => expect(screen.getByText(/Session revoked and signed out/i)).toBeTruthy())

  // Revoke buttons: session returns 500 -> shows error; secret & machine ID succeed
  const revokeButtons = screen.getAllByRole('button', { name: 'Revoke' })
  const [sessionRevokeButton, secretRevokeButton, machineRevokeButton] = revokeButtons
  if (!sessionRevokeButton || !secretRevokeButton || !machineRevokeButton) {
    throw new Error('Expected session, secret, and machine identity revoke buttons')
  }
  fireEvent.click(sessionRevokeButton)
  await waitFor(() => expect(screen.getByText(/Failed to revoke session/i)).toBeTruthy())

  fireEvent.click(secretRevokeButton)
  fireEvent.click(machineRevokeButton)
})
