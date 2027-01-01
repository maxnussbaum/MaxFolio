//! Integration, boundary, failure-case, and `proptest` metamorphic tests for M09b
//! intention consolidation (`Q32`-`Q38`, `Q56`-`Q59`, `Q66`-`Q71`, `Q137`, `Q611`-`Q616`, `Q621`).

use std::collections::{BTreeMap, BTreeSet};

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{CurrencyCode, DecisionId, InstrumentId, LedgerAccountId, SleeveId};
use maxfolio_engine::OrderSide;
use maxfolio_engine::cost_and_slice::CostModelConfig;
use maxfolio_engine::intent_consolidation::{
    AssetRiskProfile, CandidateEvaluation, CandidateKind, ConflictKind, ConsolidationLimits,
    ConsolidationRequest, ConsolidationResult, CorrelationEntry, LotMethod, MarketQuoteInput,
    PrecedenceLevel, SleeveIntentInput, SleeveTargetWeight, TaxLotInput, consolidate_intentions,
};
use proptest::prelude::*;
use rust_decimal::Decimal;

fn ok<T, E: std::fmt::Display>(res: Result<T, E>, ctx: &str) -> Result<T, String> {
    res.map_err(|e| format!("{ctx}: {e}"))
}

fn find_cand(
    res: &ConsolidationResult,
    kind: CandidateKind,
) -> Result<&CandidateEvaluation, String> {
    std::iter::once(&res.selected)
        .chain(res.rejected_candidates.iter())
        .find(|c| c.candidate_kind == kind)
        .ok_or_else(|| format!("candidate {kind:?} missing"))
}

fn dec(s: &str) -> Decimal {
    s.parse::<Decimal>().unwrap_or(Decimal::ZERO)
}

fn usd() -> Result<CurrencyCode, String> {
    ok(CurrencyCode::parse("USD"), "USD")
}

fn inst(s: &str) -> Result<InstrumentId, String> {
    ok(InstrumentId::parse(s), "instrument")
}

fn acct(s: &str) -> Result<LedgerAccountId, String> {
    ok(LedgerAccountId::parse(s), "account")
}

fn sleeve(s: &str) -> Result<SleeveId, String> {
    ok(SleeveId::parse(s), "sleeve")
}

fn decision(s: &str) -> Result<DecisionId, String> {
    ok(DecisionId::parse(s), "decision")
}

fn base_quotes() -> Result<Vec<MarketQuoteInput>, String> {
    Ok(vec![
        MarketQuoteInput {
            instrument_id: inst("VTI_SYN")?,
            symbol: "VTI_SYN".to_string(),
            currency: usd()?,
            quote_price: dec("100"),
            adv_quantity: dec("1000000"),
            cost_model: CostModelConfig {
                model_version: "cost_v1".to_string(),
                half_spread_bps: 2,
                impact_bps_per_pct_adv: 10,
                fixed_fee: dec("1.00"),
            },
        },
        MarketQuoteInput {
            instrument_id: inst("VXUS_SYN")?,
            symbol: "VXUS_SYN".to_string(),
            currency: usd()?,
            quote_price: dec("50"),
            adv_quantity: dec("1000000"),
            cost_model: CostModelConfig {
                model_version: "cost_v1".to_string(),
                half_spread_bps: 3,
                impact_bps_per_pct_adv: 10,
                fixed_fee: dec("1.00"),
            },
        },
        MarketQuoteInput {
            instrument_id: inst("BND_SYN")?,
            symbol: "BND_SYN".to_string(),
            currency: usd()?,
            quote_price: dec("100"),
            adv_quantity: dec("1000000"),
            cost_model: CostModelConfig {
                model_version: "cost_v1".to_string(),
                half_spread_bps: 2,
                impact_bps_per_pct_adv: 10,
                fixed_fee: dec("1.00"),
            },
        },
    ])
}

fn base_risk_profiles() -> Result<Vec<AssetRiskProfile>, String> {
    Ok(vec![
        AssetRiskProfile {
            instrument_id: inst("VTI_SYN")?,
            volatility_bps: 1600,
            tail_loss_bps_at_confidence: 3500,
        },
        AssetRiskProfile {
            instrument_id: inst("VXUS_SYN")?,
            volatility_bps: 1800,
            tail_loss_bps_at_confidence: 3800,
        },
        AssetRiskProfile {
            instrument_id: inst("BND_SYN")?,
            volatility_bps: 500,
            tail_loss_bps_at_confidence: 900,
        },
    ])
}

fn base_limits() -> ConsolidationLimits {
    ConsolidationLimits {
        max_turnover_bps: 20_000,
        max_single_weight_bps: 10_000,
        max_portfolio_volatility_bps: 2_500,
        max_expected_shortfall_bps: 5_000,
        drift_band_bps: 100,
        cash_only: false,
        allow_implicit_borrowing: false,
        wash_sale_window_days: 30,
        lot_method: LotMethod::Fifo,
    }
}

