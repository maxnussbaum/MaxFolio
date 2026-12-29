import * as React from 'react'
import { ChevronDown, Sigma } from 'lucide-react'
import type { FormulaSpec } from '../../domain/configSchema'
import { Button, Collapsible, CollapsibleContent, CollapsibleTrigger } from '../ui'

export interface ExplanationDisclosureProps {
  defaultRationale: string
  uncertaintyNote?: string | null | undefined
  technicalNote?: string | null | undefined
  formula?: FormulaSpec | undefined
  fieldLabel: string
}

export function ExplanationDisclosure({
  defaultRationale,
  uncertaintyNote,
  technicalNote,
  formula,
  fieldLabel,
}: ExplanationDisclosureProps) {
  const [whyOpen, setWhyOpen] = React.useState(false)
  const [formulaOpen, setFormulaOpen] = React.useState(false)

  return (
    <div className="mt-1 flex flex-col gap-1">
      <div className="flex flex-wrap items-center gap-2">
        <Collapsible open={whyOpen} onOpenChange={setWhyOpen}>
          <CollapsibleTrigger asChild>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-7 px-2 text-xs text-muted hover:text-ink"
              aria-label={`Why this default for ${fieldLabel}`}
            >
              <ChevronDown
                className={`h-3 w-3 transition-transform ${whyOpen ? 'rotate-180' : ''}`}
                aria-hidden="true"
              />
              {whyOpen ? 'Hide rationale' : 'Why this default?'}
            </Button>
          </CollapsibleTrigger>
          <CollapsibleContent className="mt-1 rounded-md border border-line bg-panel-muted p-2.5 text-xs text-ink">
            <p className="m-0">
              <strong className="font-semibold">Default rationale:</strong> {defaultRationale}
            </p>
            {uncertaintyNote && (
              <p className="m-0 mt-1.5 text-muted">
                <strong className="font-semibold text-ink">Uncertainty:</strong> {uncertaintyNote}
              </p>
            )}
            {technicalNote && (
              <p className="m-0 mt-1.5 font-mono text-[11px] text-muted">{technicalNote}</p>
            )}
          </CollapsibleContent>
        </Collapsible>

        {formula && (
          <Collapsible open={formulaOpen} onOpenChange={setFormulaOpen}>
            <CollapsibleTrigger asChild>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-7 px-2 text-xs text-muted hover:text-ink"
                aria-label={`Show technical formula for ${fieldLabel}`}
              >
                <Sigma className="h-3 w-3" aria-hidden="true" />
                {formulaOpen ? 'Hide formula' : 'Show formula'}
              </Button>
            </CollapsibleTrigger>
            <CollapsibleContent className="mt-1 rounded-md border border-line bg-bg p-2.5 text-xs text-ink">
              <div className="font-semibold">{formula.label}</div>
              <p className="m-0 mt-1 text-muted">{formula.plain_summary}</p>
              <pre className="mt-2 overflow-x-auto rounded border border-line bg-panel p-2 font-mono text-[11px] text-ink">
                {formula.expression}
              </pre>
              {formula.variables.length > 0 && (
                <ul className="m-0 mt-2 list-disc space-y-0.5 pl-4 text-[11px] text-muted">
                  {formula.variables.map((v) => (
                    <li key={v.symbol}>
                      <code className="font-mono text-ink">{v.symbol}</code>: {v.meaning}
                    </li>
                  ))}
                </ul>
              )}
              <p className="m-0 mt-2 border-t border-line pt-1.5 text-[11px] text-muted">
                <strong className="text-ink">Uncertainty:</strong> {formula.uncertainty_note}
              </p>
            </CollapsibleContent>
          </Collapsible>
        )}
      </div>
    </div>
  )
}
