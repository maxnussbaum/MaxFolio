import * as React from 'react'
import { RotateCcw } from 'lucide-react'
import {
  areConfigValuesEqual,
  formatConfigValue,
  type ConfigScalarValue,
  type ConfigSchemaDescriptor,
  type ConfigValues,
} from '../../domain/configSchema'
import { Badge, Button, Field, Input, NativeSelect, Switch } from '../ui'
import { ExplanationDisclosure } from './ExplanationDisclosure'
import { GlossaryTerm } from './GlossaryTerm'

export interface ConfigSchemaFormProps {
  schema: ConfigSchemaDescriptor
  values: ConfigValues
  errors: Record<string, string>
  onChange: (key: string, value: ConfigScalarValue) => void
  onResetField?: (key: string) => void
  sectionId?: string
  idPrefix?: string
}

function parseNumericInput(raw: string): ConfigScalarValue {
  if (raw.trim() === '') {
    return Number.NaN
  }
  const num = Number(raw)
  return Number.isNaN(num) ? Number.NaN : num
}

function parseSymbolTokens(raw: string): string[] {
  return raw
    .split(',')
    .map((part) => part.trim())
    .filter((part) => part.length > 0)
}

function arraysEqual(a: readonly string[], b: readonly string[]): boolean {
  return a.length === b.length && a.every((item, idx) => item === b[idx])
}

function SymbolListInput({
  value,
  onChange,
  ...inputProps
}: {
  value: readonly string[]
  onChange: (tokens: string[]) => void
} & Omit<React.InputHTMLAttributes<HTMLInputElement>, 'value' | 'onChange' | 'type'>) {
  const [text, setText] = React.useState(() => value.join(', '))
  const lastEmittedRef = React.useRef<readonly string[]>(value)

  React.useEffect(() => {
    if (!arraysEqual(value, lastEmittedRef.current)) {
      lastEmittedRef.current = value
      setText(value.join(', '))
    }
  }, [value])

  return (
    <Input
      type="text"
      {...inputProps}
      value={text}
      onChange={(event) => {
        const nextText = event.target.value
        setText(nextText)
        const tokens = parseSymbolTokens(nextText)
        lastEmittedRef.current = tokens
        onChange(tokens)
      }}
    />
  )
}

export function ConfigSchemaForm({
  schema,
  values,
  errors,
  onChange,
  onResetField,
  sectionId,
  idPrefix = 'cfg',
}: ConfigSchemaFormProps) {
  const glossaryMap = React.useMemo(
    () => new Map(schema.glossary.map((entry) => [entry.id, entry])),
    [schema.glossary],
  )
  const formulaMap = React.useMemo(
    () => new Map(schema.formulas.map((f) => [f.id, f])),
    [schema.formulas],
  )

  const fields = React.useMemo(
    () => (sectionId ? schema.fields.filter((f) => f.section_id === sectionId) : schema.fields),
    [schema.fields, sectionId],
  )

  return (
    <div className="flex flex-col gap-5">
      {fields.map((field) => {
        const value = values[field.key]
        const error = errors[field.key]
        const inputId = `${idPrefix}-${field.key}`
        const isDefault = areConfigValuesEqual(value, field.default_value)
        const formula = field.formula_id ? formulaMap.get(field.formula_id) : undefined
        const glossaryEntries = field.glossary_ids
          .map((id) => glossaryMap.get(id))
          .filter((entry): entry is NonNullable<typeof entry> => entry !== undefined)

        return (
          <div
            key={field.key}
            className="flex flex-col gap-1.5 rounded-lg border border-line bg-panel p-3.5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                {!isDefault && <Badge variant="warning">Modified</Badge>}
                <span className="text-[11px] text-muted">
                  Default: {formatConfigValue(field.default_value, field)}
                </span>
              </div>
              {!isDefault && onResetField && (
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="h-7 px-2 text-xs"
                  onClick={() => onResetField(field.key)}
                  aria-label={`Reset ${field.label} to default`}
                >
                  <RotateCcw className="h-3 w-3" aria-hidden="true" />
                  Reset
                </Button>
              )}
            </div>

            {field.field_type === 'boolean' ? (
              <div className="flex flex-col gap-1">
                <div className="flex items-center justify-between gap-3 py-1">
                  <label htmlFor={inputId} className="text-sm font-medium text-ink">
                    {field.label}
                  </label>
                  <Switch
                    id={inputId}
                    checked={Boolean(value)}
                    onCheckedChange={(checked) => onChange(field.key, checked)}
                    aria-describedby={
                      error ? `${inputId}-description ${inputId}-error` : `${inputId}-description`
                    }
                    aria-invalid={error ? true : undefined}
                  />
                </div>
                <span id={`${inputId}-description`} className="text-xs text-muted">
                  {field.plain_help}
                </span>
                {error && (
                  <span
                    id={`${inputId}-error`}
                    role="alert"
                    className="text-xs font-medium text-danger"
                  >
                    {error}
                  </span>
                )}
              </div>
            ) : field.field_type === 'select' ? (
              <Field
                id={inputId}
                label={field.label}
                description={field.plain_help}
                {...(error ? { error } : {})}
              >
                <NativeSelect
                  value={typeof value === 'string' ? value : ''}
                  onChange={(event) => onChange(field.key, event.target.value)}
                >
                  {field.options.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </NativeSelect>
              </Field>
            ) : field.field_type === 'symbol_list' ? (
              <Field
                id={inputId}
                label={field.label}
                description={field.plain_help}
                {...(error ? { error } : {})}
              >
                <SymbolListInput
                  value={Array.isArray(value) ? value : []}
                  onChange={(tokens) => onChange(field.key, tokens)}
                />
              </Field>
            ) : field.field_type === 'number' ||
              field.field_type === 'integer' ||
              field.field_type === 'percent_bps' ? (
              <Field
                id={inputId}
                label={field.label}
                description={field.plain_help}
                {...(error ? { error } : {})}
              >
                <Input
                  type="number"
                  min={field.min_value ?? undefined}
                  max={field.max_value ?? undefined}
                  step={field.step ?? (field.field_type === 'number' ? 'any' : 1)}
                  value={typeof value === 'number' && !Number.isNaN(value) ? value : ''}
                  onChange={(event) => onChange(field.key, parseNumericInput(event.target.value))}
                />
              </Field>
            ) : (
              <Field
                id={inputId}
                label={field.label}
                description={field.plain_help}
                {...(error ? { error } : {})}
              >
                <Input
                  type="text"
                  value={typeof value === 'string' ? value : ''}
                  onChange={(event) => onChange(field.key, event.target.value)}
                />
              </Field>
            )}

            {glossaryEntries.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 pt-0.5">
                {glossaryEntries.map((entry) => (
                  <GlossaryTerm key={entry.id} entry={entry} />
                ))}
              </div>
            )}

            <ExplanationDisclosure
              fieldLabel={field.label}
              defaultRationale={field.default_rationale}
              uncertaintyNote={field.uncertainty_note}
              technicalNote={field.technical_note}
              formula={formula}
            />
          </div>
        )
      })}
    </div>
  )
}
