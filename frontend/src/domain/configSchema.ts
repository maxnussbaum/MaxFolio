import { z } from 'zod'

export const ConfigFieldTypeSchema = z.enum([
  'number',
  'integer',
  'percent_bps',
  'boolean',
  'select',
  'text',
  'symbol_list',
])
export type ConfigFieldType = z.infer<typeof ConfigFieldTypeSchema>

export const ConfigScalarValueSchema = z.union([
  z.string(),
  z.number(),
  z.boolean(),
  z.array(z.string()),
])
export type ConfigScalarValue = z.infer<typeof ConfigScalarValueSchema>

export const GlossaryEntrySchema = z.object({
  id: z.string().min(1),
  term: z.string().min(1),
  plain_definition: z.string().min(1),
  technical_note: z.string().nullable().optional(),
})
export type GlossaryEntry = z.infer<typeof GlossaryEntrySchema>

export const FormulaVariableSchema = z.object({
  symbol: z.string().min(1),
  meaning: z.string().min(1),
})
export type FormulaVariable = z.infer<typeof FormulaVariableSchema>

export const FormulaSpecSchema = z.object({
  id: z.string().min(1),
  label: z.string().min(1),
  expression: z.string().min(1),
  variables: z.array(FormulaVariableSchema).default([]),
  plain_summary: z.string().min(1),
  uncertainty_note: z.string().min(1),
})
export type FormulaSpec = z.infer<typeof FormulaSpecSchema>

export const RiskExampleSpecSchema = z.object({
  id: z.string().min(1),
  label: z.string().min(1),
  description: z.string().min(1),
  formula_id: z.string().min(1),
  default_shock_pct: z.number().min(-60).max(0),
  reference_portfolio_value: z.number().positive(),
  baseline_output_label: z.string().min(1),
  disclaimer: z.string().min(1),
})
export type RiskExampleSpec = z.infer<typeof RiskExampleSpecSchema>

export const ConfigFieldOptionSchema = z.object({
  value: z.string().min(1),
  label: z.string().min(1),
  description: z.string().nullable().optional(),
})
export type ConfigFieldOption = z.infer<typeof ConfigFieldOptionSchema>

export const ConfigFieldSchemaZod = z.object({
  key: z.string().min(1),
  label: z.string().min(1),
  field_type: ConfigFieldTypeSchema,
  required: z.boolean().default(true),
  default_value: ConfigScalarValueSchema,
  default_rationale: z.string().min(1),
  uncertainty_note: z.string().nullable().optional(),
  min_value: z.number().nullable().optional(),
  max_value: z.number().nullable().optional(),
  step: z.number().nullable().optional(),
  min_length: z.number().int().nullable().optional(),
  max_length: z.number().int().nullable().optional(),
  pattern: z.string().nullable().optional(),
  options: z.array(ConfigFieldOptionSchema).default([]),
  plain_help: z.string().min(1),
  technical_note: z.string().nullable().optional(),
  glossary_ids: z.array(z.string()).default([]),
  formula_id: z.string().nullable().optional(),
  section_id: z.string().min(1),
})
export type ConfigFieldSchema = z.infer<typeof ConfigFieldSchemaZod>

export const ConfigSectionSchemaZod = z.object({
  id: z.string().min(1),
  title: z.string().min(1),
  plain_summary: z.string().min(1),
  order: z.number().int().nonnegative(),
})
export type ConfigSectionSchema = z.infer<typeof ConfigSectionSchemaZod>

export const ConfigSchemaDescriptorSchema = z.object({
  schema_id: z.string().min(1),
  version: z.string().min(1),
  title: z.string().min(1),
  description: z.string().min(1),
  effective_date: z.string().min(1),
  content_hash: z.string().regex(/^[0-9a-f]{64}$/),
  sections: z.array(ConfigSectionSchemaZod),
  fields: z.array(ConfigFieldSchemaZod),
  formulas: z.array(FormulaSpecSchema).default([]),
  glossary: z.array(GlossaryEntrySchema).default([]),
  risk_examples: z.array(RiskExampleSpecSchema).default([]),
})
export type ConfigSchemaDescriptor = z.infer<typeof ConfigSchemaDescriptorSchema>

