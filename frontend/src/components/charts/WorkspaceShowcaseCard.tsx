import { TIME_SERIES_FIXTURE_VERSION } from '../../domain/timeSeriesFixtures'
import { WidgetCard } from '../WidgetCard'
import { ChartSyncProvider } from './ChartSyncProvider'
import { EvidenceDrilldownDialog } from './EvidenceDrilldownDialog'
import { HistoricalModeGuard } from './HistoricalModeGuard'
import { WorkspaceGrid } from './WorkspaceGrid'
import { WorkspaceProvider, useWorkspace } from './WorkspaceProvider'
import { WorkspaceToolbar } from './WorkspaceToolbar'

function WorkspaceShowcaseInner() {
  const { activeWorkspace, resetVersion, setActiveRangePreset, setActiveAsOfDate } = useWorkspace()

  return (
    <ChartSyncProvider
      syncKey={`${activeWorkspace.id}:${resetVersion}`}
      initialPreset={activeWorkspace.rangePreset}
      initialAsOfDate={activeWorkspace.asOfDate}
      executionFlag="disabled"
      onRangePresetChange={setActiveRangePreset}
      onAsOfDateChange={setActiveAsOfDate}
    >
      <WidgetCard
        title="Shared Charts & Saved Workspaces"
        description="Synchronized Recharts visualizations with drag/resize grid, WCAG keyboard layout controls, dated provenance drill-down, and fail-closed historical mode."
        badge={`M05c · ${TIME_SERIES_FIXTURE_VERSION}`}
        badgeVariant="accent"
        infoHint="Workspace layouts are persisted locally as non-sensitive JSON (maxfolio.workspaces.v1). No live data or execution."
      >
        <div className="flex flex-col gap-4">
          <WorkspaceToolbar />
          <HistoricalModeGuard />
          <WorkspaceGrid />
        </div>
      </WidgetCard>
      <EvidenceDrilldownDialog />
    </ChartSyncProvider>
  )
}

export function WorkspaceShowcaseCard() {
  return (
    <WorkspaceProvider>
      <WorkspaceShowcaseInner />
    </WorkspaceProvider>
  )
}
