import { describe, expect, test } from 'vitest'
import { getChartEntry, listChartEntries } from './chartCatalog'

describe('chartCatalog', () => {
  test('listChartEntries returns all registered chart descriptors', () => {
    const entries = listChartEntries()
    expect(entries.map((entry) => entry.id)).toEqual([
      'portfolio_value',
      'daily_return',
      'allocation_drift',
    ])
  })

  test('getChartEntry returns descriptor for known ID and throws for unknown ID', () => {
    expect(getChartEntry('portfolio_value').sensitive).toBe(true)
    expect(getChartEntry('daily_return').sensitive).toBe(false)
    expect(() => getChartEntry('unknown_id' as never)).toThrow(/Unknown chart catalog entry/)
  })
})