export const ConfigTemplateDescriptorSchema = z.object({
  template_id: z.string().min(1),
  schema_id: z.string().min(1),
  schema_version: z.string().min(1),
  version: z.string().min(1),
  title: z.string().min(1),
  summary: z.string().min(1),
  effective_date: z.string().min(1),
  content_hash: z.string().regex(/^[0-9a-f]{64}$/),
  values: z.record(z.string(), ConfigScalarValueSchema),
  changelog_note: z.string().min(1),
})
export type ConfigTemplateDescriptor = z.infer<typeof ConfigTemplateDescriptorSchema>

export type ConfigValues = Record<string, ConfigScalarValue>

export type ParsePayloadResult<T> =
  | { ok: true; value: T }
  | { ok: false; error: string }

export type ConfigValidationResult =
  | { ok: true; values: ConfigValues }
  | { ok: false; fieldErrors: Record<string, string>; formErrors: string[] }

const SYNTHETIC_SYMBOL_RE = /^[A-Z0-9_]{1,12}$/

export function parseConfigSchemaPayload(raw: unknown): ParsePayloadResult<ConfigSchemaDescriptor> {
  const parsed = ConfigSchemaDescriptorSchema.safeParse(raw)
  if (!parsed.success) {
    return { ok: false, error: parsed.error.issues[0]?.message ?? 'Invalid schema payload.' }
  }
  return { ok: true, value: parsed.data }
}

export function parseConfigTemplatePayload(
  raw: unknown,
): ParsePayloadResult<ConfigTemplateDescriptor> {
  const parsed = ConfigTemplateDescriptorSchema.safeParse(raw)
  if (!parsed.success) {
    return { ok: false, error: parsed.error.issues[0]?.message ?? 'Invalid template payload.' }
  }
  return { ok: true, value: parsed.data }
}

export function getSchemaDefaults(descriptor: ConfigSchemaDescriptor): ConfigValues {
  const defaults: ConfigValues = {}
  for (const field of descriptor.fields) {
    defaults[field.key] = Array.isArray(field.default_value)
      ? [...field.default_value]
      : field.default_value
  }
  return defaults
}

function buildFieldZodSchema(field: ConfigFieldSchema): z.ZodTypeAny {
  if (field.field_type === 'number' || field.field_type === 'integer' || field.field_type === 'percent_bps') {
    let schema = z.number({ error: `${field.label} must be a valid number.` })
    if (field.field_type === 'integer' || field.field_type === 'percent_bps') {
      schema = schema.int(`${field.label} must be a whole number.`)
    }
    if (field.min_value !== null && field.min_value !== undefined) {
      schema = schema.min(field.min_value, `${field.label} must be at least ${field.min_value}.`)
    }
    if (field.max_value !== null && field.max_value !== undefined) {
      schema = schema.max(field.max_value, `${field.label} must be at most ${field.max_value}.`)
    }
    return field.required ? schema : schema.optional()
  }

  if (field.field_type === 'boolean') {
    const schema = z.boolean({ error: `${field.label} must be true or false.` })
    return field.required ? schema : schema.optional()
  }

  if (field.field_type === 'select') {
    const allowed = field.options.map((opt) => opt.value)
    const schema = z.string().refine((val) => allowed.includes(val), {
      message: `${field.label} must be one of the supported options.`,
    })
    return field.required ? schema : schema.optional()
  }

  if (field.field_type === 'symbol_list') {
    const schema = z.array(
      z.string().regex(SYNTHETIC_SYMBOL_RE, {
        message: 'Symbols must be 1–12 uppercase letters, digits, or underscores.',
      }),
    )
    return field.required ? schema.min(1, `${field.label} requires at least one symbol.`) : schema.optional()
  }

  let textSchema = z.string({ error: `${field.label} must be text.` })
  if (field.min_length !== null && field.min_length !== undefined) {
    textSchema = textSchema.min(
      field.min_length,
      `${field.label} must be at least ${field.min_length} characters.`,
    )
  }
  if (field.max_length !== null && field.max_length !== undefined) {
    textSchema = textSchema.max(
      field.max_length,
      `${field.label} must be at most ${field.max_length} characters.`,
    )
  }
  if (field.pattern) {
    try {
      const re = new RegExp(field.pattern)
      textSchema = textSchema.regex(re, `${field.label} does not match the required format.`)
    } catch {
      textSchema = textSchema.refine(() => false, {
        message: `${field.label} has an invalid validation pattern.`,
      })
    }
  }
  return field.required ? textSchema : textSchema.optional()
}

