import type { WorkspaceWidgetId } from './workspace'

export type ChartKind = 'area' | 'bar' | 'drift'
export type ChartUnit = 'currency' | 'percent'

export interface ChartCatalogEntry {
  id: WorkspaceWidgetId
  title: string
  description: string
  kind: ChartKind
  unit: ChartUnit
  sensitive: boolean
  infoHint: string
  badge: string
}

export const CHART_CATALOG: readonly ChartCatalogEntry[] = [
  {
    id: 'portfolio_value',
    title: 'Portfolio vs Benchmark',
    description: 'Synthetic cumulative value curve synchronized across workspace widgets.',
    kind: 'area',
    unit: 'currency',
    sensitive: true,
    infoHint: 'Click any point or table row to inspect dated provenance evidence. Respects Privacy Mask.',
    badge: 'Area · USD',
  },
  {
    id: 'daily_return',
    title: 'Daily Return vs Benchmark',
    description: 'Daily percentage return comparison on the active date window.',
    kind: 'bar',
    unit: 'percent',
    sensitive: false,
    infoHint: 'Synchronized hover cursor shares the active date with Portfolio Value and Allocation Drift.',
    badge: 'Bar · %',
  },
  {
    id: 'allocation_drift',
    title: 'Allocation Drift',
    description: 'Portfolio weight drift relative to synthetic target allocation.',
    kind: 'drift',
    unit: 'percent',
    sensitive: false,
    infoHint: 'Shows percentage-point deviation over time; click any date to inspect underlying sleeve weights.',
    badge: 'Area · Drift',
  },
]

export function listChartEntries(): readonly ChartCatalogEntry[] {
  return CHART_CATALOG
}

export function getChartEntry(id: WorkspaceWidgetId): ChartCatalogEntry {
  const found = CHART_CATALOG.find((entry) => entry.id === id)
  if (!found) {
    throw new Error(`Unknown chart catalog entry: ${id}`)
  }
  return found
}
