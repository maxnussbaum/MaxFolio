export type Theme = 'system' | 'light' | 'dark' | 'contrast'
export type Density = 'consumer' | 'professional'

export interface UiPreferences {
  version: 1
  theme: Theme
  density: Density
  privacyMask: boolean
  locale: string
}

export interface StorageLike {
  getItem(key: string): string | null
  setItem(key: string, value: string): void
}

export type ParseResult<T> =
  | { ok: true; value: T }
  | { ok: false; error: string }

export const PREFERENCES_STORAGE_KEY = 'maxfolio.preferences.v1'
export const LEGACY_THEME_KEY = 'theme'

export const THEMES: readonly Theme[] = ['system', 'light', 'dark', 'contrast']
export const DENSITIES: readonly Density[] = ['consumer', 'professional']

export const DEFAULT_PREFERENCES: UiPreferences = {
  version: 1,
  theme: 'system',
  density: 'consumer',
  privacyMask: false,
  locale: 'en-US',
}

function isTheme(value: unknown): value is Theme {
  return typeof value === 'string' && THEMES.includes(value as Theme)
}

function isDensity(value: unknown): value is Density {
  return typeof value === 'string' && DENSITIES.includes(value as Density)
}

export function serializePreferences(prefs: UiPreferences): string {
  return JSON.stringify(prefs, null, 2)
}

export function parsePreferencesJson(raw: string): ParseResult<UiPreferences> {
  let parsed: unknown
  try {
    parsed = JSON.parse(raw)
  } catch {
    return { ok: false, error: 'Preferences file is not valid JSON.' }
  }

  if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
    return { ok: false, error: 'Preferences JSON must be an object.' }
  }

  const record = parsed as Record<string, unknown>
  if (record.version !== 1) {
    return { ok: false, error: 'Unsupported preferences schema version.' }
  }
  if (!isTheme(record.theme)) {
    return { ok: false, error: 'Invalid theme preference.' }
  }
  if (!isDensity(record.density)) {
    return { ok: false, error: 'Invalid density preference.' }
  }
  if (typeof record.privacyMask !== 'boolean') {
    return { ok: false, error: 'privacyMask must be a boolean.' }
  }
  if (typeof record.locale !== 'string' || record.locale.trim().length === 0) {
    return { ok: false, error: 'locale must be a non-empty string.' }
  }
  let canonicalLocale: string
  try {
    const resolved = Intl.getCanonicalLocales(record.locale.trim())
    const first = resolved[0]
    if (!first) {
      return { ok: false, error: 'Invalid locale preference.' }
    }
    canonicalLocale = first
  } catch {
    return { ok: false, error: 'Invalid locale preference.' }
  }

  return {
    ok: true,
    value: {
      version: 1,
      theme: record.theme,
      density: record.density,
      privacyMask: record.privacyMask,
      locale: canonicalLocale,
    },
  }
}

export function loadPreferences(storage: StorageLike | null): UiPreferences {
  if (!storage) {
    return { ...DEFAULT_PREFERENCES }
  }

  let raw: string | null = null
  try {
    raw = storage.getItem(PREFERENCES_STORAGE_KEY)
  } catch {
    return { ...DEFAULT_PREFERENCES }
  }
  if (raw !== null) {
    const parsed = parsePreferencesJson(raw)
    if (parsed.ok) {
      return parsed.value
    }
    return { ...DEFAULT_PREFERENCES }
  }

  let legacyTheme: string | null = null
  try {
    legacyTheme = storage.getItem(LEGACY_THEME_KEY)
  } catch {
    return { ...DEFAULT_PREFERENCES }
  }
  if (isTheme(legacyTheme)) {
    return { ...DEFAULT_PREFERENCES, theme: legacyTheme }
  }

  return { ...DEFAULT_PREFERENCES }
}

export function savePreferences(storage: StorageLike | null, prefs: UiPreferences): void {
  if (!storage) {
    return
  }
  try {
    storage.setItem(PREFERENCES_STORAGE_KEY, JSON.stringify(prefs))
    storage.setItem(LEGACY_THEME_KEY, prefs.theme)
  } catch {
    // Ignore quota/security storage errors so UI controls never crash.
  }
}
