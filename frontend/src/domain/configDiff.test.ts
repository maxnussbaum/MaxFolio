import { describe, expect, test } from 'vitest'
import { computeConfigDiff, summarizeConfigDiff } from './configDiff'
import { BUNDLED_STRATEGY_SCHEMA } from './configFixtures'
import { getSchemaDefaults } from './configSchema'

describe('configDiff', () => {
  test('reports unchanged diff when baseline and draft are equal', () => {
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    const entries = computeConfigDiff(BUNDLED_STRATEGY_SCHEMA, defaults, { ...defaults })
    const summary = summarizeConfigDiff(entries)
    expect(summary.isDirty).toBe(false)
    expect(summary.changedCount).toBe(0)
    expect(summary.addedCount).toBe(0)
    expect(summary.removedCount).toBe(0)
    expect(entries.every((e) => e.matchesDefault)).toBe(true)
  })

  test('detects changed scalar and array values accurately', () => {
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    const draft = {
      ...defaults,
      us_equity_pct: 36,
      bond_pct: 28,
      drift_band_bps: 300,
      watchlist_symbols: ['EQ_CORE', 'BOND_CORE'],
    }
    const entries = computeConfigDiff(BUNDLED_STRATEGY_SCHEMA, defaults, draft)
    const summary = summarizeConfigDiff(entries)
    expect(summary.isDirty).toBe(true)
    expect(summary.changedCount).toBe(4)

    const drift = entries.find((e) => e.key === 'drift_band_bps')!
    expect(drift.kind).toBe('changed')
    expect(drift.formattedBefore).toBe('500 bps (5.00%)')
    expect(drift.formattedAfter).toBe('300 bps (3.00%)')
    expect(drift.matchesDefault).toBe(false)
  })

  test('detects added and removed fields', () => {
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    const baseline = { ...defaults }
    delete baseline.watchlist_symbols
    const draft = { ...defaults }
    delete draft.strategy_label

    const entries = computeConfigDiff(BUNDLED_STRATEGY_SCHEMA, baseline, draft)
    expect(entries.find((e) => e.key === 'watchlist_symbols')?.kind).toBe('added')
    expect(entries.find((e) => e.key === 'strategy_label')?.kind).toBe('removed')

    const summary = summarizeConfigDiff(entries)
    expect(summary.addedCount).toBe(1)
    expect(summary.removedCount).toBe(1)
  })
})
