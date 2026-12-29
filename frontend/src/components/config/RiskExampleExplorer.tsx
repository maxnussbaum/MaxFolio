import * as React from 'react'
import {
  evaluateRiskExample,
  type ConfigSchemaDescriptor,
  type ConfigValues,
  type RiskExampleSpec,
} from '../../domain/configSchema'
import { formatCurrency, formatPercent } from '../../domain/format'
import { PrivacyValue } from '../PrivacyValue'
import { Alert, Field, Input } from '../ui'

export interface RiskExampleExplorerProps {
  schema: ConfigSchemaDescriptor
  example: RiskExampleSpec
  values: ConfigValues
  locale: string
  masked: boolean
}

export function RiskExampleExplorer({
  schema,
  example,
  values,
  locale,
  masked,
}: RiskExampleExplorerProps) {
  const [shockPct, setShockPct] = React.useState<number>(example.default_shock_pct)
  const result = React.useMemo(
    () => evaluateRiskExample(example, values, shockPct),
    [example, values, shockPct],
  )
  const formula = React.useMemo(
    () => schema.formulas.find((f) => f.id === example.formula_id),
    [schema.formulas, example.formula_id],
  )

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-line bg-panel p-4">
      <div className="flex flex-col gap-1">
        <strong className="text-sm text-ink">{example.label}</strong>
        <p className="m-0 text-xs text-muted">{example.description}</p>
      </div>

      <Field
        id={`risk-shock-${example.id}`}
        label={`Hypothetical equity shock (${shockPct}%)`}
        description="Slide between -60% and 0% to inspect first-order synthetic sensitivity."
      >
        <Input
          type="range"
          min={-60}
          max={0}
          step={5}
          value={shockPct}
          onChange={(event) => setShockPct(Number(event.target.value))}
          className="px-0 accent-[var(--accent)]"
        />
      </Field>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div className="rounded-md border border-line bg-bg p-3">
          <div className="text-[11px] text-muted">Equity Weight</div>
          <div className="text-lg font-bold tabular-nums text-ink">
            {formatPercent(result.equityWeightPct / 100, { locale, digits: 1 })}
          </div>
        </div>
        <div className="rounded-md border border-line bg-bg p-3">
          <div className="text-[11px] text-muted">{example.baseline_output_label}</div>
          <div className="text-lg font-bold tabular-nums text-ink">
            <PrivacyValue masked={masked}>
              {formatCurrency(result.impactAmount, { locale, masked })}
            </PrivacyValue>
          </div>
        </div>
        <div className="rounded-md border border-line bg-bg p-3">
          <div className="text-[11px] text-muted">Post-Shock Reference Value</div>
          <div className="text-lg font-bold tabular-nums text-ink">
            <PrivacyValue masked={masked}>
              {formatCurrency(result.postShockValue, { locale, masked })}
            </PrivacyValue>
          </div>
        </div>
      </div>

      {formula && (
        <pre className="m-0 overflow-x-auto rounded border border-line bg-panel-muted p-2 font-mono text-[11px] text-muted">
          {formula.expression}
        </pre>
      )}

      <Alert variant="info">{example.disclaimer}</Alert>
    </div>
  )
}
