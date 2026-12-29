import { describe, expect, test } from 'vitest'
import { BUNDLED_ONBOARDING_SCHEMA } from './configFixtures'
import { getSchemaDefaults } from './configSchema'
import {
  clearWizardDraft,
  createWizardDraft,
  loadWizardDraft,
  markStepCompleted,
  saveWizardDraft,
} from './configWizard'

function createMemoryStorage() {
  const map = new Map<string, string>()
  return {
    getItem: (key: string) => map.get(key) ?? null,
    setItem: (key: string, value: string) => {
      map.set(key, value)
    },
    removeItem: (key: string) => {
      map.delete(key)
    },
  }
}

describe('configWizard', () => {
  test('saves, loads, and resumes wizard draft preserving completed sections', () => {
    const storage = createMemoryStorage()
    const defaults = getSchemaDefaults(BUNDLED_ONBOARDING_SCHEMA)
    let draft = createWizardDraft(BUNDLED_ONBOARDING_SCHEMA, defaults, '2026-12-29T12:00:00Z')
    draft = {
      ...markStepCompleted(draft, 'identity'),
      currentStepId: 'mode',
      draftValues: { ...draft.draftValues, account_label: 'Custom Paper Name' },
    }
    saveWizardDraft(storage, draft)

    const loaded = loadWizardDraft(storage, BUNDLED_ONBOARDING_SCHEMA)
    expect(loaded.status).toBe('resumed')
    if (loaded.status === 'resumed') {
      expect(loaded.draft.currentStepId).toBe('mode')
      expect(loaded.draft.completedStepIds).toEqual(['identity'])
      expect(loaded.draft.draftValues.account_label).toBe('Custom Paper Name')
    }
  })

  test('reports hash_mismatch when stored draft was created for a different schema hash', () => {
    const storage = createMemoryStorage()
    const defaults = getSchemaDefaults(BUNDLED_ONBOARDING_SCHEMA)
    const draft = createWizardDraft(BUNDLED_ONBOARDING_SCHEMA, defaults, '2026-12-29T12:00:00Z')
    saveWizardDraft(storage, draft)

    const updatedSchema = { ...BUNDLED_ONBOARDING_SCHEMA, content_hash: 'f'.repeat(64) }
    const loaded = loadWizardDraft(storage, updatedSchema)
    expect(loaded.status).toBe('hash_mismatch')
  })

  test('reports corrupt status on invalid JSON without throwing', () => {
    const storage = createMemoryStorage()
    storage.setItem(`maxfolio.config-wizard.v1.${BUNDLED_ONBOARDING_SCHEMA.schema_id}`, '{bad json')
    const loaded = loadWizardDraft(storage, BUNDLED_ONBOARDING_SCHEMA)
    expect(loaded.status).toBe('corrupt')
  })

  test('clears persisted wizard draft cleanly', () => {
    const storage = createMemoryStorage()
    const defaults = getSchemaDefaults(BUNDLED_ONBOARDING_SCHEMA)
    const draft = createWizardDraft(BUNDLED_ONBOARDING_SCHEMA, defaults, '2026-12-29T12:00:00Z')
    saveWizardDraft(storage, draft)
    clearWizardDraft(storage, BUNDLED_ONBOARDING_SCHEMA.schema_id)

    const loaded = loadWizardDraft(storage, BUNDLED_ONBOARDING_SCHEMA)
    expect(loaded.status).toBe('empty')
  })

  test('reports hash_mismatch when schemaVersion differs even if content_hash matches', () => {
    const storage = createMemoryStorage()
    const defaults = getSchemaDefaults(BUNDLED_ONBOARDING_SCHEMA)
    const draft = createWizardDraft(BUNDLED_ONBOARDING_SCHEMA, defaults, '2026-12-29T12:00:00Z')
    saveWizardDraft(storage, draft)

    const bumpedVersion = { ...BUNDLED_ONBOARDING_SCHEMA, version: '2.0.0' }
    const loaded = loadWizardDraft(storage, bumpedVersion)
    expect(loaded.status).toBe('hash_mismatch')
  })
})
