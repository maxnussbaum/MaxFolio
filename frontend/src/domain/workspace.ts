import { z } from 'zod'
import type { ParseResult, StorageLike } from './preferences'
import { isValidIsoDate, type DateRangePreset } from './chartSync'

export const WORKSPACE_STORAGE_KEY = 'maxfolio.workspaces.v1'

export const WORKSPACE_WIDGET_IDS = [
  'portfolio_value',
  'daily_return',
  'allocation_drift',
] as const

export type WorkspaceWidgetId = (typeof WORKSPACE_WIDGET_IDS)[number]

export interface GridItemLayout {
  i: WorkspaceWidgetId
  x: number
  y: number
  w: number
  h: number
  minW?: number
  minH?: number
}

export interface SavedWorkspace {
  id: string
  name: string
  layout: GridItemLayout[]
  hiddenWidgets: WorkspaceWidgetId[]
  rangePreset: DateRangePreset
  asOfDate: string | null
}

export interface WorkspaceStore {
  version: 1
  activeWorkspaceId: string
  workspaces: SavedWorkspace[]
}

const widgetIdSchema = z.enum(WORKSPACE_WIDGET_IDS)
const dateRangePresetSchema = z.enum(['1M', '3M', '6M', 'ALL', 'custom'])

export const MAX_SAVED_WORKSPACES = 25

const gridItemSchema = z
  .object({
    i: widgetIdSchema,
    x: z.number().int().min(0).max(11),
    y: z.number().int().min(0).max(100),
    w: z.number().int().min(1).max(12),
    h: z.number().int().min(2).max(20),
    minW: z.number().int().min(1).max(12).optional(),
    minH: z.number().int().min(1).max(20).optional(),
  })
  .refine((item) => item.x + item.w <= 12, {
    message: 'Widget x + w must not exceed 12 columns.',
  })

const savedWorkspaceSchema = z.object({
  id: z.string().trim().min(1).max(64),
  name: z.string().trim().min(1).max(80),
  layout: z.array(gridItemSchema).min(1).max(20),
  hiddenWidgets: z.array(widgetIdSchema).max(WORKSPACE_WIDGET_IDS.length),
  rangePreset: dateRangePresetSchema,
  asOfDate: z
    .string()
    .nullable()
    .refine((value) => value === null || isValidIsoDate(value), {
      message: 'asOfDate must be null or a valid YYYY-MM-DD date.',
    }),
})

const workspaceStoreSchema = z.object({
  version: z.literal(1),
  activeWorkspaceId: z.string().trim().min(1).max(64),
  workspaces: z.array(savedWorkspaceSchema).min(1).max(MAX_SAVED_WORKSPACES),
})

export const DEFAULT_LAYOUT: readonly GridItemLayout[] = [
  { i: 'portfolio_value', x: 0, y: 0, w: 12, h: 4, minW: 4, minH: 3 },
  { i: 'daily_return', x: 0, y: 4, w: 6, h: 4, minW: 4, minH: 3 },
  { i: 'allocation_drift', x: 6, y: 4, w: 6, h: 4, minW: 4, minH: 3 },
]

export const DEFAULT_WORKSPACE_STORE: WorkspaceStore = {
  version: 1,
  activeWorkspaceId: 'ws_default',
  workspaces: [
    {
      id: 'ws_default',
      name: 'Default Overview',
      layout: DEFAULT_LAYOUT.map((item) => ({ ...item })),
      hiddenWidgets: [],
      rangePreset: '3M',
      asOfDate: null,
    },
    {
      id: 'ws_risk_focus',
      name: 'Risk & Drift Focus',
      layout: [
        { i: 'allocation_drift', x: 0, y: 0, w: 6, h: 4, minW: 4, minH: 3 },
        { i: 'daily_return', x: 6, y: 0, w: 6, h: 4, minW: 4, minH: 3 },
        { i: 'portfolio_value', x: 0, y: 4, w: 12, h: 4, minW: 4, minH: 3 },
      ],
      hiddenWidgets: [],
      rangePreset: '1M',
      asOfDate: null,
    },
  ],
}

export function cloneWorkspaceStore(store: WorkspaceStore): WorkspaceStore {
  return {
    version: 1,
    activeWorkspaceId: store.activeWorkspaceId,
    workspaces: store.workspaces.map((ws) => ({
      ...ws,
      layout: ws.layout.map((item) => ({ ...item })),
      hiddenWidgets: [...ws.hiddenWidgets],
    })),
  }
}

