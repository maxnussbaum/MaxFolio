import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import { PreferencesProvider } from '../PreferencesProvider'
import { TooltipProvider } from '../ui'
import { ChartSyncProvider, useChartSync } from './ChartSyncProvider'
import { HistoricalModeGuard } from './HistoricalModeGuard'
import { useWorkspace } from './WorkspaceProvider'
import { WorkspaceShowcaseCard } from './WorkspaceShowcaseCard'
import { SYNTHETIC_TIME_SERIES } from '../../domain/timeSeriesFixtures'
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

  test('daily return and allocation drift table fallbacks support drill-down and chart switch', () => {
    renderShowcase()
    const dailyWidget = screen.getByTestId('workspace-widget-daily_return')
    fireEvent.click(within(dailyWidget).getByRole('button', { name: 'Table' }))
    expect(within(dailyWidget).getByRole('button', { name: 'Inspect evidence for 2026-05-15' })).toBeTruthy()
    fireEvent.click(within(dailyWidget).getByRole('button', { name: 'Chart' }))

    const driftWidget = screen.getByTestId('workspace-widget-allocation_drift')
    fireEvent.click(within(driftWidget).getByRole('button', { name: 'Table' }))
    fireEvent.click(within(driftWidget).getByRole('button', { name: 'Inspect evidence for 2026-05-15' }))

    const dialog = screen.getByRole('dialog')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Inspect as historical as-of' }))
    expect(screen.getByText('Latest')).toBeTruthy()
  })

  test('custom date range, empty range state, empty save validation, and move buttons work', () => {
    renderShowcase()

    // Empty name save error
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(screen.getByText('Workspace name is required.')).toBeTruthy()

    // Custom date range & inverted empty range state
    const fromInput = screen.getByLabelText('Range start date')
    const toInput = screen.getByLabelText('Range end date')
    fireEvent.change(fromInput, { target: { value: '2026-05-10' } })
    fireEvent.change(toInput, { target: { value: '2026-05-15' } })
    expect(screen.getAllByText('6 dated points shown')).toHaveLength(3)

    fireEvent.change(fromInput, { target: { value: '2026-05-15' } })
    fireEvent.change(toInput, { target: { value: '2026-05-01' } })
    expect(screen.getAllByText('No synthetic observations in selected range.')).toHaveLength(3)

    // Move Down / Move Up keyboard controls
    const valueWidget = screen.getByTestId('workspace-widget-portfolio_value')
    fireEvent.click(within(valueWidget).getByRole('button', { name: 'Layout controls' }))
    fireEvent.click(within(valueWidget).getByRole('button', { name: 'Move Portfolio vs Benchmark down' }))
    fireEvent.click(within(valueWidget).getByRole('button', { name: 'Move Portfolio vs Benchmark up' }))
    expect(screen.getByText('Moved Portfolio vs Benchmark up.')).toBeTruthy()
  })

  test('valid JSON import of single non-default workspace updates range and hides Delete button', () => {
    renderShowcase()
    fireEvent.click(screen.getByRole('button', { name: 'Export / Import JSON' }))
    const textarea = screen.getByLabelText('Workspace JSON payload')
    const singleWs = JSON.stringify({
      version: 1,
      activeWorkspaceId: 'ws_solo',
      workspaces: [
        {
          id: 'ws_solo',
          name: 'Solo Custom',
          layout: [
            { i: 'portfolio_value', x: 0, y: 0, w: 12, h: 4, minW: 4, minH: 3 },
          ],
          hiddenWidgets: [],
          rangePreset: '1M',
          asOfDate: '2026-05-10',
        },
      ],
    })
    fireEvent.change(textarea, { target: { value: singleWs } })
    fireEvent.click(screen.getByRole('button', { name: 'Import JSON' }))

    expect(screen.getByText('Imported 1 saved workspace(s).')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Delete workspace Solo Custom' })).toBeNull()
    expect(screen.getByText('25 dated points shown')).toBeTruthy()
    expect(screen.getByText('Historical mode')).toBeTruthy()
  })

  test('workspace selector switches between saved workspaces cleanly', () => {
    renderShowcase()
    const select = screen.getByRole('combobox', { name: 'Saved workspace' })
    fireEvent.change(select, { target: { value: 'ws_risk_focus' } })
    expect(screen.getAllByText('30 dated points shown')).toHaveLength(3)
  })

  test('saving beyond MAX_SAVED_WORKSPACES fails closed with validation error', () => {
    const workspaces = Array.from({ length: 25 }, (_, i) => ({
      id: i === 0 ? 'ws_default' : `ws_${i}`,
      name: i === 0 ? 'Default Overview' : `Desk ${i}`,
      layout: [{ i: 'portfolio_value', x: 0, y: 0, w: 12, h: 4 }],
      hiddenWidgets: [],
      rangePreset: '3M',
      asOfDate: null,
    }))
    localStorage.setItem(
      WORKSPACE_STORAGE_KEY,
      JSON.stringify({ version: 1, activeWorkspaceId: 'ws_default', workspaces }),
    )
    renderShowcase()
    fireEvent.change(screen.getByPlaceholderText('New workspace name'), {
      target: { value: 'Overflow Desk' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(screen.getByText('Maximum of 25 saved workspaces reached.')).toBeTruthy()
  })

  test('hiding all widgets displays restore empty state', () => {
    renderShowcase()
    for (const [id, title] of [
      ['portfolio_value', 'Portfolio vs Benchmark'],
      ['daily_return', 'Daily Return vs Benchmark'],
      ['allocation_drift', 'Allocation Drift'],
    ] as const) {
      const widget = screen.getByTestId(`workspace-widget-${id}`)
      fireEvent.click(within(widget).getByRole('button', { name: 'Layout controls' }))
      fireEvent.click(within(widget).getByRole('button', { name: `Hide ${title}` }))
    }
    expect(
      screen.getByText(/All widgets are hidden in this workspace/),
    ).toBeTruthy()
  })

  test('evidence dialog renders delayed and unknown provenance badges', () => {
    renderShowcase()
    fireEvent.click(screen.getByRole('button', { name: 'ALL' }))
    const widget = screen.getByTestId('workspace-widget-portfolio_value')
    fireEvent.click(within(widget).getByRole('button', { name: 'Table' }))

    const delayedDate = SYNTHETIC_TIME_SERIES[29]!.date
    fireEvent.click(
      within(widget).getByRole('button', { name: `Inspect evidence for ${delayedDate}` }),
    )
    expect(within(screen.getByRole('dialog')).getByText('delayed')).toBeTruthy()
    fireEvent.keyDown(screen.getByRole('dialog'), { key: 'Escape' })

    const unknownDate = SYNTHETIC_TIME_SERIES[45]!.date
    fireEvent.click(
      within(widget).getByRole('button', { name: `Inspect evidence for ${unknownDate}` }),
    )
    expect(within(screen.getByRole('dialog')).getByText('unknown')).toBeTruthy()
  })

  test('useChartSync and useWorkspace throw clear errors outside providers', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {})
    function BadSync() {
      useChartSync()
      return null
    }
    function BadWorkspace() {
      useWorkspace()
      return null
    }
    expect(() => render(<BadSync />)).toThrow(/ChartSyncProvider/)
    expect(() => render(<BadWorkspace />)).toThrow(/WorkspaceProvider/)
    spy.mockRestore()
  })
})
