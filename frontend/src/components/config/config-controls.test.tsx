import * as React from 'react'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import {
  BUNDLED_CONFIG_TEMPLATES,
  BUNDLED_ONBOARDING_SCHEMA,
  BUNDLED_STRATEGY_SCHEMA,
} from '../../domain/configFixtures'
import { getSchemaDefaults } from '../../domain/configSchema'
import { PreferencesProvider } from '../PreferencesProvider'
import { TooltipProvider } from '../ui'
import {
  ConfigSchemaForm,
  ConfigWizard,
  RevisionDiffViewer,
  RiskExampleExplorer,
  TemplatePicker,
} from './index'

beforeEach(() => {
  localStorage.clear()
})

afterEach(cleanup)

function wrapTooltip(node: React.ReactNode) {
  return <TooltipProvider delayDuration={0}>{node}</TooltipProvider>
}

describe('M05b config & explanation controls', () => {
  test('ConfigSchemaForm renders typed fields, validation error, reset button, glossary, and progressive formula', () => {
    const onChange = vi.fn()
    const onReset = vi.fn()
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    const values = { ...defaults, drift_band_bps: 300 }

    render(
      wrapTooltip(
        <ConfigSchemaForm
          schema={BUNDLED_STRATEGY_SCHEMA}
          values={values}
          errors={{ drift_band_bps: 'Drift Band (bps) must be at least 50.' }}
          onChange={onChange}
          onResetField={onReset}
        />,
      ),
    )

    expect(screen.getByRole('alert').textContent).toContain('Drift Band (bps) must be at least 50.')
    fireEvent.click(screen.getByRole('button', { name: 'Reset Drift Band (bps) to default' }))
    expect(onReset).toHaveBeenCalledWith('drift_band_bps')

    fireEvent.click(screen.getByRole('button', { name: 'Why this default for Drift Band (bps)' }))
    expect(screen.getByText(/Default rationale:/i)).toBeTruthy()

    fireEvent.click(
      screen.getByRole('button', { name: 'Show technical formula for Drift Band (bps)' }),
    )
    expect(screen.getByText(/drift_bps = max_i/i)).toBeTruthy()

    const glossaryBtn = screen.getAllByRole('button', { name: 'Glossary: Basis Points (bps)' })[0]!
    fireEvent.click(glossaryBtn)
    expect(screen.getAllByText(/One hundredth of one percent/i).length).toBeGreaterThan(0)
  })

  test('ConfigSchemaForm triggers onChange for text, number, select, boolean, and symbol_list', () => {
    const onChange = vi.fn()
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)

    render(
      wrapTooltip(
        <ConfigSchemaForm
          schema={BUNDLED_STRATEGY_SCHEMA}
          values={defaults}
          errors={{}}
          onChange={onChange}
        />,
      ),
    )

    fireEvent.change(screen.getByLabelText('Strategy Label'), { target: { value: 'New Name' } })
    expect(onChange).toHaveBeenCalledWith('strategy_label', 'New Name')

    fireEvent.change(screen.getByLabelText('Drift Band (bps)'), { target: { value: '450' } })
    expect(onChange).toHaveBeenCalledWith('drift_band_bps', 450)

    fireEvent.change(screen.getByLabelText('Tax Awareness Mode'), {
      target: { value: 'ignore_taxes' },
    })
    expect(onChange).toHaveBeenCalledWith('tax_awareness_mode', 'ignore_taxes')

    fireEvent.click(screen.getByRole('switch', { name: 'Flag drift reviews automatically' }))
    expect(onChange).toHaveBeenCalledWith('auto_rebalance_enabled', false)

    fireEvent.change(screen.getByLabelText('Synthetic Symbols'), {
      target: { value: 'EQ_CORE, BOND_CORE' },
    })
    expect(onChange).toHaveBeenCalledWith('watchlist_symbols', ['EQ_CORE', 'BOND_CORE'])
  })

  test('TemplatePicker previews template values in a dialog and applies as draft', () => {
    const onApply = vi.fn()
    const templates = BUNDLED_CONFIG_TEMPLATES.filter((t) => t.schema_id === 'strategy_allocation')

    render(
      <TemplatePicker
        schema={BUNDLED_STRATEGY_SCHEMA}
        templates={templates}
        onApplyTemplate={onApply}
      />,
    )

    const previewButtons = screen.getAllByRole('button', { name: /Preview/i })
    fireEvent.click(previewButtons[1]!)
    expect(screen.getByRole('dialog')).toBeTruthy()
    expect(screen.getByText('300 bps (3.00%)')).toBeTruthy()

    const dialogApply = screen
      .getByRole('dialog')
      .querySelectorAll('button')
    const applyBtn = Array.from(dialogApply).find((btn) =>
      btn.textContent?.includes('Apply as draft'),
    )
    expect(applyBtn).toBeTruthy()
    fireEvent.click(applyBtn!)
    expect(onApply).toHaveBeenCalledWith(templates[1])
  })

  test('RevisionDiffViewer shows summary and toggles changed-only filter', () => {
    const baseline = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    const draft = { ...baseline, drift_band_bps: 300 }

    const { rerender } = render(
      <RevisionDiffViewer schema={BUNDLED_STRATEGY_SCHEMA} baseline={baseline} draft={draft} />,
    )
    expect(screen.getByText(/1 pending change\(s\)/i)).toBeTruthy()

    fireEvent.click(screen.getByRole('switch', { name: 'Show only changed fields' }))
    expect(screen.getByText('Drift Band (bps)')).toBeTruthy()

    rerender(
      <RevisionDiffViewer schema={BUNDLED_STRATEGY_SCHEMA} baseline={baseline} draft={baseline} />,
    )
    expect(screen.getByText(/No fields differ from the baseline revision/i)).toBeTruthy()
  })

  test('RiskExampleExplorer updates drawdown estimate and respects privacy masking', () => {
    const example = BUNDLED_STRATEGY_SCHEMA.risk_examples[0]!
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)

    const { rerender } = render(
      <PreferencesProvider>
        <RiskExampleExplorer
          schema={BUNDLED_STRATEGY_SCHEMA}
          example={example}
          values={defaults}
          locale="en-US"
          masked={false}
        />
      </PreferencesProvider>,
    )
    expect(screen.getByText('-$18,000.00')).toBeTruthy()

    const slider = screen.getByRole('slider')
    fireEvent.change(slider, { target: { value: '-40' } })
    expect(screen.getByText('-$36,000.00')).toBeTruthy()

    rerender(
      <PreferencesProvider>
        <RiskExampleExplorer
          schema={BUNDLED_STRATEGY_SCHEMA}
          example={example}
          values={defaults}
          locale="en-US"
          masked
        />
      </PreferencesProvider>,
    )
    expect(screen.queryByText('-$36,000.00')).toBeNull()
    expect(screen.getAllByText('••••••').length).toBeGreaterThanOrEqual(2)
  })

  test('ConfigWizard persists edits, advances, revisits sections, and resets saved draft', () => {
    const onComplete = vi.fn()
    const { unmount } = render(
      wrapTooltip(<ConfigWizard schema={BUNDLED_ONBOARDING_SCHEMA} onComplete={onComplete} />),
    )

    const nicknameInput = screen.getByLabelText('Account Nickname') as HTMLInputElement
    fireEvent.change(nicknameInput, { target: { value: 'Updated Paper Profile' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save & Continue' }))
    expect(screen.getByRole('heading', { name: '2. Access Mode' })).toBeTruthy()

    unmount()

    render(wrapTooltip(<ConfigWizard schema={BUNDLED_ONBOARDING_SCHEMA} onComplete={onComplete} />))
    expect(screen.getByText(/Resumed your saved draft/i)).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: /1\. Profile Basics/i }))
    expect((screen.getByLabelText('Account Nickname') as HTMLInputElement).value).toBe(
      'Updated Paper Profile',
    )

    fireEvent.click(screen.getByRole('button', { name: /3\. Currency & Cadence/i }))
    fireEvent.click(screen.getByRole('button', { name: 'Validate & Finish' }))
    expect(onComplete).toHaveBeenCalledTimes(1)

    fireEvent.click(screen.getByRole('button', { name: 'Reset saved draft' }))
    expect(screen.queryByText(/Resumed your saved draft/i)).toBeNull()
  })

  test('RevisionDiffViewer masks Baseline and Draft values when masked is true', () => {
    const baseline = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    const draft = { ...baseline, drift_band_bps: 300 }

    render(
      <RevisionDiffViewer
        schema={BUNDLED_STRATEGY_SCHEMA}
        baseline={baseline}
        draft={draft}
        masked
      />,
    )
    expect(screen.queryByText('500 bps (5.00%)')).toBeNull()
    expect(screen.queryByText('300 bps (3.00%)')).toBeNull()
    expect(screen.getAllByText('••••••').length).toBeGreaterThanOrEqual(2)
  })

  test('symbol_list input preserves trailing comma while typing multiple symbols', () => {
    const onChange = vi.fn()
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    render(
      wrapTooltip(
        <ConfigSchemaForm
          schema={BUNDLED_STRATEGY_SCHEMA}
          values={defaults}
          errors={{}}
          onChange={onChange}
        />,
      ),
    )

    const input = screen.getByLabelText('Synthetic Symbols') as HTMLInputElement
    fireEvent.change(input, { target: { value: 'EQ_CORE, ' } })
    expect(input.value).toBe('EQ_CORE, ')
    expect(onChange).toHaveBeenCalledWith('watchlist_symbols', ['EQ_CORE'])
  })

  test('ConfigWizard jumps back to earlier step and shows alert when Validate & Finish finds errors', () => {
    const onComplete = vi.fn()
    render(
      wrapTooltip(<ConfigWizard schema={BUNDLED_ONBOARDING_SCHEMA} onComplete={onComplete} />),
    )

    const nicknameInput = screen.getByLabelText('Account Nickname') as HTMLInputElement
    fireEvent.change(nicknameInput, { target: { value: 'a' } })
    fireEvent.click(screen.getByRole('button', { name: /3\. Currency & Cadence/i }))
    fireEvent.click(screen.getByRole('button', { name: 'Validate & Finish' }))

    expect(onComplete).not.toHaveBeenCalled()
    expect(screen.getByRole('heading', { name: '1. Profile Basics' })).toBeTruthy()
    expect(screen.getByText(/Found 1 validation issue/i)).toBeTruthy()
  })
})
