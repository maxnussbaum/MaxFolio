import * as React from 'react'
import {
  DEFAULT_PREFERENCES,
  loadPreferences,
  parsePreferencesJson,
  savePreferences,
  serializePreferences,
  type Density,
  type ParseResult,
  type StorageLike,
  type Theme,
  type UiPreferences,
} from '../domain/preferences'

interface PreferencesContextValue {
  prefs: UiPreferences
  setTheme: (theme: Theme) => void
  setDensity: (density: Density) => void
  togglePrivacyMask: () => void
  setPrivacyMask: (masked: boolean) => void
  exportJson: () => string
  importJson: (raw: string) => ParseResult<UiPreferences>
  resetPreferences: () => void
}

const PreferencesContext = React.createContext<PreferencesContextValue | null>(null)

function getBrowserStorage(): StorageLike | null {
  if (typeof window === 'undefined') {
    return null
  }
  try {
    return window.localStorage
  } catch {
    return null
  }
}

export interface PreferencesProviderProps {
  children: React.ReactNode
  storage?: StorageLike | null
}

export function PreferencesProvider({ children, storage }: PreferencesProviderProps) {
  const activeStorage = storage === undefined ? getBrowserStorage() : storage
  const [prefs, setPrefs] = React.useState<UiPreferences>(() => loadPreferences(activeStorage))

  React.useEffect(() => {
    const root = document.documentElement
    const prevTheme = root.getAttribute('data-theme')
    const prevDensity = root.getAttribute('data-density')
    root.setAttribute('data-theme', prefs.theme)
    root.setAttribute('data-density', prefs.density)
    return () => {
      if (prevTheme === null) {
        root.removeAttribute('data-theme')
      } else {
        root.setAttribute('data-theme', prevTheme)
      }
      if (prevDensity === null) {
        root.removeAttribute('data-density')
      } else {
        root.setAttribute('data-density', prevDensity)
      }
    }
  }, [prefs.density, prefs.theme])

  const update = React.useCallback(
    (updater: (prev: UiPreferences) => UiPreferences) => {
      setPrefs((prev) => {
        const next = updater(prev)
        savePreferences(activeStorage, next)
        return next
      })
    },
    [activeStorage],
  )

  const value = React.useMemo<PreferencesContextValue>(
    () => ({
      prefs,
      setTheme: (theme) => update((prev) => ({ ...prev, theme })),
      setDensity: (density) => update((prev) => ({ ...prev, density })),
      togglePrivacyMask: () => update((prev) => ({ ...prev, privacyMask: !prev.privacyMask })),
      setPrivacyMask: (privacyMask) => update((prev) => ({ ...prev, privacyMask })),
      exportJson: () => serializePreferences(prefs),
      importJson: (raw) => {
        const result = parsePreferencesJson(raw)
        if (result.ok) {
          update(() => result.value)
        }
        return result
      },
      resetPreferences: () => update(() => ({ ...DEFAULT_PREFERENCES })),
    }),
    [prefs, update],
  )

  return <PreferencesContext.Provider value={value}>{children}</PreferencesContext.Provider>
}

export function usePreferences(): PreferencesContextValue {
  const ctx = React.useContext(PreferencesContext)
  if (!ctx) {
    throw new Error('usePreferences must be used within PreferencesProvider')
  }
  return ctx
}
