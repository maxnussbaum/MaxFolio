//! Integration and property tests for deterministic external reconciliation (`M03d`).

use std::collections::{BTreeMap, BTreeSet};

use maxfolio_accounting::{
    AccountingError, DecisionType, DiscrepancyKind, DiscrepancySeverity, DiscrepancyStatus,
    ExternalBrokerSnapshot, ExternalCashSnapshot, ExternalLotSnapshot, ExternalPositionSnapshot,
    ExternalTradeRecord, HistoryCompletenessFlag, ImpactScope, InternalCashState, InternalLotState,
    InternalPositionState, InternalVirtualCashState, InternalVirtualPositionState,
    LedgerEnvironment, PendingPlanRef, PositionDesignation, PositionDesignationKind,
    ReconciliationMode, ReconciliationPolicy, ReconciliationRequest, check_financial_invariants,
    evaluate_decision_freshness, evaluate_operation_block,
    kernels::{delta_within_tolerance_i128, is_fresh_i64, protected_shortfall_i128},
    reconcile_external_snapshot,
};
use maxfolio_domain::{
    CurrencyCode, DecisionId, FixedDecimal, InstrumentId, LedgerAccountId, SleeveId, Timestamp,
};
use proptest::prelude::*;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn ts(raw: &str) -> Result<Timestamp, Box<dyn std::error::Error>> {
    Ok(Timestamp::parse_rfc3339(raw)?)
}

fn usd() -> Result<CurrencyCode, AccountingError> {
    Ok(CurrencyCode::parse("USD")?)
}

fn dec(val: &str, scale: u8) -> Result<FixedDecimal, AccountingError> {
    Ok(FixedDecimal::parse(val, scale)?)
}

fn acct(raw: &str) -> Result<LedgerAccountId, AccountingError> {
    Ok(LedgerAccountId::parse(raw)?)
}

fn inst(raw: &str) -> Result<InstrumentId, AccountingError> {
    Ok(InstrumentId::parse(raw)?)
}

fn sleeve(raw: &str) -> Result<SleeveId, AccountingError> {
    Ok(SleeveId::parse(raw)?)
}

fn base_policy() -> Result<ReconciliationPolicy, AccountingError> {
    let mut freshness_limits = BTreeMap::new();
    freshness_limits.insert(DecisionType::OrderExecution, 60);
    freshness_limits.insert(DecisionType::Rebalance, 300);
    freshness_limits.insert(DecisionType::RiskReport, 900);
    freshness_limits.insert(DecisionType::Analytics, 3600);
    freshness_limits.insert(DecisionType::Research, 86400);
    ReconciliationPolicy::new("1", dec("0.01", 2)?, dec("0.0001", 4)?, freshness_limits)
}

