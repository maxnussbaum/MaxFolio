import { cleanup, fireEvent, render } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { axe } from 'vitest-axe'
import { afterEach, beforeEach, describe, expect, test } from 'vitest'
import { Shell } from './Shell'

beforeEach(() => {
  localStorage.clear()
})

afterEach(cleanup)

function renderShell() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <Shell status="API ready" />
    </QueryClientProvider>,
  )
}

describe('accessibility (axe-core WCAG 2.2 AA)', () => {
  test('Overview has no axe violations across light, dark, and contrast themes', async () => {
    const { container, getByRole } = renderShell()
    const select = getByRole('combobox', { name: 'Appearance' })

    for (const theme of ['light', 'dark', 'contrast'] as const) {
      fireEvent.change(select, { target: { value: theme } })
      const results = await axe(container, {
        rules: {
          // jsdom lacks computed CSS layout for color-contrast; verified in real Chromium
          'color-contrast': { enabled: false },
        },
      })
      expect(results.violations, `axe violations in ${theme}`).toEqual([])
    }
  }, 15_000)

  test('Privacy-masked Overview, Markets, and Operations views have no axe violations', async () => {
    const { container, getByRole } = renderShell()
    fireEvent.click(getByRole('switch', { name: 'Privacy mask' }))

    const overviewResults = await axe(container, {
      rules: { 'color-contrast': { enabled: false } },
    })
    expect(overviewResults.violations).toEqual([])

    fireEvent.click(getByRole('button', { name: /Markets/i }))
    const marketsResults = await axe(container, {
      rules: { 'color-contrast': { enabled: false } },
    })
    expect(marketsResults.violations).toEqual([])

    fireEvent.click(getByRole('button', { name: /Operations/i }))
    const opsResults = await axe(container, {
      rules: { 'color-contrast': { enabled: false } },
    })
    expect(opsResults.violations).toEqual([])
  })

  test('M05b configuration showcase and wizard have no axe violations across themes', async () => {
    const { container, findByRole, getByRole } = renderShell()
    const useFixtureBtn = await findByRole('button', { name: /Use bundled synthetic fixture/i })
    fireEvent.click(useFixtureBtn)

    const select = getByRole('combobox', { name: 'Appearance' })
    for (const theme of ['light', 'dark', 'contrast'] as const) {
      fireEvent.change(select, { target: { value: theme } })
      const editorResults = await axe(container, {
        rules: { 'color-contrast': { enabled: false } },
      })
      expect(editorResults.violations, `M05b editor axe violations in ${theme}`).toEqual([])
    }

    fireEvent.click(getByRole('tab', { name: 'Resumable Wizard' }))
    const wizardResults = await axe(container, {
      rules: { 'color-contrast': { enabled: false } },
    })
    expect(wizardResults.violations, 'M05b wizard axe violations').toEqual([])
  })

  test('M05c workspace showcase has no axe violations across themes and privacy mask', async () => {
    const { container, getByRole } = renderShell()
    const select = getByRole('combobox', { name: 'Appearance' })
    for (const theme of ['light', 'dark', 'contrast'] as const) {
      fireEvent.change(select, { target: { value: theme } })
      const results = await axe(container, {
        rules: { 'color-contrast': { enabled: false } },
      })
      expect(results.violations, `M05c axe violations in ${theme}`).toEqual([])
    }

    fireEvent.click(getByRole('switch', { name: 'Privacy mask' }))
    const maskedResults = await axe(container, {
      rules: { 'color-contrast': { enabled: false } },
    })
    expect(maskedResults.violations, 'M05c masked axe violations').toEqual([])
  })
})
