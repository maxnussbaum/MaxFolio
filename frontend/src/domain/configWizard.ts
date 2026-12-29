import { z } from 'zod'
import {
  ConfigScalarValueSchema,
  type ConfigSchemaDescriptor,
  type ConfigValues,
} from './configSchema'

export interface WizardStorageLike {
  getItem(key: string): string | null
  setItem(key: string, value: string): void
  removeItem?(key: string): void
}

const WizardDraftEnvelopeSchema = z.object({
  version: z.literal(1),
  schemaId: z.string().min(1),
  schemaVersion: z.string().min(1),
  contentHash: z.string().regex(/^[0-9a-f]{64}$/),
  currentStepId: z.string().min(1),
  completedStepIds: z.array(z.string()),
  draftValues: z.record(z.string(), ConfigScalarValueSchema),
  baselineValues: z.record(z.string(), ConfigScalarValueSchema),
  updatedAtIso: z.string().min(1),
})

export type WizardDraftState = z.infer<typeof WizardDraftEnvelopeSchema>

export type WizardLoadResult =
  | { status: 'empty' }
  | { status: 'resumed'; draft: WizardDraftState }
  | { status: 'hash_mismatch'; storedHash: string; updatedAtIso: string }
  | { status: 'corrupt' }

export function wizardStorageKey(schemaId: string): string {
  return `maxfolio.config-wizard.v1.${schemaId}`
}

export function createWizardDraft(
  descriptor: ConfigSchemaDescriptor,
  initialValues: ConfigValues,
  nowIso: string,
): WizardDraftState {
  const ordered = [...descriptor.sections].sort((a, b) => a.order - b.order)
  return {
    version: 1,
    schemaId: descriptor.schema_id,
    schemaVersion: descriptor.version,
    contentHash: descriptor.content_hash,
    currentStepId: ordered[0]?.id ?? 'default',
    completedStepIds: [],
    draftValues: { ...initialValues },
    baselineValues: { ...initialValues },
    updatedAtIso: nowIso,
  }
}

export function markStepCompleted(draft: WizardDraftState, stepId: string): WizardDraftState {
  if (draft.completedStepIds.includes(stepId)) {
    return draft
  }
  return {
    ...draft,
    completedStepIds: [...draft.completedStepIds, stepId],
  }
}

export function loadWizardDraft(
  storage: WizardStorageLike | null,
  descriptor: ConfigSchemaDescriptor,
): WizardLoadResult {
  if (!storage) {
    return { status: 'empty' }
  }

  let raw: string | null = null
  try {
    raw = storage.getItem(wizardStorageKey(descriptor.schema_id))
  } catch {
    return { status: 'empty' }
  }

  if (raw === null) {
    return { status: 'empty' }
  }

  let parsedJson: unknown
  try {
    parsedJson = JSON.parse(raw)
  } catch {
    return { status: 'corrupt' }
  }

  const parsed = WizardDraftEnvelopeSchema.safeParse(parsedJson)
  if (!parsed.success) {
    return { status: 'corrupt' }
  }

  if (
    parsed.data.schemaId !== descriptor.schema_id ||
    parsed.data.schemaVersion !== descriptor.version ||
    parsed.data.contentHash !== descriptor.content_hash
  ) {
    return {
      status: 'hash_mismatch',
      storedHash: parsed.data.contentHash,
      updatedAtIso: parsed.data.updatedAtIso,
    }
  }

  return { status: 'resumed', draft: parsed.data }
}

export function saveWizardDraft(
  storage: WizardStorageLike | null,
  draft: WizardDraftState,
): void {
  if (!storage) {
    return
  }
  try {
    storage.setItem(wizardStorageKey(draft.schemaId), JSON.stringify(draft))
  } catch {
    // Ignore storage quota/security errors so wizard controls never crash.
  }
}

export function clearWizardDraft(
  storage: WizardStorageLike | null,
  schemaId: string,
): void {
  if (!storage) {
    return
  }
  try {
    if (storage.removeItem) {
      storage.removeItem(wizardStorageKey(schemaId))
    }
  } catch {
    // Ignore storage errors safely.
  }
}