export function buildZodFormSchema(
  descriptor: ConfigSchemaDescriptor,
): z.ZodObject<Record<string, z.ZodTypeAny>> {
  const shape: Record<string, z.ZodTypeAny> = {}
  for (const field of descriptor.fields) {
    shape[field.key] = buildFieldZodSchema(field)
  }
  return z.object(shape)
}

export function validateConfigValues(
  descriptor: ConfigSchemaDescriptor,
  values: Record<string, unknown>,
): ConfigValidationResult {
  const formSchema = buildZodFormSchema(descriptor)
  const parsed = formSchema.safeParse(values)
  if (!parsed.success) {
    const fieldErrors: Record<string, string> = {}
    const formErrors: string[] = []
    for (const issue of parsed.error.issues) {
      const key = issue.path[0]
      if (typeof key === 'string' && !fieldErrors[key]) {
        fieldErrors[key] = issue.message
      } else if (typeof key !== 'string') {
        formErrors.push(issue.message)
      }
    }
    return { ok: false, fieldErrors, formErrors }
  }
  return { ok: true, values: parsed.data as ConfigValues }
}

export function areConfigValuesEqual(
  a: ConfigScalarValue | undefined,
  b: ConfigScalarValue | undefined,
): boolean {
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((val, idx) => val === b[idx])
  }
  return a === b
}

export function formatConfigValue(
  value: ConfigScalarValue | undefined,
  field?: ConfigFieldSchema,
): string {
  if (value === undefined) {
    return '—'
  }
  if (Array.isArray(value)) {
    return value.length > 0 ? value.join(', ') : '(empty)'
  }
  if (typeof value === 'boolean') {
    return value ? 'Enabled' : 'Disabled'
  }
  if (field?.field_type === 'percent_bps' && typeof value === 'number') {
    const pct = (value / 100).toFixed(2)
    return `${value} bps (${pct}%)`
  }
  if (field?.field_type === 'select' && typeof value === 'string') {
    const match = field.options.find((opt) => opt.value === value)
    return match ? match.label : value
  }
  return String(value)
}

export interface RiskExampleEvaluation {
  equityWeightPct: number
  impactAmount: number
  postShockValue: number
}

export function evaluateRiskExample(
  example: RiskExampleSpec,
  values: ConfigValues,
  shockPct: number,
): RiskExampleEvaluation {
  const usEq = typeof values.us_equity_pct === 'number' ? values.us_equity_pct : 0
  const intlEq = typeof values.intl_equity_pct === 'number' ? values.intl_equity_pct : 0
  const equityWeightPct = Math.min(100, Math.max(0, usEq + intlEq))
  const clampedShock = Math.min(0, Math.max(-60, shockPct))
  const impactAmount = example.reference_portfolio_value * (equityWeightPct / 100) * (clampedShock / 100)
  const postShockValue = example.reference_portfolio_value + impactAmount
  return {
    equityWeightPct,
    impactAmount,
    postShockValue,
  }
}