fn clean_request(
    mode: ReconciliationMode,
) -> Result<ReconciliationRequest, Box<dyn std::error::Error>> {
    let account_id = acct("acct-main")?;
    let vti = inst("VTI")?;
    Ok(ReconciliationRequest {
        run_id: "run-001".to_owned(),
        environment: LedgerEnvironment::Simulated,
        mode,
        now: ts("2026-12-27T12:00:00Z")?,
        policy: base_policy()?,
        snapshot: ExternalBrokerSnapshot {
            source_id: "synth-broker".to_owned(),
            environment: LedgerEnvironment::Simulated,
            as_of_at: ts("2026-12-27T11:59:45Z")?,
            completeness_flag: HistoryCompletenessFlag::Complete,
            cash: vec![ExternalCashSnapshot {
                ledger_account_id: account_id.clone(),
                currency: usd()?,
                balance: dec("10000.00", 2)?,
            }],
            positions: vec![ExternalPositionSnapshot {
                ledger_account_id: account_id.clone(),
                instrument_id: vti.clone(),
                quantity: dec("100.0000", 4)?,
            }],
            lots: vec![ExternalLotSnapshot {
                ledger_account_id: account_id.clone(),
                instrument_id: vti.clone(),
                lot_id: "lot-1".to_owned(),
                quantity: dec("100.0000", 4)?,
                has_unknown_basis: false,
            }],
            trades: vec![],
            covered_scopes: BTreeSet::new(),
        },
        internal_cash: vec![InternalCashState {
            ledger_account_id: account_id.clone(),
            currency: usd()?,
            balance: dec("10000.00", 2)?,
            reserved: dec("1000.00", 2)?,
        }],
        internal_positions: vec![InternalPositionState {
            ledger_account_id: account_id.clone(),
            instrument_id: vti.clone(),
            quantity: dec("100.0000", 4)?,
            has_unknown_basis: false,
        }],
        internal_lots: vec![InternalLotState {
            ledger_account_id: account_id.clone(),
            instrument_id: vti.clone(),
            lot_id: "lot-1".to_owned(),
            quantity: dec("100.0000", 4)?,
            is_open: true,
            has_unknown_basis: false,
        }],
        virtual_cash: vec![InternalVirtualCashState {
            ledger_account_id: account_id.clone(),
            sleeve_id: sleeve("core")?,
            currency: usd()?,
            balance: dec("10000.00", 2)?,
            reserved: dec("1000.00", 2)?,
            approved_borrowing_limit: dec("0.00", 2)?,
        }],
        virtual_positions: vec![InternalVirtualPositionState {
            ledger_account_id: account_id,
            sleeve_id: sleeve("core")?,
            instrument_id: vti,
            quantity: dec("100.0000", 4)?,
        }],
        designations: vec![],
        known_external_trade_ids: BTreeSet::new(),
        pending_plans: vec![],
        existing_discrepancies: vec![],
        ledger_balanced: true,
    })
}

#[test]
fn clean_snapshot_across_all_modes_has_zero_discrepancies() -> TestResult {
    for mode in [
        ReconciliationMode::Incremental,
        ReconciliationMode::Daily,
        ReconciliationMode::Startup,
        ReconciliationMode::Pretrade,
    ] {
        let req = clean_request(mode)?;
        let res = reconcile_external_snapshot(&req)?;
        assert_eq!(res.mode, mode);
        assert_eq!(res.completeness_flag, HistoryCompletenessFlag::Complete);
        assert!(!res.analytics_stale);
        assert!(!res.blocks_all_execution);
        assert!(res.new_discrepancies.is_empty());
        assert!(res.plan_invalidations.is_empty());
        assert!(res.invariant_results.iter().all(|r| r.passed));
    }
    Ok(())
}

#[test]
fn environment_mismatch_fails_closed() -> TestResult {
    let mut req = clean_request(ReconciliationMode::Pretrade)?;
    req.snapshot.environment = LedgerEnvironment::Live;
    let err = reconcile_external_snapshot(&req)
        .err()
        .ok_or("expected environment mismatch error")?;
    assert!(err.to_string().contains("environment mismatch"));
    Ok(())
}

#[test]
fn unmanaged_position_drift_warns_without_blocking_unrelated_sleeves() -> TestResult {
    let mut req = clean_request(ReconciliationMode::Incremental)?;
    let legacy = inst("LEGACY")?;
    req.snapshot.positions.push(ExternalPositionSnapshot {
        ledger_account_id: acct("acct-main")?,
        instrument_id: legacy.clone(),
        quantity: dec("50.0000", 4)?,
    });
    req.internal_positions.push(InternalPositionState {
        ledger_account_id: acct("acct-main")?,
        instrument_id: legacy.clone(),
        quantity: dec("40.0000", 4)?,
        has_unknown_basis: false,
    });
    req.designations.push(PositionDesignation {
        environment: LedgerEnvironment::Simulated,
        ledger_account_id: acct("acct-main")?,
        instrument_id: legacy.clone(),
        lot_id: None,
        kind: PositionDesignationKind::Unmanaged,
        protected_quantity: None,
        reason: "outside sleeve management".to_owned(),
    });
    req.virtual_positions.push(InternalVirtualPositionState {
        ledger_account_id: acct("acct-main")?,
        sleeve_id: sleeve("unmanaged")?,
        instrument_id: legacy,
        quantity: dec("40.0000", 4)?,
    });

    let res = reconcile_external_snapshot(&req)?;
    assert_eq!(res.new_discrepancies.len(), 1);
    let disc = &res.new_discrepancies[0];
    assert_eq!(disc.kind, DiscrepancyKind::UnmanagedPositionDrift);
    assert_eq!(disc.severity, DiscrepancySeverity::Warning);
    assert!(!disc.blocks_operations);
    assert!(!res.blocks_all_execution);

    let gate = evaluate_operation_block(&res.new_discrepancies, "position:acct-main:VTI");
    assert!(!gate.blocked);
    Ok(())
}

