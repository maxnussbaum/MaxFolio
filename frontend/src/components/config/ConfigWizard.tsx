import * as React from 'react'
import { CheckCircle2, RotateCcw } from 'lucide-react'
import {
  getSchemaDefaults,
  validateConfigValues,
  type ConfigScalarValue,
  type ConfigSchemaDescriptor,
} from '../../domain/configSchema'
import {
  clearWizardDraft,
  createWizardDraft,
  loadWizardDraft,
  markStepCompleted,
  saveWizardDraft,
  type WizardDraftState,
} from '../../domain/configWizard'
import { Alert, Badge, Button } from '../ui'
import { ConfigSchemaForm } from './ConfigSchemaForm'

export interface ConfigWizardProps {
  schema: ConfigSchemaDescriptor
  onComplete?: (values: WizardDraftState['draftValues']) => void
  clock?: () => string
}

function getSafeStorage(): Storage | null {
  try {
    return typeof window !== 'undefined' ? window.localStorage : null
  } catch {
    return null
  }
}

function initializeWizard(
  schema: ConfigSchemaDescriptor,
  clock: () => string,
): { draft: WizardDraftState; notice: string | null } {
  const loaded = loadWizardDraft(getSafeStorage(), schema)
  if (loaded.status === 'resumed') {
    return {
      draft: loaded.draft,
      notice: 'Resumed your saved draft. Click any section below to revisit and edit.',
    }
  }
  if (loaded.status === 'hash_mismatch') {
    return {
      draft: createWizardDraft(schema, getSchemaDefaults(schema), clock()),
      notice:
        'Saved draft matched an older schema revision and was not loaded automatically. Starting fresh with defaults.',
    }
  }
  if (loaded.status === 'corrupt') {
    return {
      draft: createWizardDraft(schema, getSchemaDefaults(schema), clock()),
      notice: 'Saved draft could not be parsed. Starting fresh with defaults.',
    }
  }
  return {
    draft: createWizardDraft(schema, getSchemaDefaults(schema), clock()),
    notice: null,
  }
}

const defaultClock = () => new Date().toISOString()

