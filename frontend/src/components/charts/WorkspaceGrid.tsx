import * as React from 'react'
import { ArrowDown, ArrowUp, EyeOff, GripVertical, Maximize2 } from 'lucide-react'
import {
  ResponsiveGridLayout,
  useContainerWidth,
  type Layout,
} from 'react-grid-layout'
import { getChartEntry } from '../../domain/chartCatalog'
import {
  WORKSPACE_WIDGET_IDS,
  type GridItemLayout,
  type WorkspaceWidgetId,
} from '../../domain/workspace'
import { WidgetCard } from '../WidgetCard'
import { Button } from '../ui'
import { AllocationDriftChart } from './AllocationDriftChart'
import { DailyReturnChart } from './DailyReturnChart'
import { PortfolioValueChart } from './PortfolioValueChart'
import { useWorkspace } from './WorkspaceProvider'

function isWorkspaceWidgetId(value: string): value is WorkspaceWidgetId {
  return (WORKSPACE_WIDGET_IDS as readonly string[]).includes(value)
}

function renderChartWidget(id: WorkspaceWidgetId): React.ReactNode {
  switch (id) {
    case 'portfolio_value':
      return <PortfolioValueChart />
    case 'daily_return':
      return <DailyReturnChart />
    case 'allocation_drift':
      return <AllocationDriftChart />
  }
}

