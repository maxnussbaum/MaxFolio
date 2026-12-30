# Policy design

No executable investment policy ships in 0.1.0. No customer custody, money movement or discretionary live decision is authorized.

## Canonical passive baseline

The canonical reference strategy and permanent baseline benchmark is a generic, configurable three-fund passive portfolio (broad US equity, international equity, broad fixed income) running in a default hidden 100% single sleeve. Keep all personal tickers, allocations and employer policies outside this public repository. All active, risk-based, systematic and volatility strategies are evaluated against this passive baseline under identical cash flows and cost assumptions.

## Sleeves, risk budgets and approval precedence

- Capital allocation and risk allocation are separate controls. A sleeve allocated 5% of portfolio capital cannot implicitly consume unbounded portfolio risk, expected shortfall or borrowing capacity.
- Strategies never submit broker orders directly; all proposed decisions—including explicit **do-nothing** decisions—flow through the centralized 17-stage pipeline where the portfolio risk engine retains ultimate veto authority.
- **Deterministic conflict-resolution precedence** (highest to lowest):
  1. Legal, regulatory and employer compliance / preclearance rules
  2. Explicit execution environment, capability and account permissions (fail-closed)
  3. Global emergency stops and per-strategy emergency suspension
  4. Hard portfolio and sleeve risk, leverage and margin limits
  5. Explicit user withdrawal instructions and protected cash reservations
  6. Protected / unmanaged holdings and verified lot-basis constraints
  7. Cross-account and cross-strategy wash-sale restrictions
  8. Mandatory portfolio policy constraints (cash-only deposit rules, no implicit borrowing)
  9. Discretionary strategy objectives (tax, drift, turnover, transaction cost, target weights)
- Unresolved conflicts produce a recorded refusal rather than relaxing hard limits. Define deterministic allocation policies before execution for opposing buy/sell intentions, overlapping instrument requests, cash/margin contention, netted partial fills, disabled sleeves holding positions, model replacement with open orders and external manual trades.

## Strategy families, instruments and dynamic allocation

- Clearly separate ETF-compatible strategies from strategies requiring options, futures, short selling or leverage. Advanced volatility and derivatives strategies remain strictly research-only until capability, risk-model and compliance gates pass. Never assume an ETF wrapper confers compliance, suitability, liquidity or risk equivalence.
- Never replace a specific-lot instruction with FIFO. Preserve submitted instructions and final broker evidence independently.
- Future harvest candidates require independent identity review, timely household records and cross-strategy coordination; economic similarity cannot confer tax eligibility.
- Inter-strategy capital allocation supports static, rules-based and opt-in dynamic optimization (off by default). Dynamic allocation must enforce bounds, turnover limits, minimum evaluation windows, uncertainty penalties and explicit promotion controls to prevent naive chasing of recent winners.
- AI proposals are isolated, declarative and research-only. Funding forecasts cannot authorize present trades. Critical stops survive application restarts.

## 7-Dimension Capability & Compliance Gate (`M28a`, ADR 014)

All strategy capability declarations are evaluated deterministically and fail-closed inside `crates/engine/src/capability_gate.rs` (`evaluate_capability_gate`) and exposed via `POST /api/v1/capabilities/check` across seven explicit dimensions plus ETF wrapper verification:

1. **Broker** (`broker_missing_version`, `broker_missing_instrument`, `broker_missing_feature`)
2. **Account permissions** (`account_read_only`, `account_missing_instrument`, `account_missing_feature`, `account_permission_revoked`)
3. **User config** (`user_missing_instrument`, `user_missing_feature`, `user_derivatives_disabled`, `user_leverage_or_shorting_disabled`)
4. **Employer compliance** (`compliance_policy_missing`, `compliance_policy_inactive`, `compliance_symbol_blocked`, `compliance_instrument_blocked`, `compliance_preclearance_missing`, `compliance_attestation_stale`, `compliance_attestation_unverified`)
5. **Market data** (`market_data_missing`)
6. **Risk model** (`risk_model_missing`)
7. **Execution environment** (`environment_mode_disallowed`, `strategy_mode_disallowed`, `derivatives_non_research_forbidden`, `short_or_leverage_live_forbidden`)
8. **ETF wrapper verification** (`etf_wrapper_profile_missing`, `etf_wrapper_compliance_unverified`, `etf_wrapper_suitability_unverified`, `etf_wrapper_liquidity_unverified`, `etf_wrapper_risk_equivalence_unverified`, `etf_wrapper_restricted_trait`)

Synthetic public rule-pack templates live in `config/compliance/synthetic_compliance_policy_v1.toml`. Private personal and employer compliance rule packs MUST live outside Git and are loaded fail-closed via `MAXFOLIO_COMPLIANCE_POLICY_PATH`. Every evaluation persists its manifest version, compliance policy version/hash, and refusal codes in `capability_gate_evaluations`, and decisions record optional gate reproducibility metadata on `decision_envelopes`.
