export type ExecutionMode =
  | "disabled"
  | "backtest"
  | "replay"
  | "research"
  | "local_simulation"
  | "broker_paper"
  | "live_shadow"
  | "recommendation_only"
  | "approval_live"
  | "automated_live";

export const EXECUTION_MODES: readonly ExecutionMode[] = [
  "disabled",
  "backtest",
  "replay",
  "research",
  "local_simulation",
  "broker_paper",
  "live_shadow",
  "recommendation_only",
  "approval_live",
  "automated_live",
] as const;

export type InstrumentClass =
  | "etf"
  | "equity"
  | "cash_equivalent"
  | "fixed_income"
  | "mutual_fund"
  | "option"
  | "future"
  | "other_approved";

export type DoNothingReason =
  | "within_drift_band"
  | "insufficient_cash"
  | "emergency_shutdown"
  | "capability_blocked"
  | "schedule_inactive"
  | "approval_required"
  | "no_actionable_signal"
  | "explicit_hold";

export type RulePackKind =
  | "tax_jurisdiction"
  | "compliance_policy"
  | "strategy_template"
  | "provider_capabilities"
  | "stress_scenario"
  | "planning_preset";

export interface ContentHashCheck {
  valid: boolean;
  reason?: string;
}

const SHA256_HEX_RE = /^[0-9a-f]{64}$/;
const DOMAIN_ID_RE = /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/;

export function isValidContentHash(value: string): boolean {
  return SHA256_HEX_RE.test(value);
}

export function isValidDomainId(value: string): boolean {
  return DOMAIN_ID_RE.test(value);
}

export function isExecutionMode(value: string): value is ExecutionMode {
  return (EXECUTION_MODES as readonly string[]).includes(value);
}

export function isNonLiveMode(mode: ExecutionMode): boolean {
  return (
    mode === "disabled" ||
    mode === "backtest" ||
    mode === "replay" ||
    mode === "research" ||
    mode === "local_simulation" ||
    mode === "broker_paper" ||
    mode === "live_shadow"
  );
}

export interface DecisionEnvelopeSummary {
  decision_id: string;
  execution_mode: ExecutionMode;
  portfolio_id: string;
  sleeve_id: string;
  instance_id: string;
  strategy_id: string;
  input_snapshot_id: string;
  input_snapshot_hash: string;
  strategy_dsl_hash: string;
  content_hash: string;
  decision:
    | { kind: "do_nothing"; reason_code: DoNothingReason; explanation: string }
    | {
        kind: "proposed_rebalance";
        targets: Array<{
          symbol: string;
          target_weight: { value: string; scale: number };
        }>;
        max_turnover_bps: number;
      };
}

export function validateDecisionEnvelopeSummary(
  value: unknown,
): { ok: true; data: DecisionEnvelopeSummary } | { ok: false; error: string } {
  if (typeof value !== "object" || value === null) {
    return { ok: false, error: "decision envelope must be an object" };
  }
  const obj = value as Record<string, unknown>;
  const idFields = [
    "decision_id",
    "portfolio_id",
    "sleeve_id",
    "instance_id",
    "strategy_id",
    "input_snapshot_id",
  ] as const;
  for (const field of idFields) {
    const v = obj[field];
    if (typeof v !== "string" || !isValidDomainId(v)) {
      return { ok: false, error: `invalid ${field}` };
    }
  }
  const hashFields = [
    "input_snapshot_hash",
    "strategy_dsl_hash",
    "content_hash",
  ] as const;
  for (const field of hashFields) {
    const v = obj[field];
    if (typeof v !== "string" || !isValidContentHash(v)) {
      return { ok: false, error: `invalid ${field}` };
    }
  }
  if (typeof obj.schema_version !== "string" || obj.schema_version !== "1.0.0") {
    return { ok: false, error: "unsupported schema_version" };
  }
  if (typeof obj.execution_mode !== "string" || !isExecutionMode(obj.execution_mode)) {
    return { ok: false, error: "invalid execution_mode" };
  }
  const decision = obj.decision;
  if (typeof decision !== "object" || decision === null) {
    return { ok: false, error: "decision payload must be an object" };
  }
  const dObj = decision as Record<string, unknown>;
  const DO_NOTHING_REASONS: readonly string[] = [
    "within_drift_band",
    "insufficient_cash",
    "emergency_shutdown",
    "capability_blocked",
    "schedule_inactive",
    "approval_required",
    "no_actionable_signal",
    "explicit_hold",
  ];
  if (dObj.kind === "do_nothing") {
    if (
      typeof dObj.reason_code !== "string" ||
      !DO_NOTHING_REASONS.includes(dObj.reason_code)
    ) {
      return { ok: false, error: "invalid do_nothing reason_code" };
    }
    if (typeof dObj.explanation !== "string" || dObj.explanation.trim().length === 0) {
      return { ok: false, error: "do_nothing explanation must be non-empty" };
    }
  } else if (dObj.kind === "proposed_rebalance") {
    if (!Array.isArray(dObj.targets) || dObj.targets.length === 0) {
      return { ok: false, error: "proposed_rebalance requires non-empty targets" };
    }
    if (
      typeof dObj.max_turnover_bps !== "number" ||
      !Number.isInteger(dObj.max_turnover_bps) ||
      dObj.max_turnover_bps < 0 ||
      dObj.max_turnover_bps > 20_000
    ) {
      return { ok: false, error: "invalid max_turnover_bps" };
    }
    const seen = new Set<string>();
    for (const item of dObj.targets) {
      if (typeof item !== "object" || item === null) {
        return { ok: false, error: "target must be an object" };
      }
      const t = item as Record<string, unknown>;
      if (typeof t.symbol !== "string" || t.symbol.trim().length === 0) {
        return { ok: false, error: "target symbol must be non-empty" };
      }
      if (seen.has(t.symbol.trim())) {
        return { ok: false, error: `duplicate target symbol: ${t.symbol}` };
      }
      seen.add(t.symbol.trim());
      if (typeof t.target_weight !== "object" || t.target_weight === null) {
        return { ok: false, error: "target_weight must be an object" };
      }
      const w = t.target_weight as Record<string, unknown>;
      if (
        typeof w.value !== "string" ||
        w.value.trim().length === 0 ||
        typeof w.scale !== "number" ||
        !Number.isInteger(w.scale) ||
        w.scale < 0 ||
        w.scale > 12
      ) {
        return { ok: false, error: "invalid target_weight" };
      }
    }
  } else {
    return { ok: false, error: "unknown decision kind" };
  }
  return { ok: true, data: obj as unknown as DecisionEnvelopeSummary };
}