#[test]
fn protected_position_shortfall_raises_critical_block() -> TestResult {
    let mut req = clean_request(ReconciliationMode::Pretrade)?;
    req.snapshot.positions[0].quantity = dec("95.0000", 4)?;
    req.designations.push(PositionDesignation {
        environment: LedgerEnvironment::Simulated,
        ledger_account_id: acct("acct-main")?,
        instrument_id: inst("VTI")?,
        lot_id: None,
        kind: PositionDesignationKind::Protected,
        protected_quantity: Some(dec("100.0000", 4)?),
        reason: "long-term core holding".to_owned(),
    });

    let res = reconcile_external_snapshot(&req)?;
    let prot = res
        .new_discrepancies
        .iter()
        .find(|d| d.kind == DiscrepancyKind::ProtectedPositionChanged)
        .ok_or("expected protected discrepancy")?;
    assert_eq!(prot.severity, DiscrepancySeverity::Critical);
    assert!(prot.blocks_operations);
    assert_eq!(prot.impact_scope, ImpactScope::Position);

    let gate = evaluate_operation_block(&res.new_discrepancies, "position:acct-main:VTI");
    assert!(gate.blocked);
    Ok(())
}

#[test]
fn manual_trade_invalidates_only_overlapping_pending_plans() -> TestResult {
    let mut req = clean_request(ReconciliationMode::Incremental)?;
    req.snapshot.trades.push(ExternalTradeRecord {
        external_trade_id: "manual-fill-1".to_owned(),
        ledger_account_id: acct("acct-main")?,
        instrument_id: inst("VTI")?,
        quantity_delta: dec("-10.0000", 4)?,
        executed_at: ts("2026-12-27T11:55:00Z")?,
    });
    let mut vti_set = BTreeSet::new();
    vti_set.insert(inst("VTI")?);
    let mut bnd_set = BTreeSet::new();
    bnd_set.insert(inst("BND")?);

    req.pending_plans = vec![
        PendingPlanRef {
            decision_id: DecisionId::parse("dec-vti")?,
            ledger_account_id: acct("acct-main")?,
            instrument_ids: vti_set,
            created_at: ts("2026-12-27T11:00:00Z")?,
        },
        PendingPlanRef {
            decision_id: DecisionId::parse("dec-bnd")?,
            ledger_account_id: acct("acct-main")?,
            instrument_ids: bnd_set,
            created_at: ts("2026-12-27T11:00:00Z")?,
        },
    ];

    let res = reconcile_external_snapshot(&req)?;
    assert_eq!(res.plan_invalidations.len(), 1);
    assert_eq!(res.plan_invalidations[0].decision_id.as_str(), "dec-vti");
    assert_eq!(
        res.plan_invalidations[0].external_trade_id.as_deref(),
        Some("manual-fill-1")
    );
    let disc = res
        .new_discrepancies
        .iter()
        .find(|d| d.kind == DiscrepancyKind::ManualTradeDetected)
        .ok_or("expected manual trade discrepancy")?;
    assert_eq!(disc.severity, DiscrepancySeverity::High);
    assert!(disc.blocks_operations);
    Ok(())
}