fn two_sleeve_opposing_request() -> Result<ConsolidationRequest, String> {
    let s1 = SleeveIntentInput {
        sleeve_id: sleeve("sleeve_a")?,
        environment: LedgerEnvironment::Simulated,
        account_id: acct("acct_sim_1")?,
        decision_id: decision("dec_a")?,
        currency: usd()?,
        unreserved_cash: dec("0"),
        deposit_budget: None,
        reserved_cash: dec("0"),
        positions: BTreeMap::from([(inst("VTI_SYN")?, dec("0")), (inst("BND_SYN")?, dec("10"))]),
        targets: vec![SleeveTargetWeight {
            instrument_id: inst("VTI_SYN")?,
            target_weight_bps: 10_000,
        }],
        protected_instruments: BTreeSet::new(),
        tax_lots: vec![TaxLotInput {
            lot_id: "lot_a_bnd_1".to_string(),
            sleeve_id: sleeve("sleeve_a")?,
            instrument_id: inst("BND_SYN")?,
            acquired_day: 0,
            quantity: dec("10"),
            cost_basis_per_unit: dec("90"),
            short_term_tax_rate_bps: 3000,
            long_term_tax_rate_bps: 1500,
            long_term_threshold_days: 365,
        }],
        compliance_blocked: false,
        capability_allowed: true,
        emergency_stopped: false,
        is_withdrawal: false,
        recent_loss_sale_instruments: BTreeMap::new(),
        recent_buy_instruments: BTreeMap::new(),
    };

    let s2 = SleeveIntentInput {
        sleeve_id: sleeve("sleeve_b")?,
        environment: LedgerEnvironment::Simulated,
        account_id: acct("acct_sim_1")?,
        decision_id: decision("dec_b")?,
        currency: usd()?,
        unreserved_cash: dec("0"),
        deposit_budget: None,
        reserved_cash: dec("0"),
        positions: BTreeMap::from([(inst("VTI_SYN")?, dec("10")), (inst("BND_SYN")?, dec("0"))]),
        targets: vec![SleeveTargetWeight {
            instrument_id: inst("BND_SYN")?,
            target_weight_bps: 10_000,
        }],
        protected_instruments: BTreeSet::new(),
        tax_lots: vec![TaxLotInput {
            lot_id: "lot_b_vti_1".to_string(),
            sleeve_id: sleeve("sleeve_b")?,
            instrument_id: inst("VTI_SYN")?,
            acquired_day: 0,
            quantity: dec("10"),
            cost_basis_per_unit: dec("80"),
            short_term_tax_rate_bps: 3000,
            long_term_tax_rate_bps: 1500,
            long_term_threshold_days: 365,
        }],
        compliance_blocked: false,
        capability_allowed: true,
        emergency_stopped: false,
        is_withdrawal: false,
        recent_loss_sale_instruments: BTreeMap::new(),
        recent_buy_instruments: BTreeMap::new(),
    };

    Ok(ConsolidationRequest {
        consolidation_id: "cons_opposing_1".to_string(),
        evaluation_day: 500,
        limits: base_limits(),
        quotes: base_quotes()?,
        risk_profiles: base_risk_profiles()?,
        correlations: vec![CorrelationEntry {
            instrument_a: inst("VTI_SYN")?,
            instrument_b: inst("BND_SYN")?,
            correlation_bps: -1000,
        }],
        sleeves: vec![s1, s2],
    })
}

#[test]
fn opposing_same_account_intentions_net_into_internal_transfers_with_zero_external_orders()
-> Result<(), String> {
    let req = two_sleeve_opposing_request()?;
    let res = ok(consolidate_intentions(&req), "consolidation succeeds")?;

    let full = find_cand(&res, CandidateKind::FullRebalance)?;

    assert!(full.is_feasible);
    assert_eq!(full.net_external_order_count, 0);
    assert_eq!(full.internal_transfer_count, 2);
    assert_eq!(full.estimated_trading_cost, Decimal::ZERO);
    assert!(
        full.internal_transfers
            .iter()
            .all(|t| t.estimated_cost_saved > Decimal::ZERO)
    );
    assert!(
        res.conflicts
            .iter()
            .any(|c| c.kind == ConflictKind::OpposingIntentionNetted)
    );
    assert_eq!(res.input_hash.len(), 64);
    assert_eq!(res.plan_hash.len(), 64);
    Ok(())
}

#[test]
fn cross_account_opposing_intentions_never_net_internally() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.sleeves[1].account_id = acct("acct_sim_2")?;

    let res = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    let full = find_cand(&res, CandidateKind::FullRebalance)?;

    assert_eq!(full.internal_transfer_count, 0);
    assert_eq!(full.net_external_order_count, 4);
    Ok(())
}

#[test]
fn cross_environment_opposing_intentions_never_net_internally() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.sleeves[1].environment = LedgerEnvironment::Shadow;

    let res = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    let full = find_cand(&res, CandidateKind::FullRebalance)?;

    assert_eq!(full.internal_transfer_count, 0);
    assert_eq!(full.net_external_order_count, 4);
    Ok(())
}