export function sanitizeWorkspaceStore(raw: unknown): ParseResult<WorkspaceStore> {
  const result = workspaceStoreSchema.safeParse(raw)
  if (!result.success) {
    return {
      ok: false,
      error: result.error.issues[0]?.message ?? 'Invalid workspace schema.',
    }
  }
  const store = result.data
  const ids = new Set<string>()
  for (const ws of store.workspaces) {
    if (ids.has(ws.id)) {
      return { ok: false, error: `Duplicate workspace id: ${ws.id}` }
    }
    ids.add(ws.id)
    const seenWidgets = new Set<WorkspaceWidgetId>()
    for (const item of ws.layout) {
      if (seenWidgets.has(item.i)) {
        return { ok: false, error: `Duplicate widget id "${item.i}" in workspace "${ws.name}".` }
      }
      seenWidgets.add(item.i)
    }
  }
  if (!ids.has(store.activeWorkspaceId)) {
    return { ok: false, error: 'activeWorkspaceId does not match any saved workspace.' }
  }
  return {
    ok: true,
    value: {
      version: 1,
      activeWorkspaceId: store.activeWorkspaceId,
      workspaces: store.workspaces.map((ws) => ({
        ...ws,
        layout: ws.layout.map((item) => ({
          i: item.i,
          x: item.x,
          y: item.y,
          w: item.w,
          h: item.h,
          ...(item.minW !== undefined ? { minW: item.minW } : {}),
          ...(item.minH !== undefined ? { minH: item.minH } : {}),
        })),
        hiddenWidgets: Array.from(new Set(ws.hiddenWidgets)),
      })),
    },
  }
}

export function serializeWorkspaces(store: WorkspaceStore): string {
  return JSON.stringify(store, null, 2)
}

export function parseWorkspacesJson(raw: string): ParseResult<WorkspaceStore> {
  let parsed: unknown
  try {
    parsed = JSON.parse(raw)
  } catch {
    return { ok: false, error: 'Workspace JSON is malformed.' }
  }
  return sanitizeWorkspaceStore(parsed)
}

export function loadWorkspaces(storage: StorageLike | null): WorkspaceStore {
  if (!storage) {
    return cloneWorkspaceStore(DEFAULT_WORKSPACE_STORE)
  }
  let raw: string | null = null
  try {
    raw = storage.getItem(WORKSPACE_STORAGE_KEY)
  } catch {
    return cloneWorkspaceStore(DEFAULT_WORKSPACE_STORE)
  }
  if (raw === null) {
    return cloneWorkspaceStore(DEFAULT_WORKSPACE_STORE)
  }
  const parsed = parseWorkspacesJson(raw)
  return parsed.ok ? parsed.value : cloneWorkspaceStore(DEFAULT_WORKSPACE_STORE)
}

export function saveWorkspaces(storage: StorageLike | null, store: WorkspaceStore): void {
  if (!storage) {
    return
  }
  try {
    storage.setItem(WORKSPACE_STORAGE_KEY, JSON.stringify(store))
  } catch {
    // Swallow storage quota/security errors so workspace controls never crash.
  }
}

export function moveWidget(
  layout: readonly GridItemLayout[],
  widgetId: WorkspaceWidgetId,
  direction: 'up' | 'down',
  hiddenWidgets: readonly WorkspaceWidgetId[] = [],
): GridItemLayout[] {
  const hiddenSet = new Set(hiddenWidgets)
  const cloned = layout.map((item) => ({ ...item }))
  const visible = cloned
    .filter((item) => !hiddenSet.has(item.i))
    .sort((a, b) => a.y - b.y || a.x - b.x)
  const idx = visible.findIndex((item) => item.i === widgetId)
  if (idx === -1) {
    return cloned.sort((a, b) => a.y - b.y || a.x - b.x)
  }
  const targetIdx = direction === 'up' ? idx - 1 : idx + 1
  if (targetIdx < 0 || targetIdx >= visible.length) {
    return cloned.sort((a, b) => a.y - b.y || a.x - b.x)
  }
  const current = visible[idx]
  const target = visible[targetIdx]
  if (!current || !target) {
    return cloned.sort((a, b) => a.y - b.y || a.x - b.x)
  }
  const prevY = current.y
  const prevX = current.x
  current.y = target.y
  current.x = Math.min(target.x, Math.max(0, 12 - current.w))
  target.y = prevY
  target.x = Math.min(prevX, Math.max(0, 12 - target.w))
  return cloned.sort((a, b) => a.y - b.y || a.x - b.x)
}

const WIDTH_CYCLE: readonly number[] = [4, 6, 12]

export function cycleWidgetWidth(
  layout: readonly GridItemLayout[],
  widgetId: WorkspaceWidgetId,
  cols = 12,
): GridItemLayout[] {
  return layout.map((item) => {
    if (item.i !== widgetId) {
      return { ...item }
    }
    const nextIdx = (WIDTH_CYCLE.indexOf(item.w) + 1) % WIDTH_CYCLE.length
    const nextW = Math.min(WIDTH_CYCLE[nextIdx] ?? 12, cols)
    const clampedX = Math.min(item.x, Math.max(0, cols - nextW))
    return { ...item, w: nextW, x: clampedX }
  })
}

export function toggleWidgetVisibility(
  hidden: readonly WorkspaceWidgetId[],
  widgetId: WorkspaceWidgetId,
): WorkspaceWidgetId[] {
  if (hidden.includes(widgetId)) {
    return hidden.filter((id) => id !== widgetId)
  }
  return [...hidden, widgetId]
}
