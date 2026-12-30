import * as React from 'react'
import { Alert, Badge, Button, Input } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import {
  type CandidateEvaluationDTO,
  type ConsolidationRequestDTO,
  type ConsolidationResultDTO,
  type ConsolidationRunSummaryDTO,
  useConsolidateIntentions,
  useListConsolidationRuns,
} from './generated/api'

function formatConsolidationError(err: unknown): string {
  if (err && typeof err === 'object' && 'response' in err) {
    const resp = (err as { response?: { data?: { detail?: unknown } } }).response
    if (resp?.data?.detail !== undefined) {
      return typeof resp.data.detail === 'string'
        ? resp.data.detail
        : JSON.stringify(resp.data.detail)
    }
  }
  if (err instanceof Error) return err.message
  return 'Consolidation request failed'
}

function buildSyntheticRequest(
  consolidationId: string,
  driftBandBps: number,
  maxVolBps: number,
  cashOnly: boolean,
): ConsolidationRequestDTO {
  return {
    consolidation_id: consolidationId,
    evaluation_day: 500,
    limits: {
      max_turnover_bps: 20000,
      max_single_weight_bps: 10000,
      max_portfolio_volatility_bps: maxVolBps,
      max_expected_shortfall_bps: 5000,
      drift_band_bps: driftBandBps,
      cash_only: cashOnly,
      allow_implicit_borrowing: false,
      wash_sale_window_days: 30,
      lot_method: { method: 'fifo' },
    },
    quotes: [
      {
        instrument_id: 'VTI_SYN',
        symbol: 'VTI_SYN',
        currency: 'USD',
        quote_price: '100',
        adv_quantity: '1000000',
        cost_model: {
          model_version: 'cost_v1',
          half_spread_bps: 2,
          impact_bps_per_pct_adv: 10,
          fixed_fee: '1.00',
        },
      },
      {
        instrument_id: 'BND_SYN',
        symbol: 'BND_SYN',
        currency: 'USD',
        quote_price: '100',
        adv_quantity: '1000000',
        cost_model: {
          model_version: 'cost_v1',
          half_spread_bps: 2,
          impact_bps_per_pct_adv: 10,
          fixed_fee: '1.00',
        },
      },
    ],
    risk_profiles: [
      {
        instrument_id: 'VTI_SYN',
        volatility_bps: 1600,
        tail_loss_bps_at_confidence: 3500,
      },
      {
        instrument_id: 'BND_SYN',
        volatility_bps: 500,
        tail_loss_bps_at_confidence: 900,
      },
    ],
    correlations: [
      {
        instrument_a: 'VTI_SYN',
        instrument_b: 'BND_SYN',
        correlation_bps: -1000,
      },
    ],
    sleeves: [
      {
        sleeve_id: 'sleeve_a',
        environment: 'simulated',
        account_id: 'acct_sim_1',
        decision_id: 'dec_a',
        currency: 'USD',
        unreserved_cash: '0',
        reserved_cash: '0',
        positions: { VTI_SYN: '0', BND_SYN: '10' },
        targets: [{ instrument_id: 'VTI_SYN', target_weight_bps: 10000 }],
        protected_instruments: [],
        tax_lots: [
          {
            lot_id: 'lot_a_bnd',
            sleeve_id: 'sleeve_a',
            instrument_id: 'BND_SYN',
            acquired_day: 0,
            quantity: '10',
            cost_basis_per_unit: '90',
            short_term_tax_rate_bps: 3000,
            long_term_tax_rate_bps: 1500,
            long_term_threshold_days: 365,
          },
        ],
        compliance_blocked: false,
        capability_allowed: true,
        emergency_stopped: false,
        is_withdrawal: false,
        recent_loss_sale_instruments: {},
        recent_buy_instruments: {},
      },
      {
        sleeve_id: 'sleeve_b',
        environment: 'simulated',
        account_id: 'acct_sim_1',
        decision_id: 'dec_b',
        currency: 'USD',
        unreserved_cash: '0',
        reserved_cash: '0',
        positions: { VTI_SYN: '10', BND_SYN: '0' },
        targets: [{ instrument_id: 'BND_SYN', target_weight_bps: 10000 }],
        protected_instruments: [],
        tax_lots: [
          {
            lot_id: 'lot_b_vti',
            sleeve_id: 'sleeve_b',
            instrument_id: 'VTI_SYN',
            acquired_day: 0,
            quantity: '10',
            cost_basis_per_unit: '80',
            short_term_tax_rate_bps: 3000,
            long_term_tax_rate_bps: 1500,
            long_term_threshold_days: 365,
          },
        ],
        compliance_blocked: false,
        capability_allowed: true,
        emergency_stopped: false,
        is_withdrawal: false,
        recent_loss_sale_instruments: {},
        recent_buy_instruments: {},
      },
    ],
    persist: true,
  }
}