export function ConfigWizard({ schema, onComplete, clock = defaultClock }: ConfigWizardProps) {
  const orderedSections = React.useMemo(
    () => [...schema.sections].sort((a, b) => a.order - b.order),
    [schema.sections],
  )

  const schemaKey = `${schema.schema_id}:${schema.version}:${schema.content_hash}`
  const lastSchemaKeyRef = React.useRef<string>(schemaKey)

  const [wizardState, setWizardState] = React.useState<{
    draft: WizardDraftState
    notice: string | null
  }>(() => initializeWizard(schema, clock))
  const draft = wizardState.draft
  const notice = wizardState.notice
  const setDraft = React.useCallback((next: WizardDraftState) => {
    setWizardState((prev) => ({ ...prev, draft: next }))
  }, [])
  const setNotice = React.useCallback((next: string | null) => {
    setWizardState((prev) => ({ ...prev, notice: next }))
  }, [])

  const [errors, setErrors] = React.useState<Record<string, string>>({})
  const [validationBanner, setValidationBanner] = React.useState<string | null>(null)
  const [completedMessage, setCompletedMessage] = React.useState<string | null>(null)

  React.useEffect(() => {
    if (lastSchemaKeyRef.current === schemaKey) {
      return
    }
    lastSchemaKeyRef.current = schemaKey
    setWizardState(initializeWizard(schema, clock))
    setErrors({})
    setValidationBanner(null)
    setCompletedMessage(null)
  }, [schemaKey, schema, clock])

  const persist = React.useCallback(
    (next: WizardDraftState) => {
      const stamped: WizardDraftState = {
        ...next,
        updatedAtIso: clock(),
      }
      setDraft(stamped)
      saveWizardDraft(getSafeStorage(), stamped)
    },
    [clock],
  )

  const currentIdx = Math.max(
    0,
    orderedSections.findIndex((s) => s.id === draft.currentStepId),
  )
  const currentSection = orderedSections[currentIdx]

  const handleFieldChange = (key: string, value: ConfigScalarValue) => {
    setCompletedMessage(null)
    setValidationBanner(null)
    const nextValues = { ...draft.draftValues, [key]: value }
    persist({ ...draft, draftValues: nextValues })
    const validation = validateConfigValues(schema, nextValues)
    setErrors(validation.ok ? {} : validation.fieldErrors)
  }

  const handleResetField = (key: string) => {
    const field = schema.fields.find((f) => f.key === key)
    if (!field) return
    const val = Array.isArray(field.default_value)
      ? [...field.default_value]
      : field.default_value
    handleFieldChange(key, val)
  }

  const handleSelectStep = (stepId: string) => {
    setCompletedMessage(null)
    persist({ ...draft, currentStepId: stepId })
  }

  const handleNext = () => {
    if (!currentSection) return
    const updated = markStepCompleted(draft, currentSection.id)
    const nextSection = orderedSections[currentIdx + 1]
    if (nextSection) {
      persist({ ...updated, currentStepId: nextSection.id })
      return
    }
    const validation = validateConfigValues(schema, draft.draftValues)
    if (!validation.ok) {
      setErrors(validation.fieldErrors)
      const firstInvalidKey = Object.keys(validation.fieldErrors)[0]
      const firstInvalidField = firstInvalidKey
        ? schema.fields.find((f) => f.key === firstInvalidKey)
        : undefined
      const invalidCount = Object.keys(validation.fieldErrors).length
      if (firstInvalidField && firstInvalidField.section_id !== currentSection.id) {
        const targetSection = orderedSections.find((s) => s.id === firstInvalidField.section_id)
        persist({ ...draft, currentStepId: firstInvalidField.section_id })
        setValidationBanner(
          `Found ${invalidCount} validation issue(s). Switched to "${targetSection?.title ?? firstInvalidField.section_id}" so you can review them.`,
        )
      } else {
        setValidationBanner(
          `Found ${invalidCount} validation issue(s). Please fix the highlighted fields below.`,
        )
      }
      return
    }
    setErrors({})
    setValidationBanner(null)
    persist(updated)
    setCompletedMessage('All sections validated. Draft saved locally (no live account modified).')
    onComplete?.(validation.values)
  }

  const handleResetDraft = () => {
    clearWizardDraft(getSafeStorage(), schema.schema_id)
    const fresh = createWizardDraft(schema, getSchemaDefaults(schema), clock())
    setDraft(fresh)
    setErrors({})
    setNotice(null)
    setValidationBanner(null)
    setCompletedMessage(null)
  }

  if (!currentSection) {
    return null
  }

  return (
    <div className="flex flex-col gap-4">
      {notice && <Alert variant="info">{notice}</Alert>}
      {validationBanner && <Alert variant="danger">{validationBanner}</Alert>}
      {completedMessage && <Alert variant="info">{completedMessage}</Alert>}

      <nav aria-label="Onboarding sections" className="flex flex-wrap gap-2">
        {orderedSections.map((section) => {
          const isCurrent = section.id === currentSection.id
          const isDone = draft.completedStepIds.includes(section.id)
          return (
            <button
              key={section.id}
              type="button"
              aria-current={isCurrent ? 'step' : undefined}
              onClick={() => handleSelectStep(section.id)}
              className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors ${
                isCurrent
                  ? 'border-accent bg-panel-muted text-ink'
                  : 'border-line bg-panel text-muted hover:text-ink'
              }`}
            >
              {isDone && <CheckCircle2 className="h-3.5 w-3.5 text-accent" aria-hidden="true" />}
              <span>{section.title}</span>
            </button>
          )
        })}
      </nav>

      <div className="flex flex-col gap-2 rounded-lg border border-line bg-bg p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="m-0 text-base font-semibold text-ink">{currentSection.title}</h3>
            <p className="m-0 mt-0.5 text-xs text-muted">{currentSection.plain_summary}</p>
          </div>
          <Badge variant="outline">
            Step {currentIdx + 1} of {orderedSections.length}
          </Badge>
        </div>

        <div className="mt-2">
          <ConfigSchemaForm
            schema={schema}
            values={draft.draftValues}
            errors={errors}
            onChange={handleFieldChange}
            onResetField={handleResetField}
            sectionId={currentSection.id}
            idPrefix={`wiz-${schema.schema_id}`}
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <Button type="button" size="sm" variant="ghost" onClick={handleResetDraft}>
          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
          Reset saved draft
        </Button>
        <div className="flex gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={currentIdx === 0}
            onClick={() => {
              const prev = orderedSections[currentIdx - 1]
              if (prev) handleSelectStep(prev.id)
            }}
          >
            Previous
          </Button>
          <Button type="button" size="sm" variant="default" onClick={handleNext}>
            {currentIdx < orderedSections.length - 1 ? 'Save & Continue' : 'Validate & Finish'}
          </Button>
        </div>
      </div>
    </div>
  )
}