#[test]
fn compliance_capability_and_emergency_blocks_precede_discretionary_objectives()
-> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.sleeves[0].compliance_blocked = true;
    req.sleeves[1].emergency_stopped = true;

    let res = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    assert_eq!(res.hard_blocked_sleeves.len(), 2);
    assert!(
        res.conflicts
            .iter()
            .any(|c| c.kind == ConflictKind::ComplianceBlocked
                && c.precedence == PrecedenceLevel::Compliance)
    );
    assert!(
        res.conflicts
            .iter()
            .any(|c| c.kind == ConflictKind::EmergencyStop
                && c.precedence == PrecedenceLevel::EmergencyStop)
    );
    assert_eq!(res.selected_candidate, CandidateKind::DoNothing);
    assert_eq!(res.selected.net_external_order_count, 0);
    Ok(())
}

#[test]
fn capability_denied_blocks_sleeve_fail_closed() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.sleeves[0].capability_allowed = false;

    let res = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    assert!(
        res.conflicts
            .iter()
            .any(|c| c.kind == ConflictKind::CapabilityDenied
                && c.precedence == PrecedenceLevel::Capability)
    );
    assert!(res.hard_blocked_sleeves.contains(&sleeve("sleeve_a")?));
    Ok(())
}

#[test]
fn cross_strategy_wash_sale_fails_closed_at_level_7() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    // Make sleeve_a hold VTI_SYN at a loss (basis 120 vs quote 100) and sell it,
    // while sleeve_b recently bought VTI_SYN 5 days ago (within 30-day window).
    req.sleeves[0].positions = BTreeMap::from([(inst("VTI_SYN")?, dec("10"))]);
    req.sleeves[0].targets = vec![SleeveTargetWeight {
        instrument_id: inst("BND_SYN")?,
        target_weight_bps: 10_000,
    }];
    req.sleeves[0].tax_lots = vec![TaxLotInput {
        lot_id: "lot_loss_1".to_string(),
        sleeve_id: sleeve("sleeve_a")?,
        instrument_id: inst("VTI_SYN")?,
        acquired_day: 480,
        quantity: dec("10"),
        cost_basis_per_unit: dec("120"),
        short_term_tax_rate_bps: 3000,
        long_term_tax_rate_bps: 1500,
        long_term_threshold_days: 365,
    }];
    req.sleeves[1].positions = BTreeMap::from([(inst("BND_SYN")?, dec("10"))]);
    req.sleeves[1].targets = vec![SleeveTargetWeight {
        instrument_id: inst("BND_SYN")?,
        target_weight_bps: 10_000,
    }];
    req.sleeves[1].recent_buy_instruments = BTreeMap::from([(inst("VTI_SYN")?, 495)]);

    let res = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    let full = find_cand(&res, CandidateKind::FullRebalance)?;

    assert!(!full.is_feasible);
    assert!(
        full.conflicts
            .iter()
            .any(|c| c.kind == ConflictKind::CrossStrategyWashSale
                && c.precedence == PrecedenceLevel::WashSale)
    );
    assert_eq!(res.selected_candidate, CandidateKind::DoNothing);
    Ok(())
}

#[test]
fn cash_only_deposit_allocates_unreserved_cash_without_selling() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.limits.cash_only = true;
    req.sleeves = vec![SleeveIntentInput {
        sleeve_id: sleeve("passive_core")?,
        environment: LedgerEnvironment::Simulated,
        account_id: acct("acct_sim_1")?,
        decision_id: decision("dec_core")?,
        currency: usd()?,
        unreserved_cash: dec("1000"),
        deposit_budget: Some(dec("250")),
        reserved_cash: dec("200"),
        positions: BTreeMap::from([(inst("VTI_SYN")?, dec("5")), (inst("BND_SYN")?, dec("5"))]),
        targets: vec![
            SleeveTargetWeight {
                instrument_id: inst("VTI_SYN")?,
                target_weight_bps: 6000,
            },
            SleeveTargetWeight {
                instrument_id: inst("BND_SYN")?,
                target_weight_bps: 4000,
            },
        ],
        protected_instruments: BTreeSet::new(),
        tax_lots: vec![],
        compliance_blocked: false,
        capability_allowed: true,
        emergency_stopped: false,
        is_withdrawal: false,
        recent_loss_sale_instruments: BTreeMap::new(),
        recent_buy_instruments: BTreeMap::new(),
    }];

    let res = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    let cash_only = find_cand(&res, CandidateKind::CashOnlyDeposit)?;

    assert_eq!(res.selected_candidate, CandidateKind::CashOnlyDeposit);
    assert_eq!(res.selected.candidate_kind, CandidateKind::CashOnlyDeposit);
    assert!(!res.selected.netted_orders.is_empty());
    assert!(cash_only.is_feasible);
    assert!(
        cash_only
            .netted_orders
            .iter()
            .all(|o| o.side == OrderSide::Buy)
    );
    let spent: Decimal = cash_only
        .netted_orders
        .iter()
        .map(|o| o.quantity * o.reference_price)
        .sum();
    let total_cash_cost = spent + cash_only.estimated_trading_cost;
    assert!(
        total_cash_cost <= dec("250"),
        "notional plus estimated costs {total_cash_cost} exceeded the queued deposit budget"
    );
    Ok(())
}

