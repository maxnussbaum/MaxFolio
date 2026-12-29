import * as React from 'react'
import { History, ShieldAlert } from 'lucide-react'
import { Alert, Badge, Button } from '../ui'
import { useChartSync } from './ChartSyncProvider'

export interface HistoricalModeGuardProps {
  onSimulatedSubmit?: () => void
  submitLabel?: string
}

export function HistoricalModeGuard({
  onSimulatedSubmit,
  submitLabel = 'Submit plan (simulated)',
}: HistoricalModeGuardProps) {
  const { executionGuard, isHistorical, resetToLatest, latestDate } = useChartSync()
  const blocked = !executionGuard.allowed
  const reasonId = React.useId()

  const handleClick = () => {
    // Fail-closed: never invoke callback if execution guard forbids it.
    if (blocked) {
      return
    }
    onSimulatedSubmit?.()
  }

  return (
    <div className="flex flex-col gap-2" data-testid="historical-mode-guard">
      {isHistorical && (
        <Alert variant="warning">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs">
              <History className="h-3.5 w-3.5" aria-hidden="true" />
              <strong>Historical mode:</strong> {executionGuard.reason}
            </span>
            <Button size="sm" variant="outline" onClick={resetToLatest}>
              Jump to latest ({latestDate})
            </Button>
          </div>
        </Alert>
      )}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line bg-panel-muted px-3 py-2">
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
          <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
          <Badge variant={isHistorical ? 'warning' : 'outline'}>
            {isHistorical ? 'Historical · Read-only' : 'Execution disabled'}
          </Badge>
          <span id={reasonId}>{executionGuard.reason}</span>
        </div>
        <Button
          size="sm"
          variant="outline"
          disabled={blocked}
          aria-disabled={blocked}
          aria-describedby={reasonId}
          onClick={handleClick}
        >
          {submitLabel}
        </Button>
      </div>
    </div>
  )
}
