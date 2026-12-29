import * as React from 'react'
import type { DateRangePreset } from '../../domain/chartSync'
import type { ParseResult, StorageLike } from '../../domain/preferences'
import {
  DEFAULT_WORKSPACE_STORE,
  MAX_SAVED_WORKSPACES,
  cloneWorkspaceStore,
  cycleWidgetWidth,
  loadWorkspaces,
  moveWidget,
  parseWorkspacesJson,
  saveWorkspaces,
  serializeWorkspaces,
  toggleWidgetVisibility,
  type GridItemLayout,
  type SavedWorkspace,
  type WorkspaceStore,
  type WorkspaceWidgetId,
} from '../../domain/workspace'

interface WorkspaceContextValue {
  store: WorkspaceStore
  activeWorkspace: SavedWorkspace
  resetVersion: number
  selectWorkspace: (id: string) => void
  saveWorkspaceAs: (name: string) => { ok: true; workspace: SavedWorkspace } | { ok: false; error: string }
  deleteWorkspace: (id: string) => void
  resetWorkspaces: () => void
  updateActiveLayout: (layout: GridItemLayout[]) => void
  moveActiveWidget: (widgetId: WorkspaceWidgetId, direction: 'up' | 'down') => void
  cycleActiveWidgetWidth: (widgetId: WorkspaceWidgetId, cols?: number) => void
  toggleActiveWidgetVisibility: (widgetId: WorkspaceWidgetId) => void
  setActiveRangePreset: (preset: DateRangePreset) => void
  setActiveAsOfDate: (asOfDate: string | null) => void
  exportJson: () => string
  importJson: (raw: string) => ParseResult<WorkspaceStore>
}

const WorkspaceContext = React.createContext<WorkspaceContextValue | null>(null)

function getBrowserStorage(): StorageLike | null {
  if (typeof window === 'undefined') {
    return null
  }
  try {
    return window.localStorage
  } catch {
    return null
  }
}

export interface WorkspaceProviderProps {
  children: React.ReactNode
  storage?: StorageLike | null
}

export function WorkspaceProvider({ children, storage }: WorkspaceProviderProps) {
  const activeStorage = storage === undefined ? getBrowserStorage() : storage
  const [store, setStore] = React.useState<WorkspaceStore>(() => loadWorkspaces(activeStorage))
  const storeRef = React.useRef<WorkspaceStore>(store)
  const [resetVersion, setResetVersion] = React.useState(0)

  const commit = React.useCallback(
    (updater: (prev: WorkspaceStore) => WorkspaceStore) => {
      const next = updater(storeRef.current)
      storeRef.current = next
      saveWorkspaces(activeStorage, next)
      setStore(next)
    },
    [activeStorage],
  )

  const activeWorkspace = React.useMemo<SavedWorkspace>(() => {
    return (
      store.workspaces.find((ws) => ws.id === store.activeWorkspaceId) ??
      store.workspaces[0] ??
      cloneWorkspaceStore(DEFAULT_WORKSPACE_STORE).workspaces[0]!
    )
  }, [store])

  const mutateActive = React.useCallback(
    (updater: (ws: SavedWorkspace) => SavedWorkspace) => {
      commit((prev) => ({
        ...prev,
        workspaces: prev.workspaces.map((ws) =>
          ws.id === prev.activeWorkspaceId ? updater(ws) : ws,
        ),
      }))
    },
    [commit],
  )

  const value = React.useMemo<WorkspaceContextValue>(
    () => ({
      store,
      activeWorkspace,
      resetVersion,
      selectWorkspace: (id) => {
        commit((prev) => {
          if (!prev.workspaces.some((ws) => ws.id === id)) {
            return prev
          }
          return { ...prev, activeWorkspaceId: id }
        })
      },
      saveWorkspaceAs: (name) => {
        const trimmed = name.trim()
        if (!trimmed) {
          return { ok: false, error: 'Workspace name is required.' }
        }
        const current = storeRef.current
        if (current.workspaces.length >= MAX_SAVED_WORKSPACES) {
          return {
            ok: false,
            error: `Maximum of ${MAX_SAVED_WORKSPACES} saved workspaces reached.`,
          }
        }
        const source =
          current.workspaces.find((ws) => ws.id === current.activeWorkspaceId) ??
          current.workspaces[0] ??
          cloneWorkspaceStore(DEFAULT_WORKSPACE_STORE).workspaces[0]!
        const existingIds = new Set(current.workspaces.map((ws) => ws.id))
        let newId = `ws_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`
        while (existingIds.has(newId)) {
          newId = `ws_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`
        }
        const created: SavedWorkspace = {
          ...source,
          id: newId,
          name: trimmed.slice(0, 80),
          layout: source.layout.map((item) => ({ ...item })),
          hiddenWidgets: [...source.hiddenWidgets],
        }
        commit((prev) => ({
          ...prev,
          activeWorkspaceId: newId,
          workspaces: [...prev.workspaces, created],
        }))
        return { ok: true, workspace: created }
      },
      deleteWorkspace: (id) => {
        commit((prev) => {
          if (id === 'ws_default' || prev.workspaces.length <= 1) {
            return prev
          }
          const remaining = prev.workspaces.filter((ws) => ws.id !== id)
          if (remaining.length === 0) {
            return prev
          }
          const nextActive =
            prev.activeWorkspaceId === id ? (remaining[0]?.id ?? 'ws_default') : prev.activeWorkspaceId
          return { ...prev, activeWorkspaceId: nextActive, workspaces: remaining }
        })
      },
      resetWorkspaces: () => {
        commit(() => cloneWorkspaceStore(DEFAULT_WORKSPACE_STORE))
        setResetVersion((v) => v + 1)
      },
      updateActiveLayout: (layout) => {
        mutateActive((ws) => ({ ...ws, layout: layout.map((item) => ({ ...item })) }))
      },
      moveActiveWidget: (widgetId, direction) => {
        mutateActive((ws) => ({
          ...ws,
          layout: moveWidget(ws.layout, widgetId, direction, ws.hiddenWidgets),
        }))
      },
      cycleActiveWidgetWidth: (widgetId, cols = 12) => {
        mutateActive((ws) => ({ ...ws, layout: cycleWidgetWidth(ws.layout, widgetId, cols) }))
      },
      toggleActiveWidgetVisibility: (widgetId) => {
        mutateActive((ws) => ({
          ...ws,
          hiddenWidgets: toggleWidgetVisibility(ws.hiddenWidgets, widgetId),
        }))
      },
      setActiveRangePreset: (rangePreset) => {
        mutateActive((ws) => ({ ...ws, rangePreset }))
      },
      setActiveAsOfDate: (asOfDate) => {
        mutateActive((ws) => ({ ...ws, asOfDate }))
      },
      exportJson: () => serializeWorkspaces(store),
      importJson: (raw) => {
        const parsed = parseWorkspacesJson(raw)
        if (parsed.ok) {
          commit(() => parsed.value)
          setResetVersion((v) => v + 1)
        }
        return parsed
      },
    }),
    [activeWorkspace, commit, mutateActive, resetVersion, store],
  )

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>
}

export function useWorkspace(): WorkspaceContextValue {
  const ctx = React.useContext(WorkspaceContext)
  if (!ctx) {
    throw new Error('useWorkspace must be used within WorkspaceProvider')
  }
  return ctx
}