#[test]
fn cash_only_deposit_budget_preserves_uncapped_sleeve_intents() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.limits.cash_only = true;
    req.sleeves[0].unreserved_cash = dec("100");
    req.sleeves[0].deposit_budget = Some(dec("10"));
    req.sleeves[1].unreserved_cash = dec("100");
    req.sleeves[1].deposit_budget = None;

    let result = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    let cash_only = find_cand(&result, CandidateKind::CashOnlyDeposit)?;
    let uncapped_sleeve_id = sleeve("sleeve_b")?;

    assert!(cash_only.netted_orders.iter().any(|order| {
        order
            .contributing_sleeves
            .iter()
            .any(|contribution| contribution.sleeve_id == uncapped_sleeve_id)
    }));
    Ok(())
}

#[test]
fn zero_deposit_budget_emits_no_cash_only_orders() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.limits.cash_only = true;
    req.sleeves[0].deposit_budget = Some(Decimal::ZERO);

    let res = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    let cash_only = find_cand(&res, CandidateKind::CashOnlyDeposit)?;
    assert!(cash_only.netted_orders.is_empty());
    Ok(())
}

#[test]
fn cash_only_deposit_budget_accounts_for_fixed_fee_per_sleeve_order() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.limits.cash_only = true;
    let vti = inst("VTI_SYN")?;
    for sleeve in &mut req.sleeves {
        sleeve.unreserved_cash = dec("50");
        sleeve.deposit_budget = Some(dec("50"));
        sleeve.positions = BTreeMap::from([(vti.clone(), dec("0"))]);
        sleeve.targets = vec![SleeveTargetWeight {
            instrument_id: vti.clone(),
            target_weight_bps: 10_000,
        }];
        sleeve.tax_lots.clear();
    }
    let quote = req
        .quotes
        .iter_mut()
        .find(|quote| quote.instrument_id == vti)
        .ok_or_else(|| "VTI quote exists".to_string())?;
    quote.quote_price = dec("49.75");
    quote.cost_model.half_spread_bps = 0;
    quote.cost_model.impact_bps_per_pct_adv = 0;
    quote.cost_model.fixed_fee = dec("0.50");

    let result = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    let cash_only = find_cand(&result, CandidateKind::CashOnlyDeposit)?;
    let actual_expanded_spend: Decimal = cash_only
        .netted_orders
        .iter()
        .flat_map(|order| {
            order
                .contributing_sleeves
                .iter()
                .map(|contribution| contribution.quantity * order.reference_price + dec("0.50"))
        })
        .sum();

    assert!(
        actual_expanded_spend <= dec("100"),
        "per-sleeve expanded spend {actual_expanded_spend} exceeded the combined deposit budget"
    );
    Ok(())
}

#[test]
fn cash_only_deposit_budget_does_not_shift_fees_between_sleeves() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.limits.cash_only = true;
    let vti = inst("VTI_SYN")?;
    let sleeve_a = sleeve("sleeve_a")?;
    let sleeve_b = sleeve("sleeve_b")?;
    req.sleeves[0].unreserved_cash = dec("10");
    req.sleeves[0].deposit_budget = Some(dec("10"));
    req.sleeves[0].positions = BTreeMap::from([(vti.clone(), dec("0"))]);
    req.sleeves[0].targets = vec![SleeveTargetWeight {
        instrument_id: vti.clone(),
        target_weight_bps: 10_000,
    }];
    req.sleeves[0].tax_lots.clear();
    req.sleeves[1].unreserved_cash = dec("100");
    req.sleeves[1].deposit_budget = Some(dec("100"));
    req.sleeves[1].targets.clear();
    req.sleeves[1].tax_lots.clear();
    let quote = req
        .quotes
        .iter_mut()
        .find(|quote| quote.instrument_id == vti)
        .ok_or_else(|| "VTI quote exists".to_string())?;
    quote.quote_price = dec("10");
    quote.cost_model.half_spread_bps = 0;
    quote.cost_model.impact_bps_per_pct_adv = 0;
    quote.cost_model.fixed_fee = dec("1");

    let result = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    let cash_only = find_cand(&result, CandidateKind::CashOnlyDeposit)?;
    let sleeve_a_spend: Decimal = cash_only
        .netted_orders
        .iter()
        .flat_map(|order| {
            order
                .contributing_sleeves
                .iter()
                .filter(|contribution| contribution.sleeve_id == sleeve_a)
                .map(|contribution| contribution.quantity * order.reference_price + dec("1"))
        })
        .sum();

    assert!(cash_only.netted_orders.iter().all(|order| {
        order
            .contributing_sleeves
            .iter()
            .all(|contribution| contribution.sleeve_id != sleeve_b)
    }));
    assert!(
        sleeve_a_spend <= dec("10"),
        "sleeve A spent {sleeve_a_spend} against its own $10 deposit budget"
    );
    Ok(())
}

