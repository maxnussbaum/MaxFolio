import * as React from 'react'
import { RefreshCw } from 'lucide-react'
import { useListConfigSchemas, useListConfigTemplates } from '../../generated/api'
import { BUNDLED_CONFIG_SCHEMAS, BUNDLED_CONFIG_TEMPLATES } from '../../domain/configFixtures'
import {
  getSchemaDefaults,
  parseConfigSchemaPayload,
  parseConfigTemplatePayload,
  validateConfigValues,
  type ConfigScalarValue,
  type ConfigSchemaDescriptor,
  type ConfigTemplateDescriptor,
  type ConfigValues,
} from '../../domain/configSchema'
import { usePreferences } from '../PreferencesProvider'
import { WidgetCard } from '../WidgetCard'
import { Alert, Badge, Button } from '../ui'
import { ConfigSchemaForm } from './ConfigSchemaForm'
import { ConfigWizard } from './ConfigWizard'
import { RevisionDiffViewer } from './RevisionDiffViewer'
import { RiskExampleExplorer } from './RiskExampleExplorer'
import { TemplatePicker } from './TemplatePicker'

type ShowcaseTab = 'strategy' | 'wizard'

function parseCatalogSchemas(raw: unknown): {
  schemas: ConfigSchemaDescriptor[]
  invalidCount: number
} {
  if (!raw || typeof raw !== 'object' || !('schemas' in raw)) {
    return { schemas: [], invalidCount: 1 }
  }
  const items = (raw as { schemas?: unknown }).schemas
  if (!Array.isArray(items)) {
    return { schemas: [], invalidCount: 1 }
  }
  const schemas: ConfigSchemaDescriptor[] = []
  let invalidCount = 0
  for (const item of items) {
    const parsed = parseConfigSchemaPayload(item)
    if (parsed.ok) {
      schemas.push(parsed.value)
    } else {
      invalidCount += 1
    }
  }
  return { schemas, invalidCount }
}

function parseCatalogTemplates(raw: unknown): {
  templates: ConfigTemplateDescriptor[]
  invalidCount: number
} {
  if (!raw || typeof raw !== 'object' || !('templates' in raw)) {
    return { templates: [], invalidCount: 1 }
  }
  const items = (raw as { templates?: unknown }).templates
  if (!Array.isArray(items)) {
    return { templates: [], invalidCount: 1 }
  }
  const templates: ConfigTemplateDescriptor[] = []
  let invalidCount = 0
  for (const item of items) {
    const parsed = parseConfigTemplatePayload(item)
    if (parsed.ok) {
      templates.push(parsed.value)
    } else {
      invalidCount += 1
    }
  }
  return { templates, invalidCount }
}

