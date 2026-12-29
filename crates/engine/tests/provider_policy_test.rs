use std::collections::BTreeSet;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_engine::provider_policy::{
    BalanceBuckets, ProviderDecisionType, ProviderOperation, ProviderPolicyRequest,
    RequestPriority, evaluate_provider_policy,
};
use rust_decimal::Decimal;

fn usd_buckets() -> BalanceBuckets {
    BalanceBuckets {
        settled_cash: Decimal::new(100000, 2),       // 1000.00
        open_order_reserved: Decimal::new(15000, 2), // 150.00
        margin_debt: Decimal::ZERO,
        cash_reserve: Decimal::new(20000, 2), // 200.00
        native_currency: "USD".to_string(),
        base_currency: "USD".to_string(),
        native_amount: Decimal::new(100000, 2),
        fx_rate_to_base: None,
        fx_as_of: None,
    }
}

fn base_req(operation: ProviderOperation) -> ProviderPolicyRequest {
    ProviderPolicyRequest {
        provider_id: "alpaca_paper_v1".to_string(),
        template_version: "1.0.0".to_string(),
        pinned_version: Some("1.0.0".to_string()),
        account_read_only: false,
        account_environment: LedgerEnvironment::Simulated,
        requested_environment: LedgerEnvironment::Simulated,
        operation,
        granted_operations: BTreeSet::from([
            ProviderOperation::ReadPositions,
            ProviderOperation::ReadLots,
            ProviderOperation::ReadBalances,
            ProviderOperation::SubmitOrder,
            ProviderOperation::CancelOrder,
            ProviderOperation::Liquidate,
        ]),
        revoked_operations: BTreeSet::new(),
        decision_type: ProviderDecisionType::Rebalance,
        lots_age_s: Some(30),
        max_age_s: 300,
        rate_limit_used: 10,
        rate_limit_max: 60,
        rate_limit_critical_reserve: 15,
        priority: RequestPriority::Normal,
        provider_outage: false,
        balance_buckets: Some(usd_buckets()),
    }
}

#[test]
fn valid_order_policy_is_allowed_and_computes_spendable_cash() {
    let verdict = evaluate_provider_policy(&base_req(ProviderOperation::SubmitOrder));
    assert!(
        verdict.allowed,
        "expected allowed, got {:?}",
        verdict.reasons
    );
    assert!(!verdict.stale_analytics);
    assert!(verdict.refusal_codes.is_empty());
    assert!(verdict.manual_fallback_guidance.is_none());
    assert_eq!(verdict.spendable_cash, Some(Decimal::new(65000, 2))); // 1000 - 150 - 200
}

#[test]
fn bank_transfers_and_deposits_and_withdrawals_are_always_refused() {
    for op in [
        ProviderOperation::BankTransfer,
        ProviderOperation::Deposit,
        ProviderOperation::Withdraw,
    ] {
        let mut req = base_req(op);
        // Even if someone erroneously grants them, policy must still refuse (Q131).
        req.granted_operations.insert(op);
        let verdict = evaluate_provider_policy(&req);
        assert!(!verdict.allowed);
        assert!(
            verdict
                .refusal_codes
                .contains(&"bank_transfer_forbidden".to_string()),
            "missing bank_transfer_forbidden for {op:?}: {:?}",
            verdict.refusal_codes
        );
        assert!(verdict.manual_fallback_guidance.is_some());
    }
}

#[test]
fn margin_borrow_is_refused_fail_closed() {
    let mut req = base_req(ProviderOperation::MarginBorrow);
    req.granted_operations
        .insert(ProviderOperation::MarginBorrow);
    let verdict = evaluate_provider_policy(&req);
    assert!(!verdict.allowed);
    assert!(
        verdict
            .refusal_codes
            .contains(&"implicit_borrowing_forbidden".to_string())
    );
    assert!(verdict.manual_fallback_guidance.is_some());
}

#[test]
fn missing_or_mismatched_adapter_pin_is_refused() {
    let mut missing = base_req(ProviderOperation::SubmitOrder);
    missing.pinned_version = None;
    let v_missing = evaluate_provider_policy(&missing);
    assert!(!v_missing.allowed);
    assert!(v_missing.refusal_codes.contains(&"pin_missing".to_string()));

    let mut mismatch = base_req(ProviderOperation::SubmitOrder);
    mismatch.pinned_version = Some("0.9.0".to_string());
    let v_mismatch = evaluate_provider_policy(&mismatch);
    assert!(!v_mismatch.allowed);
    assert!(
        v_mismatch
            .refusal_codes
            .contains(&"pin_version_mismatch".to_string())
    );
}

#[test]
fn revoked_operation_fails_closed() {
    let mut req = base_req(ProviderOperation::SubmitOrder);
    req.revoked_operations
        .insert(ProviderOperation::SubmitOrder);
    let verdict = evaluate_provider_policy(&req);
    assert!(!verdict.allowed);
    assert!(
        verdict
            .refusal_codes
            .contains(&"permission_revoked".to_string())
    );
    assert!(verdict.manual_fallback_guidance.is_some());
}