#[test]
fn verification_gated_resolution_requires_clean_covered_scope() -> TestResult {
    let mut req1 = clean_request(ReconciliationMode::Daily)?;
    req1.snapshot.cash[0].balance = dec("9500.00", 2)?;
    let res1 = reconcile_external_snapshot(&req1)?;
    assert_eq!(res1.new_discrepancies.len(), 1);
    let mut disc = res1.new_discrepancies[0].clone();
    assert_eq!(disc.kind, DiscrepancyKind::CashMismatch);
    assert!(disc.blocks_operations);

    disc.status = DiscrepancyStatus::EvidenceRecorded;
    assert!(evaluate_operation_block(std::slice::from_ref(&disc), "cash:acct-main:USD").blocked);
    disc.status = DiscrepancyStatus::Acknowledged;
    assert!(evaluate_operation_block(std::slice::from_ref(&disc), "cash:acct-main:USD").blocked);

    let mut req_uncovered = clean_request(ReconciliationMode::Incremental)?;
    req_uncovered.run_id = "run-002".to_owned();
    req_uncovered.snapshot.cash.clear();
    req_uncovered.existing_discrepancies = vec![disc.clone()];
    let res_uncovered = reconcile_external_snapshot(&req_uncovered)?;
    assert!(res_uncovered.resolved_discrepancy_ids.is_empty());
    assert_eq!(
        res_uncovered.still_open_discrepancy_ids,
        vec![disc.discrepancy_id.clone()]
    );

    let mut req_clean = clean_request(ReconciliationMode::Pretrade)?;
    req_clean.run_id = "run-003".to_owned();
    req_clean.existing_discrepancies = vec![disc.clone()];
    let res_clean = reconcile_external_snapshot(&req_clean)?;
    assert_eq!(
        res_clean.resolved_discrepancy_ids,
        vec![disc.discrepancy_id]
    );
    assert!(res_clean.still_open_discrepancy_ids.is_empty());
    Ok(())
}

#[test]
fn partial_and_missing_history_flags_mark_analytics_stale_and_block() -> TestResult {
    let mut req = clean_request(ReconciliationMode::Daily)?;
    req.snapshot.completeness_flag = HistoryCompletenessFlag::Partial;
    let res = reconcile_external_snapshot(&req)?;
    assert!(res.analytics_stale);
    assert!(
        res.new_discrepancies
            .iter()
            .any(|d| d.kind == DiscrepancyKind::IncompleteHistoryPartial)
    );

    let mut req_gap = clean_request(ReconciliationMode::Pretrade)?;
    req_gap.snapshot.completeness_flag = HistoryCompletenessFlag::MissingGap;
    let res_gap = reconcile_external_snapshot(&req_gap)?;
    assert!(res_gap.analytics_stale);
    assert!(res_gap.blocks_all_execution);
    assert!(res_gap.new_discrepancies.iter().any(|d| {
        d.kind == DiscrepancyKind::MissingHistoryGap && d.severity == DiscrepancySeverity::Critical
    }));
    Ok(())
}

#[test]
fn freshness_policy_enforces_per_decision_type_and_clock_skew() -> TestResult {
    let policy = base_policy()?;
    let now = ts("2026-12-27T12:00:00Z")?;

    let as_of_120s = ts("2026-12-27T11:58:00Z")?;
    assert!(
        !evaluate_decision_freshness(as_of_120s, now, &policy, DecisionType::OrderExecution)
            .is_fresh
    );
    assert!(
        evaluate_decision_freshness(as_of_120s, now, &policy, DecisionType::Rebalance).is_fresh
    );

    let future = ts("2026-12-27T12:05:00Z")?;
    assert!(!evaluate_decision_freshness(future, now, &policy, DecisionType::Analytics).is_fresh);
    Ok(())
}

#[test]
fn continuous_invariants_detect_virtual_mismatch_and_unapproved_borrowing() -> TestResult {
    let mut req = clean_request(ReconciliationMode::Daily)?;
    req.virtual_cash[0].balance = dec("10500.00", 2)?;
    let results = check_financial_invariants(&req);
    assert!(
        results
            .iter()
            .any(|r| r.invariant_name == "virtual_physical_cash_parity" && !r.passed)
    );

    let mut req_borrow = clean_request(ReconciliationMode::Daily)?;
    req_borrow.virtual_cash[0].balance = dec("-50.00", 2)?;
    let borrow_results = check_financial_invariants(&req_borrow);
    assert!(
        borrow_results
            .iter()
            .any(|r| r.invariant_name == "virtual_cash_no_unapproved_borrowing" && !r.passed)
    );
    Ok(())
}

