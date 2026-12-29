use std::collections::BTreeSet;
use std::str::FromStr;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CurrencyCode, DecisionId, ExecutionMode, InstrumentClass, InstrumentId, LedgerAccountId,
    SleeveId, Timestamp,
};
use maxfolio_engine::account::{
    AccountOrderEligibilityInput, AccountPermission, AccountRecordLite, AggregationCashInput,
    AggregationPositionInput, DedupClassification, HistoryCompletenessFlag, ImportCandidateRow,
    aggregate_accounts_for_reporting, classify_import_batch, compute_import_row_fingerprint,
    evaluate_account_order_eligibility,
};
use maxfolio_engine::provider::builtin_provider_template;
use maxfolio_engine::types::{ClientOrderId, OrderRequest, OrderSide, OrderType, TimeInForce};
use rust_decimal::Decimal;

fn sample_order(account_id: &str, env: LedgerEnvironment) -> Result<OrderRequest, String> {
    Ok(OrderRequest {
        client_order_id: ClientOrderId::new("ord-m08a-001").map_err(|e| e.to_string())?,
        environment: env,
        account_id: LedgerAccountId::parse(account_id).map_err(|e| e.to_string())?,
        sleeve_id: SleeveId::parse("slv-default").map_err(|e| e.to_string())?,
        decision_id: DecisionId::parse("dec-m08a-001").map_err(|e| e.to_string())?,
        instrument_id: InstrumentId::parse("inst-eq-core").map_err(|e| e.to_string())?,
        symbol: "EQ_CORE".to_string(),
        instrument_class: InstrumentClass::Etf,
        side: OrderSide::Buy,
        order_type: OrderType::Market,
        quantity: Decimal::from(5),
        limit_price: None,
        currency: CurrencyCode::parse("USD").map_err(|e| e.to_string())?,
        time_in_force: TimeInForce::Day,
        expected_price: Decimal::from(100),
        max_slippage_bps: 25,
        depends_on: Vec::new(),
        submitted_at: Timestamp::parse_rfc3339("2026-01-15T15:00:00Z")
            .map_err(|e| e.to_string())?,
    })
}

fn sample_row(
    external_tx_id: Option<&str>,
    symbol: &str,
    qty: &str,
    amt: &str,
) -> Result<ImportCandidateRow, String> {
    Ok(ImportCandidateRow {
        row_index: 0,
        account_id: "acct-ro-1".to_string(),
        tx_kind: "buy".to_string(),
        symbol: Some(symbol.to_string()),
        quantity: Decimal::from_str(qty).map_err(|e| e.to_string())?,
        price: Some(Decimal::from(100)),
        amount: Decimal::from_str(amt).map_err(|e| e.to_string())?,
        currency: "USD".to_string(),
        trade_date: "2026-01-15".to_string(),
        external_tx_id: external_tx_id.map(str::to_string),
        raw_error: None,
    })
}

#[test]
fn fingerprint_is_canonical_across_trailing_decimal_zeros_and_case() -> Result<(), String> {
    let a = sample_row(Some("TX-1"), "eq_core", "10.00", "1000.0")?;
    let b = sample_row(Some("TX-1"), "EQ_CORE", "10", "1000.00")?;
    let fp_a = compute_import_row_fingerprint(&a);
    let fp_b = compute_import_row_fingerprint(&b);
    assert_eq!(fp_a, fp_b);
    assert_eq!(fp_a.len(), 64);
    Ok(())
}

