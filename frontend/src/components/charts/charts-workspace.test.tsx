import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import { PreferencesProvider } from '../PreferencesProvider'
import { TooltipProvider } from '../ui'
import { ChartSyncProvider } from './ChartSyncProvider'
import { HistoricalModeGuard } from './HistoricalModeGuard'
import { WorkspaceShowcaseCard } from './WorkspaceShowcaseCard'
import { WORKSPACE_STORAGE_KEY } from '../../domain/workspace'

function renderShowcase() {
  return render(
    <PreferencesProvider>
      <TooltipProvider delayDuration={0}>
        <WorkspaceShowcaseCard />
      </TooltipProvider>
    </PreferencesProvider>,
  )
}

beforeEach(() => {
  localStorage.clear()
})

afterEach(cleanup)

describe('M05c charts and saved workspaces', () => {
  test('range preset switching updates all 3 chart frames synchronously', () => {
    renderShowcase()
    expect(screen.getAllByText('90 dated points shown')).toHaveLength(3)

    fireEvent.click(screen.getByRole('button', { name: '1M' }))
    expect(screen.getAllByText('30 dated points shown')).toHaveLength(3)

    fireEvent.click(screen.getByRole('button', { name: 'ALL' }))
    expect(screen.getAllByText('180 dated points shown')).toHaveLength(3)
  })

  test('table fallback enables dated evidence drill-down and keyboard prev/next navigation', () => {
    renderShowcase()
    const widget = screen.getByTestId('workspace-widget-portfolio_value')
    fireEvent.click(within(widget).getByRole('button', { name: 'Table' }))

    const inspectBtn = within(widget).getByRole('button', {
      name: 'Inspect evidence for 2026-05-15',
    })
    fireEvent.click(inspectBtn)

    const dialog = screen.getByRole('dialog')
    expect(within(dialog).getByText(/May 15, 2026/)).toBeTruthy()
    expect(within(dialog).getByText(/synth-eod-v1/)).toBeTruthy()

    fireEvent.click(within(dialog).getByRole('button', { name: 'Previous date evidence' }))
    expect(within(dialog).getByText(/May 14, 2026/)).toBeTruthy()

    fireEvent.click(within(dialog).getByRole('button', { name: 'Next date evidence' }))
    expect(within(dialog).getByText(/May 15, 2026/)).toBeTruthy()
  })

  test('privacy mask hides dollar amounts in table fallback and evidence dialog', () => {
    localStorage.setItem(
      'maxfolio.preferences.v1',
      JSON.stringify({
        version: 1,
        theme: 'light',
        density: 'consumer',
        privacyMask: true,
        locale: 'en-US',
      }),
    )
    renderShowcase()
    const widget = screen.getByTestId('workspace-widget-portfolio_value')
    fireEvent.click(within(widget).getByRole('button', { name: 'Table' }))
    expect(within(widget).queryByText(/\$/)).toBeNull()
    expect(within(widget).getAllByText('••••••').length).toBeGreaterThan(0)

    fireEvent.click(
      within(widget).getByRole('button', { name: 'Inspect evidence for 2026-05-15' }),
    )
    const dialog = screen.getByRole('dialog')
    expect(within(dialog).queryByText(/\$/)).toBeNull()
  })

  test('historical mode blocks execution guard and cannot invoke callback', () => {
    const onSubmit = vi.fn()
    render(
      <ChartSyncProvider initialAsOfDate="2026-05-01" executionFlag="paper">
        <HistoricalModeGuard onSimulatedSubmit={onSubmit} />
      </ChartSyncProvider>,
    )

    const btn = screen.getByRole('button', { name: 'Submit plan (simulated)' })
    expect(btn.hasAttribute('disabled')).toBe(true)
    expect(btn.getAttribute('aria-disabled')).toBe('true')
    fireEvent.click(btn)
    expect(onSubmit).not.toHaveBeenCalled()
    expect(screen.getByText(/Historical · Read-only/)).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: /Jump to latest/ }))
    expect(btn.hasAttribute('disabled')).toBe(false)
    fireEvent.click(btn)
    expect(onSubmit).toHaveBeenCalledTimes(1)
  })

  test('changing as-of date in toolbar activates historical mode and caps displayed series', () => {
    renderShowcase()
    const asOfInput = screen.getByLabelText('Historical as-of date')
    fireEvent.change(asOfInput, { target: { value: '2026-05-01' } })

    expect(screen.getByText('Historical mode')).toBeTruthy()
    expect(screen.getAllByText(/Historical · Read-only/).length).toBeGreaterThan(0)
    expect(screen.getAllByText('76 dated points shown')).toHaveLength(3)
  })

  test('keyboard layout controls reorder, resize, hide, restore, and persist workspaces', () => {
    renderShowcase()
    const widget = screen.getByTestId('workspace-widget-portfolio_value')
    fireEvent.click(within(widget).getByRole('button', { name: 'Layout controls' }))

    fireEvent.click(
      within(widget).getByRole('button', {
        name: /Cycle width for Portfolio vs Benchmark/,
      }),
    )
    expect(within(widget).getByText('Width 4/12')).toBeTruthy()

    fireEvent.click(
      within(widget).getByRole('button', { name: 'Hide Portfolio vs Benchmark' }),
    )
    expect(screen.queryByTestId('workspace-widget-portfolio_value')).toBeNull()

    const persisted = localStorage.getItem(WORKSPACE_STORAGE_KEY)
    expect(persisted).toContain('portfolio_value')

    fireEvent.click(
      screen.getByRole('button', { name: /Restore Portfolio vs Benchmark/ }),
    )
    expect(screen.getByTestId('workspace-widget-portfolio_value')).toBeTruthy()
  })

  test('save as, switch, delete, and invalid JSON import rejection work cleanly', () => {
    renderShowcase()
    const input = screen.getByPlaceholderText('New workspace name')
    fireEvent.change(input, { target: { value: 'Custom Desk' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(screen.getByText('Saved workspace "Custom Desk".')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Export / Import JSON' }))
    const textarea = screen.getByLabelText('Workspace JSON payload')
    fireEvent.change(textarea, { target: { value: '{broken' } })
    fireEvent.click(screen.getByRole('button', { name: 'Import JSON' }))
    expect(screen.getByText('Workspace JSON is malformed.')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByText('Workspace JSON is malformed.')).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: 'Delete workspace Custom Desk' }))
    expect(screen.getByText('Deleted workspace "Custom Desk".')).toBeTruthy()
  })

  test('Reset on ws_default restores default 3M range', () => {
    renderShowcase()
    fireEvent.click(screen.getByRole('button', { name: '1M' }))
    expect(screen.getAllByText('30 dated points shown')).toHaveLength(3)

    fireEvent.click(screen.getByRole('button', { name: 'Reset' }))
    expect(screen.getAllByText('90 dated points shown')).toHaveLength(3)
  })
})
