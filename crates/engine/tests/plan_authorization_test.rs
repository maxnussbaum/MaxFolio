//! TDD integration & property tests for M10a immutable plan authorization.

use std::collections::BTreeSet;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CalendarDayEntry, CapabilityDeclaration, CurrencyCode, DayStatus, EnvironmentCapabilities,
    ExecutionMode, InstrumentClass, InstrumentId, LedgerAccountId, MarketDataCapability,
    RiskModelKind, SessionKind, SessionWindow, SleeveId, Timestamp,
};
use maxfolio_engine::{
    ApprovalKind, AuthorizationPolicy, AuthorizationPrecedence, BalanceBuckets,
    CapabilityGateRequest, ComplianceAttestation, CompliancePolicyInput, ExchangeSessionInput,
    NettedExternalOrder, OrderSide, PlanApproval, PlanAuthorizationRequest,
    PlanOrderQuoteFreshness, PredictedCost, SleeveContribution, compute_authorization_policy_hash,
    evaluate_plan_authorization, verify_plan_approval,
};
use proptest::prelude::*;
use rust_decimal::Decimal;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn ts(raw: &str) -> Result<Timestamp, Box<dyn std::error::Error>> {
    Ok(Timestamp::parse_rfc3339(raw)?)
}

fn dec(raw: &str) -> Result<Decimal, Box<dyn std::error::Error>> {
    Ok(raw.parse()?)
}

fn base_policy() -> Result<AuthorizationPolicy, Box<dyn std::error::Error>> {
    Ok(AuthorizationPolicy {
        policy_version: "auth_v1".to_string(),
        cash_only_mode: true,
        protected_symbols: BTreeSet::new(),
        protected_instrument_ids: BTreeSet::new(),
        max_price_age_s: 300,
        max_future_skew_s: 5,
        max_price_jump_bps: 200,
        max_order_notional: dec("25000.00")?,
        max_plan_turnover_notional: dec("50000.00")?,
        max_order_count: 10,
        require_open_exchange_session: true,
        allow_early_close_session: true,
        early_close_cutoff_buffer_s: 900,
        require_preclearance: true,
        require_explicit_live_approval: true,
    })
}

fn sample_order() -> Result<NettedExternalOrder, Box<dyn std::error::Error>> {
    let acct = LedgerAccountId::parse("acct-sim-1")?;
    let inst = InstrumentId::parse("inst-vti")?;
    let sleeve = SleeveId::parse("sleeve-core")?;
    let ccy = CurrencyCode::parse("USD")?;
    Ok(NettedExternalOrder {
        environment: LedgerEnvironment::Simulated,
        account_id: acct,
        instrument_id: inst,
        symbol: "VTI".to_string(),
        currency: ccy,
        side: OrderSide::Buy,
        quantity: dec("10")?,
        reference_price: dec("250.00")?,
        estimated_cost: PredictedCost {
            model_version: "cost_v1".to_string(),
            side: OrderSide::Buy,
            expected_notional: dec("2500.00")?,
            spread_cost: dec("0.50")?,
            impact_cost: dec("0.25")?,
            fee_cost: dec("0.50")?,
            total_cost: dec("1.25")?,
            expected_fill_price: dec("250.125")?,
        },
        contributing_sleeves: vec![SleeveContribution {
            sleeve_id: sleeve,
            decision_id: maxfolio_domain::DecisionId::parse("dec-1")?,
            quantity: dec("10")?,
        }],
    })
}

fn sample_session(status: DayStatus) -> Result<ExchangeSessionInput, Box<dyn std::error::Error>> {
    let close = if status == DayStatus::EarlyClose {
        ts("2026-01-15T18:00:00Z")?
    } else {
        ts("2026-01-15T21:00:00Z")?
    };
    let sessions = if matches!(
        status,
        DayStatus::Holiday | DayStatus::Weekend | DayStatus::ExceptionalClosure
    ) {
        Vec::new()
    } else {
        vec![SessionWindow {
            kind: SessionKind::Regular,
            open_utc: ts("2026-01-15T14:30:00Z")?,
            close_utc: close,
        }]
    };
    Ok(ExchangeSessionInput {
        trading_date: "2026-01-15".to_string(),
        day_entry: CalendarDayEntry {
            status,
            sessions,
            settlement_cutoff_utc: None,
            reason: None,
        },
        session_kind: SessionKind::Regular,
    })
}