export function ConfigShowcaseCard() {
  const { prefs } = usePreferences()
  const [useBundledFixture, setUseBundledFixture] = React.useState(false)
  const [tab, setTab] = React.useState<ShowcaseTab>('strategy')
  const [templateNotice, setTemplateNotice] = React.useState<string | null>(null)

  const schemasQuery = useListConfigSchemas({
    query: { retry: false },
  })
  const templatesQuery = useListConfigTemplates(undefined, {
    query: { retry: false },
  })

  const parsedSchemas = React.useMemo(() => {
    if (schemasQuery.data?.status !== 200) {
      return { schemas: [] as ConfigSchemaDescriptor[], invalidCount: 0 }
    }
    return parseCatalogSchemas(schemasQuery.data.data)
  }, [schemasQuery.data])

  const parsedTemplates = React.useMemo(() => {
    if (templatesQuery.data?.status !== 200) {
      return { templates: [] as ConfigTemplateDescriptor[], invalidCount: 0 }
    }
    return parseCatalogTemplates(templatesQuery.data.data)
  }, [templatesQuery.data])

  const apiSchemas = parsedSchemas.schemas
  const apiTemplates = parsedTemplates.templates
  const hasApiCatalog = apiSchemas.length > 0
  const schemas = useBundledFixture ? BUNDLED_CONFIG_SCHEMAS : apiSchemas
  const templates = useBundledFixture ? BUNDLED_CONFIG_TEMPLATES : apiTemplates

  const strategySchema = React.useMemo(
    () => schemas.find((s) => s.schema_id === 'strategy_allocation') ?? null,
    [schemas],
  )
  const onboardingSchema = React.useMemo(
    () => schemas.find((s) => s.schema_id === 'account_onboarding') ?? null,
    [schemas],
  )
  const strategyTemplates = React.useMemo(
    () =>
      strategySchema
        ? templates.filter(
            (t) =>
              t.schema_id === strategySchema.schema_id &&
              t.schema_version === strategySchema.version,
          )
        : [],
    [templates, strategySchema],
  )

  const [baseline, setBaseline] = React.useState<ConfigValues>({})
  const [draft, setDraft] = React.useState<ConfigValues>({})
  const [errors, setErrors] = React.useState<Record<string, string>>({})
  const lastSchemaHashRef = React.useRef<string | null>(null)

  React.useEffect(() => {
    if (!strategySchema) {
      return
    }
    if (lastSchemaHashRef.current === strategySchema.content_hash) {
      return
    }
    lastSchemaHashRef.current = strategySchema.content_hash
    const defaults = getSchemaDefaults(strategySchema)
    setBaseline(defaults)
    setDraft(defaults)
    setErrors({})
    setTemplateNotice(null)
  }, [strategySchema])

  const handleFieldChange = (key: string, value: ConfigScalarValue) => {
    if (!strategySchema) return
    setTemplateNotice(null)
    const next = { ...draft, [key]: value }
    setDraft(next)
    const validation = validateConfigValues(strategySchema, next)
    setErrors(validation.ok ? {} : validation.fieldErrors)
  }

  const handleResetField = (key: string) => {
    if (!strategySchema) return
    const field = strategySchema.fields.find((f) => f.key === key)
    if (!field) return
    const val = Array.isArray(field.default_value)
      ? [...field.default_value]
      : field.default_value
    handleFieldChange(key, val)
  }

  const handleApplyTemplate = (template: ConfigTemplateDescriptor) => {
    if (!strategySchema) return
    if (
      template.schema_id !== strategySchema.schema_id ||
      template.schema_version !== strategySchema.version
    ) {
      setTemplateNotice(
        `Template "${template.title}" targets ${template.schema_id} v${template.schema_version} and cannot be applied to v${strategySchema.version}.`,
      )
      return
    }
    const merged: ConfigValues = { ...getSchemaDefaults(strategySchema), ...template.values }
    setDraft(merged)
    setTemplateNotice(`Applied template "${template.title}" (v${template.version}) to draft.`)
    const validation = validateConfigValues(strategySchema, merged)
    setErrors(validation.ok ? {} : validation.fieldErrors)
  }

  const apiReturnedInvalidOrEmpty =
    !useBundledFixture &&
    !schemasQuery.isLoading &&
    schemasQuery.data?.status === 200 &&
    !hasApiCatalog

  const apiUnavailable =
    !useBundledFixture &&
    !hasApiCatalog &&
    !schemasQuery.isLoading &&
    (schemasQuery.isError ||
      (schemasQuery.data !== undefined && schemasQuery.data.status !== 200) ||
      apiReturnedInvalidOrEmpty)

  const badgeText = useBundledFixture
    ? 'Bundled fixture'
    : hasApiCatalog
      ? 'API catalog'
      : apiUnavailable
        ? 'Unavailable'
        : 'Loading'

  const strategyTabRef = React.useRef<HTMLButtonElement | null>(null)
  const wizardTabRef = React.useRef<HTMLButtonElement | null>(null)

  const handleTabKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
      event.preventDefault()
      const next: ShowcaseTab = tab === 'strategy' ? 'wizard' : 'strategy'
      setTab(next)
      if (next === 'wizard') {
        wizardTabRef.current?.focus()
      } else {
        strategyTabRef.current?.focus()
      }
    }
  }

  const badgeVariant: 'warning' | 'accent' | 'danger' | 'outline' = useBundledFixture
    ? 'warning'
    : hasApiCatalog
      ? 'accent'
      : apiUnavailable
        ? 'danger'
        : 'outline'

  return (
    <WidgetCard
      title="Configuration & Explanations (M05b)"
      description="Schema-driven forms, defaults with uncertainty notes, technical formulas, glossary terms, template previews, revision diffs, and a resumable onboarding wizard."
      badge={badgeText}
      badgeVariant={badgeVariant}
    >
      <div className="flex flex-col gap-4">
        {apiUnavailable && (
          <Alert variant="warning">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span>
                {apiReturnedInvalidOrEmpty
                  ? 'Configuration schema API returned an empty or invalid catalog payload. No silent fallback is used.'
                  : 'Could not load configuration schemas from the local API. No silent fallback is used.'}
              </span>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    void schemasQuery.refetch()
                    void templatesQuery.refetch()
                  }}
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Retry
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="default"
                  onClick={() => setUseBundledFixture(true)}
                >
                  Use bundled synthetic fixture
                </Button>
              </div>
            </div>
          </Alert>
        )}

        {!useBundledFixture && hasApiCatalog && (parsedSchemas.invalidCount > 0 || parsedTemplates.invalidCount > 0) && (
          <Alert variant="warning">
            Skipped {parsedSchemas.invalidCount} invalid schema(s) and{' '}
            {parsedTemplates.invalidCount} invalid template(s) from the API payload.
          </Alert>
        )}

        {(strategySchema || onboardingSchema) && (
          <>
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
              <div
                className="flex flex-wrap gap-2"
                role="tablist"
                aria-label="Configuration demos"
                onKeyDown={handleTabKeyDown}
              >
                <Button
                  ref={strategyTabRef}
                  id="m05b-tab-strategy"
                  type="button"
                  size="sm"
                  role="tab"
                  tabIndex={tab === 'strategy' ? 0 : -1}
                  aria-selected={tab === 'strategy'}
                  aria-controls="m05b-panel-strategy"
                  variant={tab === 'strategy' ? 'default' : 'outline'}
                  onClick={() => setTab('strategy')}
                >
                  Schema Editor & Diff
                </Button>
                <Button
                  ref={wizardTabRef}
                  id="m05b-tab-wizard"
                  type="button"
                  size="sm"
                  role="tab"
                  tabIndex={tab === 'wizard' ? 0 : -1}
                  aria-selected={tab === 'wizard'}
                  aria-controls="m05b-panel-wizard"
                  variant={tab === 'wizard' ? 'default' : 'outline'}
                  onClick={() => setTab('wizard')}
                >
                  Resumable Wizard
                </Button>
              </div>
              {useBundledFixture && (
                <Badge variant="outline">Opt-in synthetic fixture active</Badge>
              )}
            </div>

            {templateNotice && <Alert variant="info">{templateNotice}</Alert>}

            {tab === 'strategy' && strategySchema && (
              <div
                id="m05b-panel-strategy"
                role="tabpanel"
                aria-labelledby="m05b-tab-strategy"
                className="flex flex-col gap-5"
              >
                {strategyTemplates.length > 0 && (
                  <div className="flex flex-col gap-2">
                    <h3 className="m-0 text-sm font-semibold text-ink">Versioned Templates</h3>
                    <TemplatePicker
                      schema={strategySchema}
                      templates={strategyTemplates}
                      onApplyTemplate={handleApplyTemplate}
                    />
                  </div>
                )}

                <div className="flex flex-col gap-2">
                  <h3 className="m-0 text-sm font-semibold text-ink">{strategySchema.title}</h3>
                  <p className="m-0 text-xs text-muted">{strategySchema.description}</p>
                  <ConfigSchemaForm
                    schema={strategySchema}
                    values={draft}
                    errors={errors}
                    onChange={handleFieldChange}
                    onResetField={handleResetField}
                    idPrefix="showcase-strategy"
                  />
                </div>

                {strategySchema.risk_examples[0] && (
                  <RiskExampleExplorer
                    schema={strategySchema}
                    example={strategySchema.risk_examples[0]}
                    values={draft}
                    locale={prefs.locale}
                    masked={prefs.privacyMask}
                  />
                )}

                <div className="flex flex-col gap-2">
                  <h3 className="m-0 text-sm font-semibold text-ink">Revision Diff Preview</h3>
                  <RevisionDiffViewer
                    schema={strategySchema}
                    baseline={baseline}
                    draft={draft}
                    masked={prefs.privacyMask}
                  />
                </div>
              </div>
            )}

            {tab === 'wizard' && onboardingSchema && (
              <div id="m05b-panel-wizard" role="tabpanel" aria-labelledby="m05b-tab-wizard">
                <ConfigWizard schema={onboardingSchema} />
              </div>
            )}
          </>
        )}
      </div>
    </WidgetCard>
  )
}