export function IntentConsolidationSection() {
  const runsQuery = useListConsolidationRuns({ limit: 10 }, { query: { retry: 1 } })
  const consolidateMutation = useConsolidateIntentions()

  const [consolidationId, setConsolidationId] = React.useState<string>('cons_demo_1')
  const [driftBandBps, setDriftBandBps] = React.useState<string>('100')
  const [maxVolBps, setMaxVolBps] = React.useState<string>('2500')
  const [cashOnly, setCashOnly] = React.useState<boolean>(false)
  const [result, setResult] = React.useState<ConsolidationResultDTO | null>(null)
  const [error, setError] = React.useState<string | null>(null)

  const runs = React.useMemo<ConsolidationRunSummaryDTO[]>(() => {
    const raw = runsQuery.data?.data
    return Array.isArray(raw) ? raw : []
  }, [runsQuery.data])

  const allCandidates = React.useMemo<CandidateEvaluationDTO[]>(() => {
    if (!result) return []
    return [result.selected, ...result.rejected_candidates]
  }, [result])

  const handleConsolidate = React.useCallback(async () => {
    setError(null)
    const id = consolidationId.trim() || 'cons_demo_1'
    const parsedDrift = Number.parseInt(driftBandBps, 10)
    const drift = Math.max(0, Math.min(10000, Number.isNaN(parsedDrift) ? 0 : parsedDrift))
    const parsedVol = Number.parseInt(maxVolBps, 10)
    const vol = Math.max(0, Math.min(100000, Number.isNaN(parsedVol) ? 2500 : parsedVol))
    try {
      const res = await consolidateMutation.mutateAsync({
        data: buildSyntheticRequest(id, drift, vol, cashOnly),
      })
      if (res.status === 200 && res.data) {
        setResult(res.data)
        await runsQuery.refetch()
      } else {
        setError('Consolidation failed to return a valid result')
      }
    } catch (err) {
      setError(formatConsolidationError(err))
    }
  }, [cashOnly, consolidateMutation, consolidationId, driftBandBps, maxVolBps, runsQuery])

  return (
    <WidgetCard title="Intention Consolidation & Netting">
      <div className="flex flex-col gap-4">
        <p className="text-xs text-muted">
          Synthetic two-sleeve opposing-order sandbox (M09b — read-only planning)
        </p>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Consolidation ID</span>
            <Input
              aria-label="Consolidation ID"
              value={consolidationId}
              onChange={(e) => setConsolidationId(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Drift band (bps)</span>
            <Input
              aria-label="Drift band (bps)"
              value={driftBandBps}
              onChange={(e) => setDriftBandBps(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            <span>Max volatility (bps)</span>
            <Input
              aria-label="Max volatility (bps)"
              value={maxVolBps}
              onChange={(e) => setMaxVolBps(e.target.value)}
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-xs text-muted">
            <input
              type="checkbox"
              checked={cashOnly}
              onChange={(e) => setCashOnly(e.target.checked)}
            />
            <span>Cash-only policy (no sales)</span>
          </label>
          <Button
            type="button"
            onClick={handleConsolidate}
            disabled={consolidateMutation.isPending}
          >
            {consolidateMutation.isPending ? 'Consolidating…' : 'Consolidate intentions'}
          </Button>
        </div>

        {error ? <Alert variant="danger">{error}</Alert> : null}

        {result ? (
          <div className="flex flex-col gap-4 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="accent">Selected: {result.selected_candidate}</Badge>
              <Badge variant="neutral">Plan hash: {result.plan_hash.slice(0, 12)}</Badge>
              <Badge variant="neutral">
                Internal transfers: {result.selected.internal_transfer_count}
              </Badge>
              <Badge variant="neutral">
                External orders: {result.selected.net_external_order_count}
              </Badge>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left">
                <thead>
                  <tr className="border-b border-border text-muted">
                    <th className="py-1.5 pr-3">Candidate</th>
                    <th className="py-1.5 pr-3">Status</th>
                    <th className="py-1.5 pr-3">Trade Cost</th>
                    <th className="py-1.5 pr-3">Tax Est.</th>
                    <th className="py-1.5 pr-3">After-Cost Total</th>
                    <th className="py-1.5 pr-3">Vol / ES (bps)</th>
                    <th className="py-1.5">Reasons</th>
                  </tr>
                </thead>
                <tbody>
                  {allCandidates.map((cand) => {
                    const isWinner = cand.candidate_kind === result.selected_candidate
                    return (
                      <tr key={cand.candidate_kind} className="border-b border-border/50">
                        <td className="py-1.5 pr-3 font-medium">{cand.candidate_kind}</td>
                        <td className="py-1.5 pr-3">
                          {isWinner ? (
                            <Badge variant="accent">selected</Badge>
                          ) : cand.is_feasible ? (
                            <Badge variant="neutral">feasible</Badge>
                          ) : (
                            <Badge variant="danger">rejected</Badge>
                          )}
                        </td>
                        <td className="py-1.5 pr-3">{cand.estimated_trading_cost}</td>
                        <td className="py-1.5 pr-3">{cand.estimated_tax_cost}</td>
                        <td className="py-1.5 pr-3">{cand.estimated_total_after_cost}</td>
                        <td className="py-1.5 pr-3">
                          {cand.risk.portfolio_volatility_bps} / {cand.risk.expected_shortfall_bps}
                        </td>
                        <td className="py-1.5 text-muted">
                          {cand.rejection_reasons.length > 0
                            ? cand.rejection_reasons.map((r) => r.code).join(', ')
                            : 'winner'}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            {result.selected.internal_transfers.length > 0 ? (
              <div className="flex flex-col gap-1">
                <span className="font-medium">Virtual internal transfers</span>
                {result.selected.internal_transfers.map((t, idx) => (
                  <div
                    key={`${t.from_sleeve_id}-${t.to_sleeve_id}-${t.instrument_id}-${idx}`}
                    className="rounded border border-border px-2 py-1"
                  >
                    {t.from_sleeve_id} → {t.to_sleeve_id}: {t.quantity} {t.instrument_id} (saved{' '}
                    {t.estimated_cost_saved})
                  </div>
                ))}
              </div>
            ) : null}

            {result.conflicts.length > 0 ? (
              <div className="flex flex-col gap-1">
                <span className="font-medium">Precedence & conflicts</span>
                {result.conflicts.map((c) => (
                  <div key={c.conflict_id} className="rounded border border-border px-2 py-1">
                    <span className="font-medium">[{c.precedence}]</span> {c.kind}: {c.explanation}
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}

        {runs.length > 0 ? (
          <div className="flex flex-col gap-1 text-xs">
            <span className="font-medium text-muted">Recent consolidation runs</span>
            {runs.map((r) => (
              <div
                key={r.consolidation_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-border px-2 py-1"
              >
                <span>
                  {r.consolidation_id} · {r.selected_candidate}
                </span>
                <span className="text-muted">{r.plan_hash.slice(0, 12)}</span>
              </div>
            ))}
          </div>
        ) : null}
      </div>
    </WidgetCard>
  )
}
