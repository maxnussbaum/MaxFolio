import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, test } from 'vitest'
import { PreferencesProvider, usePreferences } from './PreferencesProvider'

afterEach(cleanup)

function Consumer() {
  const { prefs, setTheme, setDensity, setPrivacyMask, exportJson, importJson, resetPreferences } =
    usePreferences()
  return (
    <div>
      <span data-testid="state">{JSON.stringify(prefs)}</span>
      <button type="button" onClick={() => setTheme('contrast')}>
        Contrast
      </button>
      <button type="button" onClick={() => setDensity('professional')}>
        Compact
      </button>
      <button type="button" onClick={() => setPrivacyMask(true)}>
        Mask
      </button>
      <button
        type="button"
        onClick={() =>
          importJson(
            JSON.stringify({
              version: 1,
              theme: 'light',
              density: 'consumer',
              privacyMask: false,
              locale: 'en-US',
            }),
          )
        }
      >
        Import valid
      </button>
      <button type="button" onClick={() => importJson('{bad')}>
        Import bad
      </button>
      <button type="button" onClick={resetPreferences}>
        Reset
      </button>
      <pre data-testid="exported">{exportJson()}</pre>
    </div>
  )
}

describe('PreferencesProvider', () => {
  test('supports updates, export/import, invalid import fail-closed, and reset', () => {
    const map = new Map<string, string>()
    const storage = {
      getItem: (key: string) => map.get(key) ?? null,
      setItem: (key: string, value: string) => {
        map.set(key, value)
      },
    }

    render(
      <PreferencesProvider storage={storage}>
        <Consumer />
      </PreferencesProvider>,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Contrast' }))
    fireEvent.click(screen.getByRole('button', { name: 'Compact' }))
    fireEvent.click(screen.getByRole('button', { name: 'Mask' }))
    expect(screen.getByTestId('state').textContent).toContain('"theme":"contrast"')
    expect(screen.getByTestId('state').textContent).toContain('"density":"professional"')
    expect(screen.getByTestId('state').textContent).toContain('"privacyMask":true')

    fireEvent.click(screen.getByRole('button', { name: 'Import bad' }))
    expect(screen.getByTestId('state').textContent).toContain('"theme":"contrast"')

    fireEvent.click(screen.getByRole('button', { name: 'Import valid' }))
    expect(screen.getByTestId('state').textContent).toContain('"theme":"light"')

    fireEvent.click(screen.getByRole('button', { name: 'Reset' }))
    expect(screen.getByTestId('state').textContent).toContain('"theme":"system"')
  })
})