fn sample_capability_request(
    preclearance_granted: bool,
) -> Result<CapabilityGateRequest, Box<dyn std::error::Error>> {
    let mut insts = BTreeSet::new();
    insts.insert(InstrumentClass::Etf);
    let data_caps = data_caps_set();
    let risk_models = risk_models_set();
    let mut modes = BTreeSet::new();
    modes.insert(ExecutionMode::LocalSimulation);
    modes.insert(ExecutionMode::ApprovalLive);

    let env_caps = EnvironmentCapabilities {
        instruments: insts.clone(),
        execution_features: BTreeSet::new(),
        market_data: data_caps.clone(),
        risk_models: risk_models.clone(),
        allowed_execution_modes: modes.clone(),
    };
    Ok(CapabilityGateRequest {
        manifest_version: "cap_v1".to_string(),
        required: CapabilityDeclaration {
            required_instruments: insts,
            required_market_data: data_caps,
            required_execution_features: BTreeSet::new(),
            required_risk_models: risk_models,
            allowed_execution_modes: modes.clone(),
        },
        target_symbols: vec!["VTI".to_string()],
        etf_wrappers: Vec::new(),
        broker: env_caps.clone(),
        broker_template_version: Some("sim_v1".to_string()),
        account_permissions: env_caps.clone(),
        account_read_only: false,
        revoked_instruments: BTreeSet::new(),
        revoked_execution_features: BTreeSet::new(),
        user_config: env_caps,
        user_allows_derivatives: false,
        user_allows_leverage_or_shorting: false,
        compliance_policy: Some(CompliancePolicyInput {
            policy_version: "comp_v1".to_string(),
            policy_hash: Some("sha256:comp1".to_string()),
            blocked_symbols: BTreeSet::new(),
            blocked_instrument_classes: BTreeSet::new(),
            restricted_wrapper_traits: BTreeSet::new(),
            preclearance_required: true,
            attestation_max_age_s: Some(3600),
            require_verified_etf_wrappers: false,
        }),
        compliance_attestation: Some(ComplianceAttestation {
            policy_version: "comp_v1".to_string(),
            policy_hash: Some("sha256:comp1".to_string()),
            age_s: Some(60),
            preclearance_granted,
            effective_active: true,
        }),
        market_data: data_caps_set(),
        risk_models: risk_models_set(),
        execution_mode: ExecutionMode::LocalSimulation,
        environment_allowed_modes: modes,
        is_mutating: true,
    })
}

fn data_caps_set() -> BTreeSet<MarketDataCapability> {
    let mut s = BTreeSet::new();
    s.insert(MarketDataCapability::EndOfDayPrices);
    s
}

fn risk_models_set() -> BTreeSet<RiskModelKind> {
    let mut s = BTreeSet::new();
    s.insert(RiskModelKind::BasicExposure);
    s
}

fn base_request() -> Result<PlanAuthorizationRequest, Box<dyn std::error::Error>> {
    let policy = base_policy()?;
    let policy_hash = compute_authorization_policy_hash(&policy)?;
    let acct = LedgerAccountId::parse("acct-sim-1")?;
    let order = sample_order()?;
    let inst = order.instrument_id.clone();
    Ok(PlanAuthorizationRequest {
        authorization_id: "auth-1".to_string(),
        consolidation_id: "cons-1".to_string(),
        plan_hash: "sha256:plan-1".to_string(),
        environment: LedgerEnvironment::Simulated,
        execution_mode: ExecutionMode::LocalSimulation,
        account_id: acct.clone(),
        evaluated_at: ts("2026-01-15T15:05:00Z")?,
        orders: vec![order],
        selected_candidate_is_do_nothing: false,
        approval: Some(PlanApproval {
            approval_id: "apr-1".to_string(),
            plan_hash: "sha256:plan-1".to_string(),
            policy_version: policy.policy_version.clone(),
            policy_hash,
            environment: LedgerEnvironment::Simulated,
            account_id: acct,
            approved_by: "operator".to_string(),
            approval_kind: ApprovalKind::ManualPlan,
            approved_at: ts("2026-01-15T15:00:00Z")?,
            expires_at: ts("2026-01-15T15:30:00Z")?,
        }),
        approval_revoked: false,
        policy,
        global_stop_active: false,
        environment_stop_active: false,
        balance_buckets: BalanceBuckets {
            settled_cash: dec("10000.00")?,
            open_order_reserved: Decimal::ZERO,
            margin_debt: Decimal::ZERO,
            cash_reserve: dec("500.00")?,
            native_currency: "USD".to_string(),
            base_currency: "USD".to_string(),
            native_amount: dec("10000.00")?,
            fx_rate_to_base: Some(Decimal::ONE),
            fx_as_of: Some("2026-01-15T15:04:00Z".to_string()),
        },
        quote_freshness: vec![PlanOrderQuoteFreshness {
            instrument_id: inst,
            quote_price: dec("250.00")?,
            quote_as_of: Some(ts("2026-01-15T15:04:00Z")?),
        }],
        exchange_session: Some(sample_session(DayStatus::Open)?),
        capability_gate_request: Some(sample_capability_request(true)?),
        preclearance_granted: true,
        risk_engine_veto: false,
        risk_engine_veto_reason: None,
    })
}