#[test]
fn readonly_account_and_cross_environment_are_refused() {
    let mut ro = base_req(ProviderOperation::Liquidate);
    ro.account_read_only = true;
    let v_ro = evaluate_provider_policy(&ro);
    assert!(!v_ro.allowed);
    assert!(
        v_ro.refusal_codes
            .contains(&"account_read_only".to_string())
    );

    let mut cross_env = base_req(ProviderOperation::SubmitOrder);
    cross_env.account_environment = LedgerEnvironment::Shadow;
    cross_env.requested_environment = LedgerEnvironment::Simulated;
    let v_env = evaluate_provider_policy(&cross_env);
    assert!(!v_env.allowed);
    assert!(
        v_env
            .refusal_codes
            .contains(&"environment_mismatch".to_string())
    );
}

#[test]
fn stale_lots_block_mutating_and_risk_decisions_but_allow_reporting_stale() {
    for decision in [
        ProviderDecisionType::Rebalance,
        ProviderDecisionType::TaxLotSelection,
        ProviderDecisionType::RiskCheck,
    ] {
        let mut req = base_req(ProviderOperation::ReadLots);
        req.decision_type = decision;
        req.lots_age_s = Some(600);
        req.max_age_s = 300;
        let v = evaluate_provider_policy(&req);
        assert!(!v.allowed, "{decision:?} should be refused when lots stale");
        assert!(v.stale_analytics);
        assert!(v.refusal_codes.contains(&"stale_lots".to_string()));
    }

    let mut rep = base_req(ProviderOperation::ReadPositions);
    rep.decision_type = ProviderDecisionType::Reporting;
    rep.lots_age_s = Some(600);
    rep.max_age_s = 300;
    let v_rep = evaluate_provider_policy(&rep);
    assert!(v_rep.allowed, "reporting should remain allowed while stale");
    assert!(v_rep.stale_analytics);
}

#[test]
fn outage_blocks_mutating_and_risk_but_allows_reporting_with_stale_flag() {
    let mut mut_req = base_req(ProviderOperation::SubmitOrder);
    mut_req.provider_outage = true;
    let v_mut = evaluate_provider_policy(&mut_req);
    assert!(!v_mut.allowed);
    assert!(v_mut.stale_analytics);
    assert!(v_mut.refusal_codes.contains(&"provider_outage".to_string()));

    let mut rep_req = base_req(ProviderOperation::ReadBalances);
    rep_req.decision_type = ProviderDecisionType::Reporting;
    rep_req.provider_outage = true;
    let v_rep = evaluate_provider_policy(&rep_req);
    assert!(v_rep.allowed);
    assert!(v_rep.stale_analytics);
}

#[test]
fn priority_aware_rate_limit_reserves_budget_for_critical_requests() {
    // 60 max, 15 reserve -> non-critical blocked when used >= 45
    let mut normal = base_req(ProviderOperation::ReadPositions);
    normal.rate_limit_used = 45;
    normal.priority = RequestPriority::Normal;
    let v_normal = evaluate_provider_policy(&normal);
    assert!(!v_normal.allowed);
    assert!(
        v_normal
            .refusal_codes
            .contains(&"rate_limit_reserve_exhausted".to_string())
    );

    // Critical allowed inside reserve window (used 45 < 60)
    let mut critical = base_req(ProviderOperation::CancelOrder);
    critical.rate_limit_used = 45;
    critical.priority = RequestPriority::Critical;
    let v_crit = evaluate_provider_policy(&critical);
    assert!(v_crit.allowed, "critical should use reserved capacity");

    // Critical blocked at hard cap (used 60 == 60)
    let mut capped = base_req(ProviderOperation::CancelOrder);
    capped.rate_limit_used = 60;
    capped.priority = RequestPriority::Critical;
    let v_cap = evaluate_provider_policy(&capped);
    assert!(!v_cap.allowed);
    assert!(
        v_cap
            .refusal_codes
            .contains(&"rate_limit_exhausted".to_string())
    );
}

#[test]
fn non_base_currency_without_fx_allows_reporting_stale_and_refuses_mutating() {
    let mut eur_no_fx = usd_buckets();
    eur_no_fx.native_currency = "EUR".to_string();
    eur_no_fx.fx_rate_to_base = None;
    eur_no_fx.fx_as_of = None;

    let mut order_req = base_req(ProviderOperation::SubmitOrder);
    order_req.balance_buckets = Some(eur_no_fx.clone());
    let v_order = evaluate_provider_policy(&order_req);
    assert!(!v_order.allowed);
    assert!(v_order.stale_analytics);
    assert!(
        v_order
            .refusal_codes
            .contains(&"missing_fx_metadata".to_string())
    );

    let mut rep_req = base_req(ProviderOperation::ReadBalances);
    rep_req.decision_type = ProviderDecisionType::Reporting;
    rep_req.balance_buckets = Some(eur_no_fx);
    let v_rep = evaluate_provider_policy(&rep_req);
    assert!(v_rep.allowed);
    assert!(v_rep.stale_analytics);
}

#[test]
fn negative_balance_reserves_or_debt_are_rejected() {
    let mut bad = usd_buckets();
    bad.cash_reserve = Decimal::new(-100, 2);
    let mut req = base_req(ProviderOperation::SubmitOrder);
    req.balance_buckets = Some(bad);
    let v = evaluate_provider_policy(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"invalid_balance_buckets".to_string())
    );
    assert!(v.spendable_cash.is_none());
}
