import { describe, expect, test } from 'vitest'
import {
  DEFAULT_PREFERENCES,
  loadPreferences,
  parsePreferencesJson,
  savePreferences,
  serializePreferences,
  type UiPreferences,
} from './preferences'

function memoryStorage(initial: Record<string, string> = {}) {
  const map = new Map<string, string>(Object.entries(initial))
  return {
    getItem: (key: string) => map.get(key) ?? null,
    setItem: (key: string, value: string) => {
      map.set(key, value)
    },
    dump: () => Object.fromEntries(map.entries()),
  }
}

describe('preferences', () => {
  test('returns safe defaults when storage is empty', () => {
    expect(loadPreferences(memoryStorage())).toEqual(DEFAULT_PREFERENCES)
  })

  test('migrates legacy theme key when versioned preferences are absent', () => {
    const store = memoryStorage({ theme: 'dark' })
    expect(loadPreferences(store)).toEqual({
      ...DEFAULT_PREFERENCES,
      theme: 'dark',
    })
  })

  test('ignores invalid legacy theme value', () => {
    const store = memoryStorage({ theme: 'neon' })
    expect(loadPreferences(store)).toEqual(DEFAULT_PREFERENCES)
  })

  test('round-trips valid preferences JSON', () => {
    const prefs: UiPreferences = {
      version: 1,
      theme: 'contrast',
      density: 'professional',
      privacyMask: true,
      locale: 'en-US',
    }
    const serialized = serializePreferences(prefs)
    expect(parsePreferencesJson(serialized)).toEqual({ ok: true, value: prefs })
  })

  test('saves and loads versioned preferences without extra keys', () => {
    const store = memoryStorage()
    const prefs: UiPreferences = {
      version: 1,
      theme: 'light',
      density: 'professional',
      privacyMask: true,
      locale: 'en-US',
    }
    savePreferences(store, prefs)
    expect(loadPreferences(store)).toEqual(prefs)
    expect(Object.keys(store.dump())).toEqual(['maxfolio.preferences.v1', 'theme'])
  })

  test('fails closed on corrupt JSON or wrong schema version', () => {
    expect(parsePreferencesJson('{not-json').ok).toBe(false)
    expect(parsePreferencesJson('null').ok).toBe(false)
    expect(
      parsePreferencesJson(
        JSON.stringify({ version: 2, theme: 'light', density: 'consumer', privacyMask: false, locale: 'en-US' }),
      ).ok,
    ).toBe(false)
    expect(
      parsePreferencesJson(
        JSON.stringify({ version: 1, theme: 'purple', density: 'consumer', privacyMask: false, locale: 'en-US' }),
      ).ok,
    ).toBe(false)
    expect(
      parsePreferencesJson(
        JSON.stringify({ version: 1, theme: 'light', density: 'dense', privacyMask: false, locale: 'en-US' }),
      ).ok,
    ).toBe(false)
    expect(
      parsePreferencesJson(
        JSON.stringify({ version: 1, theme: 'light', density: 'consumer', privacyMask: 'yes', locale: 'en-US' }),
      ).ok,
    ).toBe(false)
    expect(
      parsePreferencesJson(
        JSON.stringify({ version: 1, theme: 'light', density: 'consumer', privacyMask: false, locale: '' }),
      ).ok,
    ).toBe(false)
  })

  test('falls back to defaults if stored preferences JSON is corrupt', () => {
    const store = memoryStorage({ 'maxfolio.preferences.v1': 'broken' })
    expect(loadPreferences(store)).toEqual(DEFAULT_PREFERENCES)
  })

  test('rejects invalid BCP 47 locale tags and handles throwing Storage safely', () => {
    expect(
      parsePreferencesJson(
        JSON.stringify({
          version: 1,
          theme: 'light',
          density: 'consumer',
          privacyMask: false,
          locale: 'not_a_locale!',
        }),
      ).ok,
    ).toBe(false)

    const throwingStore = {
      getItem: () => {
        throw new Error('SecurityError')
      },
      setItem: () => {
        throw new Error('QuotaExceededError')
      },
    }
    expect(loadPreferences(throwingStore)).toEqual(DEFAULT_PREFERENCES)
    expect(() => savePreferences(throwingStore, DEFAULT_PREFERENCES)).not.toThrow()
  })
})