#[test]
fn authorized_plan_emits_deterministic_manual_export_manifest() -> TestResult {
    let req = base_request()?;
    let v1 = evaluate_plan_authorization(&req)?;
    let v2 = evaluate_plan_authorization(&req)?;

    assert!(v1.authorized);
    assert!(v1.refusal_codes.is_empty());
    assert!(v1.refusals.is_empty());
    assert_eq!(v1.spendable_cash, Some(dec("9500.00")?));
    assert_eq!(v1.total_buy_notional, dec("2501.25")?);
    assert_eq!(v1.total_turnover_notional, dec("2500.00")?);

    let e1 = v1.manual_export.as_ref().ok_or("missing manual_export")?;
    let e2 = v2.manual_export.as_ref().ok_or("missing manual_export")?;
    assert_eq!(e1.export_hash, e2.export_hash);
    assert_eq!(e1.plan_hash, "sha256:plan-1");
    assert_eq!(e1.policy_hash, v1.policy_hash);
    assert!(e1.export_hash.starts_with("sha256:"));
    assert_eq!(e1.orders.len(), 1);
    Ok(())
}

#[test]
fn global_and_environment_stops_fail_closed_even_for_do_nothing() -> TestResult {
    let mut req = base_request()?;
    req.selected_candidate_is_do_nothing = true;
    req.orders.clear();
    req.quote_freshness.clear();
    let clean = evaluate_plan_authorization(&req)?;
    assert!(clean.authorized);

    req.global_stop_active = true;
    let stopped = evaluate_plan_authorization(&req)?;
    assert!(!stopped.authorized);
    assert!(stopped.manual_export.is_none());
    assert!(
        stopped
            .refusal_codes
            .contains(&"global_emergency_stop_active".to_string())
    );
    assert_eq!(
        stopped.refusals[0].precedence,
        AuthorizationPrecedence::EmergencyStop
    );
    Ok(())
}

#[test]
fn changed_policy_hash_or_revoked_approval_or_live_kind_rejected() -> TestResult {
    let mut req = base_request()?;
    if let Some(apr) = req.approval.as_mut() {
        apr.policy_hash = "sha256:stale-policy".to_string();
    }
    let v = evaluate_plan_authorization(&req)?;
    assert!(!v.authorized);
    assert!(
        v.refusal_codes
            .contains(&"approval_invalid_or_mismatch".to_string())
    );

    let mut rev_req = base_request()?;
    rev_req.approval_revoked = true;
    let vr = evaluate_plan_authorization(&rev_req)?;
    assert!(!vr.authorized);
    assert!(
        vr.refusal_codes
            .contains(&"approval_invalid_or_mismatch".to_string())
    );

    let mut live_req = base_request()?;
    live_req.environment = LedgerEnvironment::Live;
    live_req.execution_mode = ExecutionMode::ApprovalLive;
    if let Some(apr) = live_req.approval.as_mut() {
        apr.environment = LedgerEnvironment::Live;
        apr.approval_kind = ApprovalKind::PaperAuto;
    }
    if let Some(cap) = live_req.capability_gate_request.as_mut() {
        cap.execution_mode = ExecutionMode::ApprovalLive;
    }
    let vl = evaluate_plan_authorization(&live_req)?;
    assert!(!vl.authorized);
    assert!(
        vl.refusal_codes
            .contains(&"live_explicit_approval_required".to_string())
    );
    Ok(())
}