#[test]
fn kernels_enforce_tolerance_shortfall_and_freshness_fail_closed() -> TestResult {
    assert!(delta_within_tolerance_i128(1000, 1001, 1)?);
    assert!(!delta_within_tolerance_i128(1000, 1002, 1)?);
    assert!(delta_within_tolerance_i128(1000, 1000, -1).is_err());

    assert_eq!(protected_shortfall_i128(95, 100)?, 5);
    assert_eq!(protected_shortfall_i128(105, 100)?, 0);
    assert!(protected_shortfall_i128(-1, 100).is_err());

    assert!(is_fresh_i64(100, 150, 60));
    assert!(!is_fresh_i64(100, 161, 60));
    assert!(!is_fresh_i64(200, 150, 60));
    assert!(!is_fresh_i64(100, 100, -1));
    Ok(())
}

#[test]
fn review_findings_regression_guards() -> TestResult {
    // HIGH-2: Account-scoped discrepancy with None account or acct-1 must not match unrelated/acct-10
    let mut req_gap = clean_request(ReconciliationMode::Daily)?;
    req_gap.snapshot.completeness_flag = HistoryCompletenessFlag::Partial;
    let res_gap = reconcile_external_snapshot(&req_gap)?;
    let partial_disc = res_gap
        .new_discrepancies
        .iter()
        .find(|d| d.kind == DiscrepancyKind::IncompleteHistoryPartial)
        .ok_or("expected partial discrepancy")?;
    assert!(
        !evaluate_operation_block(std::slice::from_ref(partial_disc), "position:acct-10:VTI")
            .blocked
    );
    assert!(
        evaluate_operation_block(std::slice::from_ref(partial_disc), &partial_disc.scope_key)
            .blocked
    );

    let mut acct_disc = partial_disc.clone();
    acct_disc.ledger_account_id = Some(acct("acct-1")?);
    assert!(
        !evaluate_operation_block(std::slice::from_ref(&acct_disc), "position:acct-10:VTI").blocked
    );
    assert!(
        evaluate_operation_block(std::slice::from_ref(&acct_disc), "position:acct-1:VTI").blocked
    );

    // MEDIUM-4: Different values with same row count produce distinct snapshot_hash and run_hash
    let req_a = clean_request(ReconciliationMode::Daily)?;
    let mut req_b = clean_request(ReconciliationMode::Daily)?;
    req_b.snapshot.cash[0].balance = dec("10000.01", 2)?;
    let res_a = reconcile_external_snapshot(&req_a)?;
    let res_b = reconcile_external_snapshot(&req_b)?;
    assert_ne!(res_a.snapshot_hash, res_b.snapshot_hash);
    assert_ne!(res_a.run_hash, res_b.run_hash);

    // LOW-5: ReconciliationPolicy rejects max_age_seconds == 0
    let mut limits = BTreeMap::new();
    limits.insert(DecisionType::OrderExecution, 0);
    assert!(ReconciliationPolicy::new("1", dec("0.01", 2)?, dec("0.0001", 4)?, limits).is_err());
    Ok(())
}

proptest! {
    #[test]
    fn prop_tolerance_kernel_is_symmetric(a in -1_000_000_i128..1_000_000, b in -1_000_000_i128..1_000_000, tol in 0_i128..10_000) {
        let ab = delta_within_tolerance_i128(a, b, tol).map_err(|e| TestCaseError::fail(e.to_string()))?;
        let ba = delta_within_tolerance_i128(b, a, tol).map_err(|e| TestCaseError::fail(e.to_string()))?;
        prop_assert_eq!(ab, ba);
    }

    #[test]
    fn prop_protected_shortfall_never_negative(curr in 0_i128..1_000_000, prot in 0_i128..1_000_000) {
        let sf = protected_shortfall_i128(curr, prot).map_err(|e| TestCaseError::fail(e.to_string()))?;
        prop_assert!(sf >= 0);
        if curr >= prot {
            prop_assert_eq!(sf, 0);
        } else {
            prop_assert_eq!(curr + sf, prot);
        }
    }
}