export function WorkspaceGrid() {
  const {
    activeWorkspace,
    updateActiveLayout,
    moveActiveWidget,
    cycleActiveWidgetWidth,
    toggleActiveWidgetVisibility,
  } = useWorkspace()
  const { width, containerRef, mounted } = useContainerWidth({ initialWidth: 1024 })
  const [breakpoint, setBreakpoint] = React.useState<string>('lg')
  const [announcement, setAnnouncement] = React.useState('')

  const visibleItems = React.useMemo(() => {
    const hiddenSet = new Set(activeWorkspace.hiddenWidgets)
    return activeWorkspace.layout
      .filter((item) => !hiddenSet.has(item.i))
      .sort((a, b) => a.y - b.y || a.x - b.x)
  }, [activeWorkspace.hiddenWidgets, activeWorkspace.layout])

  const lgLayout: Layout = React.useMemo(
    () =>
      visibleItems.map((item) => ({
        i: item.i,
        x: item.x,
        y: item.y,
        w: item.w,
        h: item.h,
        minW: item.minW ?? 4,
        minH: item.minH ?? 3,
      })),
    [visibleItems],
  )

  const mdLayout: Layout = React.useMemo(
    () =>
      visibleItems.map((item, idx) => ({
        i: item.i,
        x: 0,
        y: idx * 4,
        w: 6,
        h: item.h,
        static: true,
      })),
    [visibleItems],
  )

  const smLayout: Layout = React.useMemo(
    () =>
      visibleItems.map((item, idx) => ({
        i: item.i,
        x: 0,
        y: idx * 4,
        w: 1,
        h: item.h,
        static: true,
      })),
    [visibleItems],
  )

  const handleLayoutChange = React.useCallback(
    (nextLayout: Layout) => {
      // Only persist canonical 12-column desktop layouts; ignore md/sm stacked layouts.
      if (breakpoint !== 'lg' || width < 1024) {
        return
      }
      const updates = new Map<WorkspaceWidgetId, GridItemLayout>()
      for (const item of nextLayout) {
        if (!isWorkspaceWidgetId(item.i)) {
          continue
        }
        const w = Math.max(1, Math.min(12, Math.round(item.w)))
        const x = Math.max(0, Math.min(12 - w, Math.round(item.x)))
        updates.set(item.i, {
          i: item.i,
          x,
          y: Math.max(0, Math.round(item.y)),
          w,
          h: Math.max(2, Math.round(item.h)),
          minW: item.minW ?? 4,
          minH: item.minH ?? 3,
        })
      }
      if (updates.size === 0) {
        return
      }
      const merged = activeWorkspace.layout.map((existing) => updates.get(existing.i) ?? existing)
      const changed = merged.some((item, idx) => {
        const prev = activeWorkspace.layout[idx]
        return (
          !prev ||
          item.x !== prev.x ||
          item.y !== prev.y ||
          item.w !== prev.w ||
          item.h !== prev.h
        )
      })
      if (changed) {
        updateActiveLayout(merged)
      }
    },
    [activeWorkspace.layout, breakpoint, updateActiveLayout, width],
  )

  if (visibleItems.length === 0) {
    return (
      <div className="rounded-md border border-dashed border-line bg-panel-muted p-6 text-center text-sm text-muted">
        All widgets are hidden in this workspace. Use the restore buttons above to show a chart.
      </div>
    )
  }

  return (
    <div ref={containerRef} className="w-full min-w-0 max-w-full overflow-hidden">
      <div role="status" aria-live="polite" className="sr-only">
        {announcement}
      </div>
      {mounted && (
        <ResponsiveGridLayout
          width={Math.max(1, width)}
          layouts={{ lg: lgLayout, md: mdLayout, sm: smLayout }}
          breakpoints={{ lg: 1024, md: 680, sm: 0 }}
          cols={{ lg: 12, md: 6, sm: 1 }}
          rowHeight={86}
          margin={[16, 16]}
          containerPadding={[0, 0]}
          dragConfig={{ enabled: true, handle: '.mf-drag-handle' }}
          resizeConfig={{ enabled: true, handles: ['se'] }}
          onBreakpointChange={(nextBp) => setBreakpoint(nextBp)}
          onDragStop={handleLayoutChange}
          onResizeStop={handleLayoutChange}
        >
          {visibleItems.map((item, index) => {
            const entry = getChartEntry(item.i)
            return (
              <div key={item.i} className="min-w-0" data-testid={`workspace-widget-${item.i}`}>
                <WidgetCard
                  className="h-full overflow-hidden"
                  title={entry.title}
                  description={entry.description}
                  badge={entry.badge}
                  infoHint={entry.infoHint}
                  detailsLabel="Layout controls"
                  details={
                    <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label={`Layout controls for ${entry.title}`}>
                      <span
                        className="mf-drag-handle inline-flex cursor-grab items-center gap-1 rounded border border-line bg-panel px-1.5 py-0.5 text-xs text-muted active:cursor-grabbing"
                        title="Drag handle"
                      >
                        <GripVertical className="h-3.5 w-3.5" aria-hidden="true" />
                        Drag
                      </span>
                      <Button
                        size="sm"
                        variant="ghost"
                        className="h-7 px-2 text-xs"
                        disabled={index === 0}
                        aria-label={`Move ${entry.title} up`}
                        onClick={() => {
                          moveActiveWidget(item.i, 'up')
                          setAnnouncement(`Moved ${entry.title} up.`)
                        }}
                      >
                        <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                        Up
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        className="h-7 px-2 text-xs"
                        disabled={index === visibleItems.length - 1}
                        aria-label={`Move ${entry.title} down`}
                        onClick={() => {
                          moveActiveWidget(item.i, 'down')
                          setAnnouncement(`Moved ${entry.title} down.`)
                        }}
                      >
                        <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                        Down
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        className="h-7 px-2 text-xs"
                        aria-label={`Cycle width for ${entry.title} (currently ${item.w} of 12 columns)`}
                        onClick={() => {
                          cycleActiveWidgetWidth(item.i, 12)
                          setAnnouncement(`Resized ${entry.title}.`)
                        }}
                      >
                        <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Width {item.w}/12
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        className="h-7 px-2 text-xs"
                        aria-label={`Hide ${entry.title}`}
                        onClick={() => {
                          toggleActiveWidgetVisibility(item.i)
                          setAnnouncement(`Hidden ${entry.title}.`)
                        }}
                      >
                        <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />
                        Hide
                      </Button>
                    </div>
                  }
                >
                  {renderChartWidget(item.i)}
                </WidgetCard>
              </div>
            )
          })}
        </ResponsiveGridLayout>
      )}
    </div>
  )
}