#[test]
fn classify_import_batch_detects_new_in_batch_existing_and_invalid() -> Result<(), String> {
    let mut existing = BTreeSet::new();
    let existing_row = sample_row(Some("TX-EXIST"), "EQ_CORE", "2", "200")?;
    existing.insert(compute_import_row_fingerprint(&existing_row));

    let row_new = ImportCandidateRow {
        row_index: 0,
        ..sample_row(Some("TX-NEW"), "EQ_INTL", "3", "300")?
    };
    let row_dup_batch = ImportCandidateRow {
        row_index: 1,
        ..sample_row(Some("TX-NEW"), "EQ_INTL", "3.00", "300.00")?
    };
    let row_dup_existing = ImportCandidateRow {
        row_index: 2,
        ..existing_row
    };
    let row_invalid = ImportCandidateRow {
        row_index: 3,
        raw_error: Some("missing trade_date".to_string()),
        ..sample_row(None, "EQ_CORE", "1", "100")?
    };

    let preview = classify_import_batch(
        &[row_new, row_dup_batch, row_dup_existing, row_invalid],
        &existing,
    );

    assert_eq!(preview.total, 4);
    assert_eq!(preview.new_count, 1);
    assert_eq!(preview.duplicate_in_batch_count, 1);
    assert_eq!(preview.duplicate_existing_count, 1);
    assert_eq!(preview.invalid_count, 1);
    assert_eq!(preview.rows[0].classification, DedupClassification::New);
    assert_eq!(
        preview.rows[1].classification,
        DedupClassification::DuplicateInBatch
    );
    assert_eq!(
        preview.rows[2].classification,
        DedupClassification::DuplicateExisting
    );
    assert_eq!(preview.rows[3].classification, DedupClassification::Invalid);
    Ok(())
}

#[test]
fn readonly_account_is_always_rejected_even_with_mutable_template() -> Result<(), String> {
    let template = builtin_provider_template("local_sim_v1").map_err(|e| e.to_string())?;
    let account = AccountRecordLite {
        account_id: "acct-ro-1".to_string(),
        group_id: Some("grp-household".to_string()),
        provider_id: "local_sim_v1".to_string(),
        permission: AccountPermission::ReadOnly,
        environment: LedgerEnvironment::Simulated,
        read_only: true,
        tax_type_id: "manual_tracking".to_string(),
        completeness_flag: HistoryCompletenessFlag::Partial,
    };
    let order = sample_order("acct-ro-1", LedgerEnvironment::Simulated)?;
    let result = evaluate_account_order_eligibility(AccountOrderEligibilityInput {
        account: &account,
        order: &order,
        template: &template,
        mode: ExecutionMode::LocalSimulation,
        day_context: None,
    });
    assert!(!result.eligible);
    assert!(result.reasons.iter().any(|r| r.contains("read-only")));
    assert!(result.manual_fallback_guidance.is_some());
    Ok(())
}

#[test]
fn observation_only_and_read_only_flag_always_block_orders() -> Result<(), String> {
    let template = builtin_provider_template("local_sim_v1").map_err(|e| e.to_string())?;
    let order = sample_order("acct-obs-1", LedgerEnvironment::Simulated)?;

    let obs_account = AccountRecordLite {
        account_id: "acct-obs-1".to_string(),
        group_id: None,
        provider_id: "local_sim_v1".to_string(),
        permission: AccountPermission::ObservationOnly,
        environment: LedgerEnvironment::Simulated,
        read_only: false,
        tax_type_id: "taxable_individual".to_string(),
        completeness_flag: HistoryCompletenessFlag::Complete,
    };
    let res = evaluate_account_order_eligibility(AccountOrderEligibilityInput {
        account: &obs_account,
        order: &order,
        template: &template,
        mode: ExecutionMode::LocalSimulation,
        day_context: None,
    });
    assert!(!res.eligible);

    let flag_account = AccountRecordLite {
        permission: AccountPermission::PaperSimulation,
        read_only: true,
        ..obs_account
    };
    let res2 = evaluate_account_order_eligibility(AccountOrderEligibilityInput {
        account: &flag_account,
        order: &order,
        template: &template,
        mode: ExecutionMode::LocalSimulation,
        day_context: None,
    });
    assert!(!res2.eligible);
    Ok(())
}

#[test]
fn paper_simulation_account_is_eligible_with_matching_template_and_mode() -> Result<(), String> {
    let template = builtin_provider_template("local_sim_v1").map_err(|e| e.to_string())?;
    let account = AccountRecordLite {
        account_id: "acct-sim-1".to_string(),
        group_id: None,
        provider_id: "local_sim_v1".to_string(),
        permission: AccountPermission::PaperSimulation,
        environment: LedgerEnvironment::Simulated,
        read_only: false,
        tax_type_id: "taxable_individual".to_string(),
        completeness_flag: HistoryCompletenessFlag::Complete,
    };
    let order = sample_order("acct-sim-1", LedgerEnvironment::Simulated)?;
    let result = evaluate_account_order_eligibility(AccountOrderEligibilityInput {
        account: &account,
        order: &order,
        template: &template,
        mode: ExecutionMode::LocalSimulation,
        day_context: None,
    });
    assert!(
        result.eligible,
        "expected eligible, got {:?}",
        result.reasons
    );
    assert!(result.manual_fallback_guidance.is_none());
    Ok(())
}