#[test]
fn negative_deposit_budget_is_rejected() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.sleeves[0].deposit_budget = Some(dec("-0.01"));

    let err = match consolidate_intentions(&req) {
        Err(err) => err,
        Ok(_) => return Err("negative deposit budget must be rejected".to_string()),
    };
    assert!(err.to_string().contains("deposit budget"));
    Ok(())
}

proptest! {
    #[test]
    fn cash_only_deposit_spend_is_bounded_by_cash_and_deposit(
        unreserved_cash in 0i64..2_000,
        deposit_budget in 0i64..2_000,
    ) {
        let mut req = two_sleeve_opposing_request().map_err(TestCaseError::fail)?;
        req.limits.cash_only = true;
        req.sleeves[0].unreserved_cash = Decimal::from(unreserved_cash);
        req.sleeves[0].deposit_budget = Some(Decimal::from(deposit_budget));

        let res = consolidate_intentions(&req).map_err(|err| TestCaseError::fail(err.to_string()))?;
        let cash_only = find_cand(&res, CandidateKind::CashOnlyDeposit)
            .map_err(TestCaseError::fail)?;
        let spent: Decimal = cash_only.netted_orders.iter()
            .map(|order| order.quantity * order.reference_price)
            .sum();
        let total_cash_cost = spent + cash_only.estimated_trading_cost;
        prop_assert!(cash_only.netted_orders.iter().all(|order| order.side == OrderSide::Buy));
        prop_assert!(total_cash_cost <= Decimal::from(unreserved_cash.min(deposit_budget)));
    }
}

#[test]
fn hard_volatility_limit_rejects_excess_risk_candidate_without_relaxing() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.limits.max_portfolio_volatility_bps = 1000;
    // Sleeve wants 100% VTI (vol 1600 bps) -> exceeds 1000 bps hard limit.
    req.sleeves = vec![SleeveIntentInput {
        sleeve_id: sleeve("aggressive")?,
        environment: LedgerEnvironment::Simulated,
        account_id: acct("acct_sim_1")?,
        decision_id: decision("dec_agg")?,
        currency: usd()?,
        unreserved_cash: dec("0"),
        deposit_budget: None,
        reserved_cash: dec("0"),
        positions: BTreeMap::from([(inst("BND_SYN")?, dec("10"))]),
        targets: vec![SleeveTargetWeight {
            instrument_id: inst("VTI_SYN")?,
            target_weight_bps: 10_000,
        }],
        protected_instruments: BTreeSet::new(),
        tax_lots: vec![],
        compliance_blocked: false,
        capability_allowed: true,
        emergency_stopped: false,
        is_withdrawal: false,
        recent_loss_sale_instruments: BTreeMap::new(),
        recent_buy_instruments: BTreeMap::new(),
    }];

    let res = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    let full = find_cand(&res, CandidateKind::FullRebalance)?;

    assert!(!full.is_feasible);
    assert!(!full.risk.breached_limits.is_empty());
    assert!(
        full.rejection_reasons
            .iter()
            .any(|r| r.precedence == PrecedenceLevel::HardRisk)
    );
    assert_eq!(res.selected_candidate, CandidateKind::DoNothing);
    Ok(())
}

#[test]
fn tax_lot_method_specific_lot_missing_fails_closed() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.limits.lot_method = LotMethod::SpecificLot(vec!["nonexistent_lot".to_string()]);

    let err = match consolidate_intentions(&req) {
        Err(e) => e,
        Ok(_) => return Err("missing specific lot must fail closed".to_string()),
    };
    assert!(
        err.to_string().to_lowercase().contains("specific lot"),
        "unexpected error: {err}"
    );
    Ok(())
}

#[test]
fn tax_lot_cost_differentiates_short_term_vs_long_term_gains() -> Result<(), String> {
    let mut req_st = two_sleeve_opposing_request()?;
    req_st.sleeves[0].tax_lots[0].acquired_day = 400; // 100 days held -> ST (30%)
    req_st.sleeves[1].tax_lots[0].acquired_day = 400; // 100 days held -> ST (30%)

    let mut req_lt = two_sleeve_opposing_request()?;
    req_lt.sleeves[0].tax_lots[0].acquired_day = 0; // 500 days held -> LT (15%)
    req_lt.sleeves[1].tax_lots[0].acquired_day = 0; // 500 days held -> LT (15%)

    let res_st = ok(consolidate_intentions(&req_st), "consolidation succeeds")?;
    let res_lt = ok(consolidate_intentions(&req_lt), "consolidation succeeds")?;

    let full_st = find_cand(&res_st, CandidateKind::FullRebalance)?;
    let full_lt = find_cand(&res_lt, CandidateKind::FullRebalance)?;

    // Selling 10 BND (+100 gain) and 10 VTI (+200 gain) => total gain = 300.
    // ST at 30% => 90; LT at 15% => 45.
    assert_eq!(full_st.tax.estimated_tax_cost, dec("90"));
    assert_eq!(full_lt.tax.estimated_tax_cost, dec("45"));
    assert_eq!(full_st.tax.estimated_st_gain, dec("300"));
    assert_eq!(full_lt.tax.estimated_lt_gain, dec("300"));
    Ok(())
}

