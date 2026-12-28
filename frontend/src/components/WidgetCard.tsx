import * as React from 'react'
import { ChevronDown, Info } from 'lucide-react'
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from './ui'

export interface WidgetCardProps {
  title: string
  description?: string
  badge?: string
  badgeVariant?: 'neutral' | 'accent' | 'danger' | 'warning' | 'outline'
  infoHint?: string
  detailsLabel?: string
  details?: React.ReactNode
  children: React.ReactNode
  className?: string
}

export function WidgetCard({
  title,
  description,
  badge,
  badgeVariant = 'outline',
  infoHint,
  detailsLabel = 'Show details',
  details,
  children,
  className,
}: WidgetCardProps) {
  const [open, setOpen] = React.useState(false)

  return (
    <Card className={className}>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <CardTitle>{title}</CardTitle>
            {infoHint && (
              <Tooltip>
                <TooltipTrigger asChild>
                  <button
                    type="button"
                    aria-label={`About ${title}`}
                    className="inline-flex h-6 w-6 cursor-pointer items-center justify-center rounded-full bg-transparent text-muted hover:bg-panel-muted hover:text-ink"
                  >
                    <Info className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </TooltipTrigger>
                <TooltipContent>{infoHint}</TooltipContent>
              </Tooltip>
            )}
          </div>
          {badge && <Badge variant={badgeVariant}>{badge}</Badge>}
        </div>
        {description && <CardDescription>{description}</CardDescription>}
      </CardHeader>
      <CardContent>
        {children}
        {details && (
          <Collapsible open={open} onOpenChange={setOpen} className="border-t border-line pt-2">
            <CollapsibleTrigger asChild>
              <Button variant="ghost" size="sm" className="px-1.5">
                <ChevronDown
                  className={`h-3.5 w-3.5 transition-transform ${open ? 'rotate-180' : ''}`}
                  aria-hidden="true"
                />
                {open ? 'Hide details' : detailsLabel}
              </Button>
            </CollapsibleTrigger>
            <CollapsibleContent className="pt-2 text-xs text-muted">{details}</CollapsibleContent>
          </Collapsible>
        )}
      </CardContent>
    </Card>
  )
}