#[test]
fn aggregation_includes_readonly_totals_and_emits_zero_orders_for_readonly() -> Result<(), String> {
    let ro = AccountRecordLite {
        account_id: "acct-ro-ext".to_string(),
        group_id: Some("grp-all".to_string()),
        provider_id: "manual_direct_v1".to_string(),
        permission: AccountPermission::ReadOnly,
        environment: LedgerEnvironment::Shadow,
        read_only: true,
        tax_type_id: "401k".to_string(),
        completeness_flag: HistoryCompletenessFlag::Partial,
    };
    let sim = AccountRecordLite {
        account_id: "acct-sim-1".to_string(),
        group_id: Some("grp-all".to_string()),
        provider_id: "local_sim_v1".to_string(),
        permission: AccountPermission::PaperSimulation,
        environment: LedgerEnvironment::Simulated,
        read_only: false,
        tax_type_id: "taxable_individual".to_string(),
        completeness_flag: HistoryCompletenessFlag::Complete,
    };

    let positions = vec![
        AggregationPositionInput {
            account_id: "acct-ro-ext".to_string(),
            symbol: "EQ_CORE".to_string(),
            quantity: Decimal::from(10),
            market_value: Decimal::from(1500),
            currency: "USD".to_string(),
        },
        AggregationPositionInput {
            account_id: "acct-sim-1".to_string(),
            symbol: "EQ_CORE".to_string(),
            quantity: Decimal::from(5),
            market_value: Decimal::from(750),
            currency: "USD".to_string(),
        },
        AggregationPositionInput {
            account_id: "acct-ro-ext".to_string(),
            symbol: "BOND_CORE".to_string(),
            quantity: Decimal::from(20),
            market_value: Decimal::from(2000),
            currency: "USD".to_string(),
        },
    ];
    let cash = vec![
        AggregationCashInput {
            account_id: "acct-ro-ext".to_string(),
            amount: Decimal::from(250),
            currency: "USD".to_string(),
        },
        AggregationCashInput {
            account_id: "acct-sim-1".to_string(),
            amount: Decimal::from(500),
            currency: "USD".to_string(),
        },
    ];

    let agg = aggregate_accounts_for_reporting(&[ro, sim], &positions, &cash, "USD")?;
    assert_eq!(agg.total_positions_value, Decimal::from(4250));
    assert_eq!(agg.total_cash_value, Decimal::from(750));
    assert_eq!(agg.total_value, Decimal::from(5000));
    assert_eq!(agg.excluded_from_orders, vec!["acct-ro-ext".to_string()]);
    assert_eq!(agg.eligible_for_orders, vec!["acct-sim-1".to_string()]);
    assert_eq!(agg.proposed_orders_count, 0);
    let eq = agg
        .by_symbol
        .get("EQ_CORE")
        .ok_or_else(|| "missing EQ_CORE".to_string())?;
    assert_eq!(eq.total_quantity, Decimal::from(15));
    assert_eq!(eq.total_market_value, Decimal::from(2250));
    Ok(())
}

#[test]
fn aggregation_rejects_mixed_currencies_without_fx_quotes() {
    let ro = AccountRecordLite {
        account_id: "acct-eur".to_string(),
        group_id: None,
        provider_id: "manual_direct_v1".to_string(),
        permission: AccountPermission::ReadOnly,
        environment: LedgerEnvironment::Shadow,
        read_only: true,
        tax_type_id: "manual_tracking".to_string(),
        completeness_flag: HistoryCompletenessFlag::Unverified,
    };
    let positions = vec![AggregationPositionInput {
        account_id: "acct-eur".to_string(),
        symbol: "EQ_INTL".to_string(),
        quantity: Decimal::from(5),
        market_value: Decimal::from(500),
        currency: "EUR".to_string(),
    }];
    let res = aggregate_accounts_for_reporting(&[ro], &positions, &[], "USD");
    match res {
        Err(err) => assert!(err.contains("currency mismatch")),
        Ok(_) => assert!(res.is_err(), "expected currency mismatch error"),
    }
}
