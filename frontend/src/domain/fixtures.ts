export interface SyntheticHoldingRow {
  id: string
  symbol: string
  name: string
  assetClass: string
  weight: number
  marketValue: number
  dailyChange: number
  asOfDate: string
  status: 'synthetic' | 'delayed' | 'unknown'
}

export const SYNTHETIC_HOLDINGS_FIXTURES: readonly SyntheticHoldingRow[] = [
  {
    id: 'fx_us_eq',
    symbol: 'SYN-US',
    name: 'Synthetic US Total Equity Index',
    assetClass: 'Equity',
    weight: 0.45,
    marketValue: 45210.5,
    dailyChange: 0.0082,
    asOfDate: '2026-05-15',
    status: 'synthetic',
  },
  {
    id: 'fx_intl_eq',
    symbol: 'SYN-INTL',
    name: 'Synthetic International Equity Index',
    assetClass: 'Equity',
    weight: 0.3,
    marketValue: 30120.25,
    dailyChange: -0.0034,
    asOfDate: '2026-05-15',
    status: 'synthetic',
  },
  {
    id: 'fx_bonds',
    symbol: 'SYN-BND',
    name: 'Synthetic Aggregate Bond Index',
    assetClass: 'Fixed Income',
    weight: 0.2,
    marketValue: 20050.0,
    dailyChange: 0.0012,
    asOfDate: '2026-05-14',
    status: 'delayed',
  },
  {
    id: 'fx_cash',
    symbol: 'SYN-CASH',
    name: 'Synthetic Reserve Cash Sweep',
    assetClass: 'Cash',
    weight: 0.05,
    marketValue: 5000.0,
    dailyChange: 0.0,
    asOfDate: '2026-05-15',
    status: 'unknown',
  },
]

export const SYNTHETIC_SUMMARY = {
  totalValue: 100380.75,
  dailyChange: 0.0041,
  driftPercent: 0.012,
  asOfDate: '2026-05-15',
  fixtureVersion: 'm05a-synthetic-v1',
} as const