#[test]
fn protected_instrument_blocks_selling_that_position() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.sleeves = vec![SleeveIntentInput {
        sleeve_id: sleeve("protected_sleeve")?,
        environment: LedgerEnvironment::Simulated,
        account_id: acct("acct_sim_1")?,
        decision_id: decision("dec_prot")?,
        currency: usd()?,
        unreserved_cash: dec("0"),
        deposit_budget: None,
        reserved_cash: dec("0"),
        positions: BTreeMap::from([(inst("BND_SYN")?, dec("10"))]),
        targets: vec![SleeveTargetWeight {
            instrument_id: inst("VTI_SYN")?,
            target_weight_bps: 10_000,
        }],
        protected_instruments: BTreeSet::from([inst("BND_SYN")?]),
        tax_lots: vec![],
        compliance_blocked: false,
        capability_allowed: true,
        emergency_stopped: false,
        is_withdrawal: false,
        recent_loss_sale_instruments: BTreeMap::new(),
        recent_buy_instruments: BTreeMap::new(),
    }];

    let res = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    let full = find_cand(&res, CandidateKind::FullRebalance)?;

    let bnd = inst("BND_SYN")?;
    assert!(
        !full
            .netted_orders
            .iter()
            .any(|o| o.instrument_id == bnd && o.side == OrderSide::Sell)
    );
    assert!(
        full.conflicts
            .iter()
            .any(|c| c.kind == ConflictKind::ProtectedHoldingViolation
                && c.precedence == PrecedenceLevel::ProtectedHolding)
    );
    Ok(())
}

#[test]
fn deterministic_plan_hash_reproduces_identically_and_differs_on_input_change() -> Result<(), String>
{
    let req1 = two_sleeve_opposing_request()?;
    let req2 = two_sleeve_opposing_request()?;
    let mut req3 = two_sleeve_opposing_request()?;
    req3.limits.drift_band_bps = 250;

    let r1 = ok(consolidate_intentions(&req1), "consolidation succeeds")?;
    let r2 = ok(consolidate_intentions(&req2), "consolidation succeeds")?;
    let r3 = ok(consolidate_intentions(&req3), "consolidation succeeds")?;

    assert_eq!(r1.input_hash, r2.input_hash);
    assert_eq!(r1.plan_hash, r2.plan_hash);
    assert_ne!(r1.input_hash, r3.input_hash);
    Ok(())
}

#[test]
fn protected_holding_zero_cash_denies_implicit_borrowing_fail_closed() -> Result<(), String> {
    let mut req = two_sleeve_opposing_request()?;
    req.limits.allow_implicit_borrowing = false;
    req.sleeves = vec![SleeveIntentInput {
        sleeve_id: sleeve("prot_no_cash")?,
        environment: LedgerEnvironment::Simulated,
        account_id: acct("acct_sim_1")?,
        decision_id: decision("dec_pnc")?,
        currency: usd()?,
        unreserved_cash: dec("0"),
        deposit_budget: None,
        reserved_cash: dec("0"),
        positions: BTreeMap::from([(inst("BND_SYN")?, dec("10"))]),
        targets: vec![SleeveTargetWeight {
            instrument_id: inst("VTI_SYN")?,
            target_weight_bps: 10_000,
        }],
        protected_instruments: BTreeSet::from([inst("BND_SYN")?]),
        tax_lots: vec![],
        compliance_blocked: false,
        capability_allowed: true,
        emergency_stopped: false,
        is_withdrawal: false,
        recent_loss_sale_instruments: BTreeMap::new(),
        recent_buy_instruments: BTreeMap::new(),
    }];

    let res = ok(consolidate_intentions(&req), "consolidation succeeds")?;
    let full = find_cand(&res, CandidateKind::FullRebalance)?;
    assert!(!full.is_feasible);
    assert!(
        full.rejection_reasons
            .iter()
            .any(|r| r.code == "implicit_borrowing_denied"
                && r.precedence == PrecedenceLevel::MandatoryPolicy)
    );
    assert_eq!(res.selected_candidate, CandidateKind::DoNothing);
    Ok(())
}

