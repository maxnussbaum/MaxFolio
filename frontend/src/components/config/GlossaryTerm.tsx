import * as React from 'react'
import { HelpCircle } from 'lucide-react'
import type { GlossaryEntry } from '../../domain/configSchema'
import { Tooltip, TooltipContent, TooltipTrigger } from '../ui'

export interface GlossaryTermProps {
  entry: GlossaryEntry
  className?: string
}

export function GlossaryTerm({ entry, className }: GlossaryTermProps) {
  const [open, setOpen] = React.useState(false)

  return (
    <Tooltip open={open} onOpenChange={setOpen}>
      <TooltipTrigger asChild>
        <button
          type="button"
          onClick={() => setOpen((prev) => !prev)}
          aria-label={`Glossary: ${entry.term}`}
          className={`inline-flex cursor-pointer items-center gap-1 rounded border-b border-dashed border-accent bg-transparent px-0.5 text-xs font-medium text-accent hover:bg-panel-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${className ?? ''}`}
        >
          <HelpCircle className="h-3 w-3 shrink-0" aria-hidden="true" />
          <span>{entry.term}</span>
        </button>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs space-y-1 text-left">
        <div className="font-semibold">{entry.term}</div>
        <p className="m-0 text-xs leading-snug">{entry.plain_definition}</p>
        {entry.technical_note && (
          <p className="m-0 border-t border-line pt-1 text-[11px] opacity-85">
            {entry.technical_note}
          </p>
        )}
      </TooltipContent>
    </Tooltip>
  )
}
