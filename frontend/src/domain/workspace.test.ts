import { describe, expect, test } from 'vitest'
import {
  DEFAULT_WORKSPACE_STORE,
  WORKSPACE_STORAGE_KEY,
  cycleWidgetWidth,
  loadWorkspaces,
  moveWidget,
  parseWorkspacesJson,
  sanitizeWorkspaceStore,
  saveWorkspaces,
  serializeWorkspaces,
  toggleWidgetVisibility,
} from './workspace'
import type { StorageLike } from './preferences'

function makeMemoryStorage(): StorageLike & { data: Map<string, string> } {
  const data = new Map<string, string>()
  return {
    data,
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => {
      data.set(key, value)
    },
  }
}

describe('workspace domain', () => {
  test('default workspace store round-trips cleanly through JSON serialization', () => {
    const raw = serializeWorkspaces(DEFAULT_WORKSPACE_STORE)
    const parsed = parseWorkspacesJson(raw)
    expect(parsed.ok).toBe(true)
    if (parsed.ok) {
      expect(parsed.value.version).toBe(1)
      expect(parsed.value.activeWorkspaceId).toBe(DEFAULT_WORKSPACE_STORE.activeWorkspaceId)
      expect(parsed.value.workspaces.length).toBeGreaterThanOrEqual(2)
    }
  })

  test('parseWorkspacesJson rejects malformed JSON, wrong version, and unknown widget IDs', () => {
    expect(parseWorkspacesJson('{bad').ok).toBe(false)
    expect(parseWorkspacesJson(JSON.stringify({ version: 2, activeWorkspaceId: 'a', workspaces: [] })).ok).toBe(false)

    const badWidget = {
      version: 1,
      activeWorkspaceId: 'ws_default',
      workspaces: [
        {
          id: 'ws_default',
          name: 'Default',
          layout: [{ i: 'evil_widget', x: 0, y: 0, w: 6, h: 4 }],
          hiddenWidgets: [],
          rangePreset: '3M',
          asOfDate: null,
        },
      ],
    }
    expect(parseWorkspacesJson(JSON.stringify(badWidget)).ok).toBe(false)
  })

  test('sanitizeWorkspaceStore rejects empty workspaces or missing activeWorkspaceId', () => {
    expect(
      sanitizeWorkspaceStore({
        version: 1,
        activeWorkspaceId: 'missing',
        workspaces: DEFAULT_WORKSPACE_STORE.workspaces,
      }).ok,
    ).toBe(false)

    expect(
      sanitizeWorkspaceStore({
        version: 1,
        activeWorkspaceId: 'ws_default',
        workspaces: [],
      }).ok,
    ).toBe(false)
  })

  test('loadWorkspaces falls back to defaults on null storage or corrupt payload', () => {
    expect(loadWorkspaces(null)).toEqual(DEFAULT_WORKSPACE_STORE)

    const storage = makeMemoryStorage()
    storage.setItem(WORKSPACE_STORAGE_KEY, 'not json')
    expect(loadWorkspaces(storage)).toEqual(DEFAULT_WORKSPACE_STORE)
  })

  test('saveWorkspaces persists and swallows storage quota errors', () => {
    const storage = makeMemoryStorage()
    saveWorkspaces(storage, DEFAULT_WORKSPACE_STORE)
    expect(loadWorkspaces(storage)).toEqual(DEFAULT_WORKSPACE_STORE)

    const throwingStorage: StorageLike = {
      getItem: () => null,
      setItem: () => {
        throw new Error('QuotaExceededError')
      },
    }
    expect(() => saveWorkspaces(throwingStorage, DEFAULT_WORKSPACE_STORE)).not.toThrow()
  })

  test('moveWidget swaps vertical ordering cleanly and respects bounds', () => {
    const layout = [
      { i: 'portfolio_value' as const, x: 0, y: 0, w: 12, h: 4 },
      { i: 'daily_return' as const, x: 0, y: 4, w: 6, h: 4 },
      { i: 'allocation_drift' as const, x: 6, y: 4, w: 6, h: 4 },
    ]
    const movedUp = moveWidget(layout, 'daily_return', 'up')
    expect(movedUp.find((item) => item.i === 'daily_return')?.y).toBe(0)
    expect(movedUp.find((item) => item.i === 'portfolio_value')?.y).toBe(4)

    const alreadyTop = moveWidget(movedUp, 'daily_return', 'up')
    expect(alreadyTop.find((item) => item.i === 'daily_return')?.y).toBe(0)

    const movedDown = moveWidget(layout, 'portfolio_value', 'down')
    expect(movedDown.find((item) => item.i === 'portfolio_value')?.y).toBe(4)
  })

  test('cycleWidgetWidth cycles 4 -> 6 -> 12 -> 4 and clamps x within cols', () => {
    const layout = [{ i: 'daily_return' as const, x: 8, y: 0, w: 4, h: 4 }]
    const toSix = cycleWidgetWidth(layout, 'daily_return', 12)
    expect(toSix[0]?.w).toBe(6)
    expect(toSix[0]?.x).toBeLessThanOrEqual(6)

    const toTwelve = cycleWidgetWidth(toSix, 'daily_return', 12)
    expect(toTwelve[0]?.w).toBe(12)
    expect(toTwelve[0]?.x).toBe(0)

    const backToFour = cycleWidgetWidth(toTwelve, 'daily_return', 12)
    expect(backToFour[0]?.w).toBe(4)
  })

  test('toggleWidgetVisibility adds and removes widget IDs without duplicates', () => {
    expect(toggleWidgetVisibility([], 'daily_return')).toEqual(['daily_return'])
    expect(toggleWidgetVisibility(['daily_return'], 'daily_return')).toEqual([])
  })

  test('sanitizeWorkspaceStore rejects layout items where x + w > 12', () => {
    expect(
      sanitizeWorkspaceStore({
        version: 1,
        activeWorkspaceId: 'ws_default',
        workspaces: [
          {
            id: 'ws_default',
            name: 'Default',
            layout: [{ i: 'portfolio_value', x: 11, y: 0, w: 12, h: 4 }],
            hiddenWidgets: [],
            rangePreset: '3M',
            asOfDate: null,
          },
        ],
      }).ok,
    ).toBe(false)
  })

  test('moveWidget swaps only among visible widgets when hiddenWidgets are provided', () => {
    const layout = [
      { i: 'portfolio_value' as const, x: 0, y: 0, w: 12, h: 4 },
      { i: 'daily_return' as const, x: 0, y: 4, w: 6, h: 4 },
      { i: 'allocation_drift' as const, x: 6, y: 4, w: 6, h: 4 },
    ]
    const moved = moveWidget(layout, 'portfolio_value', 'down', ['daily_return'])
    expect(moved.find((item) => item.i === 'allocation_drift')?.y).toBe(0)
    expect(moved.find((item) => item.i === 'portfolio_value')?.y).toBe(4)
    expect(moved.find((item) => item.i === 'portfolio_value')?.x).toBe(0)
    expect(moved.find((item) => item.i === 'daily_return')?.y).toBe(4)
    expect(moved.find((item) => item.i === 'daily_return')?.x).toBe(0)
    expect(
      sanitizeWorkspaceStore({
        version: 1,
        activeWorkspaceId: 'ws_default',
        workspaces: [
          {
            id: 'ws_default',
            name: 'Default',
            layout: moved,
            hiddenWidgets: ['daily_return'],
            rangePreset: '3M',
            asOfDate: null,
          },
        ],
      }).ok,
    ).toBe(true)
  })

  test('loadWorkspaces handles throwing getItem and saveWorkspaces handles null storage', () => {
    const throwingGet: StorageLike = {
      getItem: () => {
        throw new Error('SecurityError')
      },
      setItem: () => {},
    }
    expect(loadWorkspaces(throwingGet)).toEqual(DEFAULT_WORKSPACE_STORE)
    expect(() => saveWorkspaces(null, DEFAULT_WORKSPACE_STORE)).not.toThrow()
  })

  test('moveWidget handles unknown ID and bottom boundary without corrupting layout', () => {
    const layout = [
      { i: 'portfolio_value' as const, x: 0, y: 0, w: 12, h: 4 },
      { i: 'daily_return' as const, x: 0, y: 4, w: 6, h: 4 },
    ]
    expect(moveWidget(layout, 'allocation_drift', 'up')).toEqual(layout)
    expect(moveWidget(layout, 'daily_return', 'down')).toEqual(layout)
    const cycled = cycleWidgetWidth(layout, 'daily_return', 12)
    expect(cycled.find((item) => item.i === 'portfolio_value')?.w).toBe(12)
    expect(cycled.find((item) => item.i === 'daily_return')?.w).toBe(12)
  })

  test('sanitizeWorkspaceStore rejects duplicate workspace IDs and duplicate widget IDs', () => {
    const dupWs = {
      version: 1,
      activeWorkspaceId: 'ws_dup',
      workspaces: [
        {
          id: 'ws_dup',
          name: 'One',
          layout: [{ i: 'portfolio_value', x: 0, y: 0, w: 12, h: 4 }],
          hiddenWidgets: [],
          rangePreset: '3M',
          asOfDate: null,
        },
        {
          id: 'ws_dup',
          name: 'Two',
          layout: [{ i: 'portfolio_value', x: 0, y: 0, w: 12, h: 4 }],
          hiddenWidgets: [],
          rangePreset: '3M',
          asOfDate: null,
        },
      ],
    }
    expect(sanitizeWorkspaceStore(dupWs).ok).toBe(false)

    const dupWidget = {
      version: 1,
      activeWorkspaceId: 'ws_ok',
      workspaces: [
        {
          id: 'ws_ok',
          name: 'One',
          layout: [
            { i: 'portfolio_value', x: 0, y: 0, w: 6, h: 4 },
            { i: 'portfolio_value', x: 6, y: 0, w: 6, h: 4 },
          ],
          hiddenWidgets: [],
          rangePreset: '3M',
          asOfDate: null,
        },
      ],
    }
    expect(sanitizeWorkspaceStore(dupWidget).ok).toBe(false)
  })
})
