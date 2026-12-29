import {
  areConfigValuesEqual,
  formatConfigValue,
  type ConfigScalarValue,
  type ConfigSchemaDescriptor,
  type ConfigValues,
} from './configSchema'

export type DiffKind = 'added' | 'removed' | 'changed' | 'unchanged'

export interface ConfigDiffEntry {
  key: string
  label: string
  sectionId: string
  kind: DiffKind
  before: ConfigScalarValue | undefined
  after: ConfigScalarValue | undefined
  formattedBefore: string
  formattedAfter: string
  defaultValue: ConfigScalarValue | undefined
  matchesDefault: boolean
}

export interface ConfigDiffSummary {
  totalFields: number
  changedCount: number
  addedCount: number
  removedCount: number
  unchangedCount: number
  isDirty: boolean
}

export function computeConfigDiff(
  descriptor: ConfigSchemaDescriptor,
  baseline: ConfigValues,
  draft: ConfigValues,
): ConfigDiffEntry[] {
  return descriptor.fields.map((field) => {
    const hasBefore = Object.prototype.hasOwnProperty.call(baseline, field.key)
    const hasAfter = Object.prototype.hasOwnProperty.call(draft, field.key)
    const before = hasBefore ? baseline[field.key] : undefined
    const after = hasAfter ? draft[field.key] : undefined

    let kind: DiffKind
    if (!hasBefore && hasAfter) {
      kind = 'added'
    } else if (hasBefore && !hasAfter) {
      kind = 'removed'
    } else if (!areConfigValuesEqual(before, after)) {
      kind = 'changed'
    } else {
      kind = 'unchanged'
    }

    return {
      key: field.key,
      label: field.label,
      sectionId: field.section_id,
      kind,
      before,
      after,
      formattedBefore: formatConfigValue(before, field),
      formattedAfter: formatConfigValue(after, field),
      defaultValue: field.default_value,
      matchesDefault: areConfigValuesEqual(after, field.default_value),
    }
  })
}

export function summarizeConfigDiff(entries: readonly ConfigDiffEntry[]): ConfigDiffSummary {
  let changedCount = 0
  let addedCount = 0
  let removedCount = 0
  let unchangedCount = 0

  for (const entry of entries) {
    if (entry.kind === 'changed') changedCount += 1
    else if (entry.kind === 'added') addedCount += 1
    else if (entry.kind === 'removed') removedCount += 1
    else unchangedCount += 1
  }

  return {
    totalFields: entries.length,
    changedCount,
    addedCount,
    removedCount,
    unchangedCount,
    isDirty: changedCount + addedCount + removedCount > 0,
  }
}