#[test]
fn wash_sale_checks_recent_loss_sales_and_isolates_environments() -> Result<(), String> {
    let mut req_same_env = two_sleeve_opposing_request()?;
    req_same_env.sleeves[0].positions = BTreeMap::from([(inst("BND_SYN")?, dec("10"))]);
    req_same_env.sleeves[0].targets = vec![SleeveTargetWeight {
        instrument_id: inst("VTI_SYN")?,
        target_weight_bps: 10_000,
    }];
    req_same_env.sleeves[0].tax_lots = vec![];
    req_same_env.sleeves[1].positions = BTreeMap::from([(inst("BND_SYN")?, dec("10"))]);
    req_same_env.sleeves[1].targets = vec![SleeveTargetWeight {
        instrument_id: inst("BND_SYN")?,
        target_weight_bps: 10_000,
    }];
    req_same_env.sleeves[1].tax_lots = vec![];
    req_same_env.sleeves[1].recent_loss_sale_instruments =
        BTreeMap::from([(inst("VTI_SYN")?, 495)]);

    let res_same = ok(consolidate_intentions(&req_same_env), "same env ok")?;
    let full_same = find_cand(&res_same, CandidateKind::FullRebalance)?;
    assert!(!full_same.is_feasible);
    assert!(
        full_same
            .conflicts
            .iter()
            .any(|c| c.kind == ConflictKind::CrossStrategyWashSale)
    );

    let mut req_diff_env = req_same_env;
    req_diff_env.sleeves[1].environment = LedgerEnvironment::Shadow;
    let res_diff = ok(consolidate_intentions(&req_diff_env), "diff env ok")?;
    let full_diff = find_cand(&res_diff, CandidateKind::FullRebalance)?;
    assert!(
        !full_diff
            .conflicts
            .iter()
            .any(|c| c.kind == ConflictKind::CrossStrategyWashSale)
    );
    Ok(())
}

#[test]
fn validate_request_rejects_duplicate_targets_correlations_and_invalid_lots() -> Result<(), String>
{
    let mut dup_target = two_sleeve_opposing_request()?;
    dup_target.sleeves[0].targets.push(SleeveTargetWeight {
        instrument_id: inst("VTI_SYN")?,
        target_weight_bps: 0,
    });
    assert!(consolidate_intentions(&dup_target).is_err());

    let mut dup_corr = two_sleeve_opposing_request()?;
    dup_corr.correlations.push(CorrelationEntry {
        instrument_a: inst("BND_SYN")?,
        instrument_b: inst("VTI_SYN")?,
        correlation_bps: 500,
    });
    assert!(consolidate_intentions(&dup_corr).is_err());

    let mut wrong_lot_sleeve = two_sleeve_opposing_request()?;
    wrong_lot_sleeve.sleeves[0].tax_lots[0].sleeve_id = sleeve("sleeve_b")?;
    assert!(consolidate_intentions(&wrong_lot_sleeve).is_err());

    let mut high_tax = two_sleeve_opposing_request()?;
    high_tax.sleeves[0].tax_lots[0].short_term_tax_rate_bps = 15_000;
    assert!(consolidate_intentions(&high_tax).is_err());
    Ok(())
}

#[test]
fn canonical_input_hash_invariant_under_correlation_target_and_lot_reordering() -> Result<(), String>
{
    let mut req1 = two_sleeve_opposing_request()?;
    req1.sleeves[0].targets = vec![
        SleeveTargetWeight {
            instrument_id: inst("BND_SYN")?,
            target_weight_bps: 4000,
        },
        SleeveTargetWeight {
            instrument_id: inst("VTI_SYN")?,
            target_weight_bps: 6000,
        },
    ];
    req1.correlations = vec![CorrelationEntry {
        instrument_a: inst("VTI_SYN")?,
        instrument_b: inst("BND_SYN")?,
        correlation_bps: -1000,
    }];
    let mut req2 = req1.clone();
    req2.sleeves[0].targets.reverse();
    req2.correlations[0] = CorrelationEntry {
        instrument_a: inst("BND_SYN")?,
        instrument_b: inst("VTI_SYN")?,
        correlation_bps: -1000,
    };

    let r1 = ok(consolidate_intentions(&req1), "r1")?;
    let r2 = ok(consolidate_intentions(&req2), "r2")?;
    assert_eq!(r1.input_hash, r2.input_hash);
    assert_eq!(r1.plan_hash, r2.plan_hash);
    Ok(())
}