#[test]
fn verify_plan_approval_checks_policy_and_revocation() -> TestResult {
    let acct = LedgerAccountId::parse("acct-sim-1")?;
    let apr = PlanApproval {
        approval_id: "apr-1".to_string(),
        plan_hash: "sha256:p1".to_string(),
        policy_version: "auth_v1".to_string(),
        policy_hash: "sha256:pol1".to_string(),
        environment: LedgerEnvironment::Simulated,
        account_id: acct.clone(),
        approved_by: "operator".to_string(),
        approval_kind: ApprovalKind::ManualPlan,
        approved_at: ts("2026-01-15T15:00:00Z")?,
        expires_at: ts("2026-01-15T15:10:00Z")?,
    };
    let now = ts("2026-01-15T15:05:00Z")?;
    verify_plan_approval(
        &apr,
        "sha256:p1",
        "auth_v1",
        "sha256:pol1",
        LedgerEnvironment::Simulated,
        &acct,
        now,
        false,
    )?;
    assert!(
        verify_plan_approval(
            &apr,
            "sha256:p1",
            "auth_v1",
            "sha256:pol1",
            LedgerEnvironment::Simulated,
            &acct,
            now,
            true,
        )
        .is_err()
    );
    assert!(
        verify_plan_approval(
            &apr,
            "sha256:p1",
            "auth_v2",
            "sha256:pol1",
            LedgerEnvironment::Simulated,
            &acct,
            now,
            false,
        )
        .is_err()
    );
    Ok(())
}

#[test]
fn expired_missing_and_future_skewed_prices_fail_closed() -> TestResult {
    let mut expired = base_request()?;
    expired.quote_freshness[0].quote_as_of = Some(ts("2026-01-15T14:59:59Z")?); // 301s old > 300s
    let ve = evaluate_plan_authorization(&expired)?;
    assert!(!ve.authorized);
    assert!(ve.refusal_codes.contains(&"price_expired".to_string()));

    let mut missing = base_request()?;
    missing.quote_freshness.clear();
    let vm = evaluate_plan_authorization(&missing)?;
    assert!(!vm.authorized);
    assert!(vm.refusal_codes.contains(&"price_missing".to_string()));

    let mut future = base_request()?;
    future.quote_freshness[0].quote_as_of = Some(ts("2026-01-15T15:05:30Z")?); // 30s ahead > 5s
    let vf = evaluate_plan_authorization(&future)?;
    assert!(!vf.authorized);
    assert!(vf.refusal_codes.contains(&"price_future_skew".to_string()));
    Ok(())
}

#[test]
fn cash_only_protected_assets_preclearance_and_veto_fail_closed() -> TestResult {
    let mut cash_req = base_request()?;
    cash_req.balance_buckets.settled_cash = dec("2000.00")?;
    let vc = evaluate_plan_authorization(&cash_req)?;
    assert!(!vc.authorized);
    assert!(
        vc.refusal_codes
            .contains(&"cash_only_insufficient_funds".to_string())
    );

    let mut prot_req = base_request()?;
    prot_req.policy.protected_symbols.insert("VTI".to_string());
    let new_hash = compute_authorization_policy_hash(&prot_req.policy)?;
    if let Some(apr) = prot_req.approval.as_mut() {
        apr.policy_hash = new_hash;
    }
    let vp = evaluate_plan_authorization(&prot_req)?;
    assert!(!vp.authorized);
    assert!(
        vp.refusal_codes
            .contains(&"protected_asset_violation".to_string())
    );

    let mut prec_req = base_request()?;
    prec_req.preclearance_granted = false;
    let vpr = evaluate_plan_authorization(&prec_req)?;
    assert!(!vpr.authorized);
    assert!(
        vpr.refusal_codes
            .contains(&"preclearance_required".to_string())
    );

    let mut veto_req = base_request()?;
    veto_req.risk_engine_veto = true;
    veto_req.risk_engine_veto_reason = Some("ES limit breached".to_string());
    let vv = evaluate_plan_authorization(&veto_req)?;
    assert!(!vv.authorized);
    assert!(vv.refusal_codes.contains(&"risk_engine_veto".to_string()));
    Ok(())
}

#[test]
fn exchange_schedule_early_close_and_anomaly_limits_fail_closed() -> TestResult {
    let mut holiday = base_request()?;
    holiday.exchange_session = Some(sample_session(DayStatus::Holiday)?);
    let vh = evaluate_plan_authorization(&holiday)?;
    assert!(!vh.authorized);
    assert!(
        vh.refusal_codes
            .contains(&"exchange_session_closed".to_string())
    );

    // Early close at 18:00:00Z with 900s buffer -> cutoff at 17:45:00Z
    let mut early = base_request()?;
    early.exchange_session = Some(sample_session(DayStatus::EarlyClose)?);
    early.evaluated_at = ts("2026-01-15T17:50:00Z")?;
    early.quote_freshness[0].quote_as_of = Some(ts("2026-01-15T17:49:00Z")?);
    if let Some(apr) = early.approval.as_mut() {
        apr.expires_at = ts("2026-01-15T18:30:00Z")?;
    }
    let ve = evaluate_plan_authorization(&early)?;
    assert!(!ve.authorized);
    assert!(
        ve.refusal_codes
            .contains(&"early_close_cutoff_exceeded".to_string())
    );

    let mut jump = base_request()?;
    jump.quote_freshness[0].quote_price = dec("260.00")?; // 400 bps > 200 bps limit
    let vj = evaluate_plan_authorization(&jump)?;
    assert!(!vj.authorized);
    assert!(vj.refusal_codes.contains(&"price_jump_anomaly".to_string()));

    let mut notional = base_request()?;
    notional.policy.max_order_notional = dec("1000.00")?;
    let new_hash = compute_authorization_policy_hash(&notional.policy)?;
    if let Some(apr) = notional.approval.as_mut() {
        apr.policy_hash = new_hash;
    }
    let vn = evaluate_plan_authorization(&notional)?;
    assert!(!vn.authorized);
    assert!(
        vn.refusal_codes
            .contains(&"max_order_notional_exceeded".to_string())
    );
    Ok(())
}