proptest! {
    #[test]
    fn permutation_invariance_and_zero_weight_sleeve_invariance(
        vti_a in 0i64..20,
        bnd_a in 0i64..20,
        vti_b in 0i64..20,
        bnd_b in 0i64..20,
        cash_a in 0i64..2000,
        cash_b in 0i64..2000,
    ) {
        let s1 = SleeveIntentInput {
            sleeve_id: sleeve("sleeve_a").map_err(TestCaseError::fail)?,
            environment: LedgerEnvironment::Simulated,
            account_id: acct("acct_sim_1").map_err(TestCaseError::fail)?,
            decision_id: decision("dec_a").map_err(TestCaseError::fail)?,
            currency: usd().map_err(TestCaseError::fail)?,
            unreserved_cash: Decimal::from(cash_a),
            deposit_budget: None,
            reserved_cash: dec("0"),
            positions: BTreeMap::from([
                (inst("VTI_SYN").map_err(TestCaseError::fail)?, Decimal::from(vti_a)),
                (inst("BND_SYN").map_err(TestCaseError::fail)?, Decimal::from(bnd_a)),
            ]),
            targets: vec![
                SleeveTargetWeight { instrument_id: inst("VTI_SYN").map_err(TestCaseError::fail)?, target_weight_bps: 6000 },
                SleeveTargetWeight { instrument_id: inst("BND_SYN").map_err(TestCaseError::fail)?, target_weight_bps: 4000 },
            ],
            protected_instruments: BTreeSet::new(),
            tax_lots: vec![],
            compliance_blocked: false,
            capability_allowed: true,
            emergency_stopped: false,
            is_withdrawal: false,
            recent_loss_sale_instruments: BTreeMap::new(),
            recent_buy_instruments: BTreeMap::new(),
        };
        let s2 = SleeveIntentInput {
            sleeve_id: sleeve("sleeve_b").map_err(TestCaseError::fail)?,
            environment: LedgerEnvironment::Simulated,
            account_id: acct("acct_sim_1").map_err(TestCaseError::fail)?,
            decision_id: decision("dec_b").map_err(TestCaseError::fail)?,
            currency: usd().map_err(TestCaseError::fail)?,
            unreserved_cash: Decimal::from(cash_b),
            deposit_budget: None,
            reserved_cash: dec("0"),
            positions: BTreeMap::from([
                (inst("VTI_SYN").map_err(TestCaseError::fail)?, Decimal::from(vti_b)),
                (inst("BND_SYN").map_err(TestCaseError::fail)?, Decimal::from(bnd_b)),
            ]),
            targets: vec![
                SleeveTargetWeight { instrument_id: inst("VTI_SYN").map_err(TestCaseError::fail)?, target_weight_bps: 4000 },
                SleeveTargetWeight { instrument_id: inst("BND_SYN").map_err(TestCaseError::fail)?, target_weight_bps: 6000 },
            ],
            protected_instruments: BTreeSet::new(),
            tax_lots: vec![],
            compliance_blocked: false,
            capability_allowed: true,
            emergency_stopped: false,
            is_withdrawal: false,
            recent_loss_sale_instruments: BTreeMap::new(),
            recent_buy_instruments: BTreeMap::new(),
        };

        let req_forward = ConsolidationRequest {
            consolidation_id: "prop_1".to_string(),
            evaluation_day: 500,
            limits: base_limits(),
            quotes: base_quotes().map_err(TestCaseError::fail)?,
            risk_profiles: base_risk_profiles().map_err(TestCaseError::fail)?,
            correlations: vec![],
            sleeves: vec![s1.clone(), s2.clone()],
        };
        let req_reversed = ConsolidationRequest {
            sleeves: vec![s2.clone(), s1.clone()],
            ..req_forward.clone()
        };

        let out_fwd = ok(consolidate_intentions(&req_forward), "consolidation succeeds").map_err(TestCaseError::fail)?;
        let out_rev = ok(consolidate_intentions(&req_reversed), "consolidation succeeds").map_err(TestCaseError::fail)?;

        prop_assert_eq!(out_fwd.selected_candidate, out_rev.selected_candidate);
        prop_assert_eq!(out_fwd.plan_hash, out_rev.plan_hash);
        prop_assert_eq!(&out_fwd.selected.netted_orders, &out_rev.selected.netted_orders);
        prop_assert_eq!(&out_fwd.selected.internal_transfers, &out_rev.selected.internal_transfers);

        // Single-side netting invariant: at most one external order per (env, acct, inst, curr).
        let mut seen_keys = BTreeSet::new();
        for order in &out_fwd.selected.netted_orders {
            let key = (
                order.environment,
                order.account_id.clone(),
                order.instrument_id.clone(),
                order.currency,
            );
            prop_assert!(seen_keys.insert(key), "duplicate external order for same netting key");
            prop_assert!(order.quantity > Decimal::ZERO);
        }
    }

    #[test]
    fn hard_limit_monotonicity(
        loose_vol in 1000u32..3000u32,
        tight_delta in 0u32..1000u32,
    ) {
        let tight_vol = loose_vol.saturating_sub(tight_delta);
        let mut req_loose = two_sleeve_opposing_request().map_err(TestCaseError::fail)?;
        req_loose.limits.max_portfolio_volatility_bps = loose_vol;
        let mut req_tight = req_loose.clone();
        req_tight.limits.max_portfolio_volatility_bps = tight_vol;

        let out_loose = ok(consolidate_intentions(&req_loose), "consolidation succeeds").map_err(TestCaseError::fail)?;
        let out_tight = ok(consolidate_intentions(&req_tight), "consolidation succeeds").map_err(TestCaseError::fail)?;

        for kind in [
            CandidateKind::DoNothing,
            CandidateKind::CashOnlyDeposit,
            CandidateKind::DriftBandMinimalTurnover,
            CandidateKind::FullRebalance,
        ] {
            let c_loose = find_cand(&out_loose, kind).map_err(TestCaseError::fail)?;
            let c_tight = find_cand(&out_tight, kind).map_err(TestCaseError::fail)?;
            if !c_loose.is_feasible {
                prop_assert!(!c_tight.is_feasible, "tightening limit made infeasible candidate feasible");
            }
        }
    }
}