proptest! {
    #[test]
    fn prop_monotonic_stop_and_revocation_never_authorize(
        global_stop in any::<bool>(),
        env_stop in any::<bool>(),
        revoked in any::<bool>(),
        preclearance in any::<bool>(),
    ) {
        let mut req = match base_request() {
            Ok(r) => r,
            Err(e) => return Err(TestCaseError::fail(format!("base_request failed: {e}"))),
        };
        req.global_stop_active = global_stop;
        req.environment_stop_active = env_stop;
        req.approval_revoked = revoked;
        req.preclearance_granted = preclearance;
        let verdict = match evaluate_plan_authorization(&req) {
            Ok(v) => v,
            Err(e) => return Err(TestCaseError::fail(format!("evaluate_plan_authorization failed: {e}"))),
        };
        if global_stop || env_stop || revoked || !preclearance {
            prop_assert!(!verdict.authorized);
            prop_assert!(verdict.manual_export.is_none());
        } else {
            prop_assert!(verdict.authorized);
            prop_assert!(verdict.manual_export.is_some());
        }
    }
}

#[test]
fn review_regressions_fail_closed() -> TestResult {
    // 1. Missing capability_gate_request with non-empty orders fails closed.
    let mut no_cap = base_request()?;
    no_cap.capability_gate_request = None;
    let v1 = evaluate_plan_authorization(&no_cap)?;
    assert!(!v1.authorized);
    assert!(
        v1.refusal_codes
            .contains(&"capability_gate_missing".to_string())
    );

    // 2. do_nothing marked true with non-empty orders fails closed.
    let mut dn_orders = base_request()?;
    dn_orders.selected_candidate_is_do_nothing = true;
    let v2 = evaluate_plan_authorization(&dn_orders)?;
    assert!(!v2.authorized);
    assert!(
        v2.refusal_codes
            .contains(&"do_nothing_contains_orders".to_string())
    );

    // 3. Duplicate quote_freshness entries fail closed (no last-write-wins).
    let mut dup_q = base_request()?;
    let dup = dup_q.quote_freshness[0].clone();
    dup_q.quote_freshness.push(dup);
    let v3 = evaluate_plan_authorization(&dup_q)?;
    assert!(!v3.authorized);
    assert!(
        v3.refusal_codes
            .contains(&"duplicate_quote_observation".to_string())
    );

    // 4. Negative estimated_cost.total_cost fails closed (cannot bypass cash-only).
    let mut neg_cost = base_request()?;
    neg_cost.orders[0].estimated_cost.total_cost = dec("-2000.00")?;
    neg_cost.balance_buckets.settled_cash = dec("1000.00")?;
    let v4 = evaluate_plan_authorization(&neg_cost)?;
    assert!(!v4.authorized);
    assert!(v4.refusal_codes.contains(&"invalid_order_cost".to_string()));

    // 5. Sub-second expiry: 300.9s old > 300s fails closed.
    let mut subsec = base_request()?;
    subsec.evaluated_at = ts("2026-01-15T15:05:00.900Z")?;
    subsec.quote_freshness[0].quote_as_of = Some(ts("2026-01-15T15:00:00.000Z")?);
    let v5 = evaluate_plan_authorization(&subsec)?;
    assert!(!v5.authorized);
    assert!(v5.refusal_codes.contains(&"price_expired".to_string()));

    // 6. Negative policy bounds fail closed.
    let mut bad_pol = base_policy()?;
    bad_pol.max_price_age_s = -1;
    assert!(compute_authorization_policy_hash(&bad_pol).is_err());
    Ok(())
}
