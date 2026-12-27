use maxfolio_accounting::{
    AccountType, AccountingError, EntrySide, FxRate, JournalEntryDraft, JournalLine, LedgerAccount,
    LedgerEnvironment, QuantityMovement, build_reversal, compute_account_balances, convert_fx,
    post_journal, verify_ledger_balanced,
};
use maxfolio_domain::{
    CurrencyCode, FixedDecimal, InstrumentId, JournalEntryId, LedgerAccountId, Money, Quantity,
    RoundingMode, RoundingPolicy, Timestamp,
};
use proptest::prelude::*;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn ts(raw: &str) -> Result<Timestamp, Box<dyn std::error::Error>> {
    Ok(Timestamp::parse_rfc3339(raw)?)
}

fn usd(amount: &str, scale: u8) -> Result<Money, Box<dyn std::error::Error>> {
    Ok(Money::new(amount, "USD", scale)?)
}

fn eur(amount: &str, scale: u8) -> Result<Money, Box<dyn std::error::Error>> {
    Ok(Money::new(amount, "EUR", scale)?)
}

fn acct(
    id: &str,
    account_type: AccountType,
    currency: &str,
    code: &str,
) -> Result<LedgerAccount, Box<dyn std::error::Error>> {
    Ok(LedgerAccount::new(
        LedgerAccountId::parse(id)?,
        account_type,
        CurrencyCode::parse(currency)?,
        code.to_string(),
    )?)
}

fn line(account: &LedgerAccount, side: EntrySide, amount: Money) -> JournalLine {
    JournalLine {
        account_id: account.id.clone(),
        account_type: account.account_type,
        side,
        amount,
        memo: None,
    }
}

#[test]
fn post_balanced_deposit_and_compute_balances() -> TestResult {
    let cash = acct("cash_usd", AccountType::Asset, "USD", "1010")?;
    let equity = acct("contrib_usd", AccountType::Equity, "USD", "3010")?;

    let entry = post_journal(JournalEntryDraft {
        entry_id: JournalEntryId::parse("je-001")?,
        environment: LedgerEnvironment::Research,
        idempotency_key: "dep-001".to_string(),
        external_event_id: Some("broker-evt-1".to_string()),
        effective_at: ts("2026-01-10T12:00:00Z")?,
        recorded_at: ts("2026-01-10T12:00:01Z")?,
        reverses_entry_id: None,
        description: "Initial synthetic deposit".to_string(),
        lines: vec![
            line(&cash, EntrySide::Debit, usd("1000.00", 2)?),
            line(&equity, EntrySide::Credit, usd("1000.00", 2)?),
        ],
        quantities: vec![],
    })?;

    assert_eq!(entry.content_hash.as_str().len(), 64);
    verify_ledger_balanced(std::slice::from_ref(&entry))?;

    let balances = compute_account_balances(std::slice::from_ref(&entry))?;
    let cash_key = (
        LedgerAccountId::parse("cash_usd")?,
        CurrencyCode::parse("USD")?,
    );
    let eq_key = (
        LedgerAccountId::parse("contrib_usd")?,
        CurrencyCode::parse("USD")?,
    );
    assert_eq!(
        balances
            .get(&cash_key)
            .ok_or("missing cash balance")?
            .to_decimal_string(),
        "1000.00"
    );
    assert_eq!(
        balances
            .get(&eq_key)
            .ok_or("missing equity balance")?
            .to_decimal_string(),
        "-1000.00"
    );
    Ok(())
}

#[test]
fn reject_unbalanced_empty_single_line_non_positive_and_mixed_scale() -> TestResult {
    let cash = acct("cash_usd", AccountType::Asset, "USD", "1010")?;
    let equity = acct("contrib_usd", AccountType::Equity, "USD", "3010")?;

    let base = JournalEntryDraft {
        entry_id: JournalEntryId::parse("je-err")?,
        environment: LedgerEnvironment::Simulated,
        idempotency_key: "err-key".to_string(),
        external_event_id: None,
        effective_at: ts("2026-01-10T12:00:00Z")?,
        recorded_at: ts("2026-01-10T12:00:01Z")?,
        reverses_entry_id: None,
        description: "error case".to_string(),
        lines: vec![],
        quantities: vec![],
    };

    assert!(matches!(
        post_journal(base.clone()),
        Err(AccountingError::EmptyJournal)
    ));

    let mut single = base.clone();
    single.lines = vec![line(&cash, EntrySide::Debit, usd("10.00", 2)?)];
    assert!(matches!(
        post_journal(single),
        Err(AccountingError::InsufficientLines)
    ));

    let mut zero = base.clone();
    zero.lines = vec![
        line(&cash, EntrySide::Debit, usd("0.00", 2)?),
        line(&equity, EntrySide::Credit, usd("0.00", 2)?),
    ];
    assert!(matches!(
        post_journal(zero),
        Err(AccountingError::NonPositiveAmount)
    ));

    let mut neg = base.clone();
    neg.lines = vec![
        line(&cash, EntrySide::Debit, usd("-5.00", 2)?),
        line(&equity, EntrySide::Credit, usd("-5.00", 2)?),
    ];
    assert!(matches!(
        post_journal(neg),
        Err(AccountingError::NonPositiveAmount)
    ));

    let mut unbal = base.clone();
    unbal.lines = vec![
        line(&cash, EntrySide::Debit, usd("100.00", 2)?),
        line(&equity, EntrySide::Credit, usd("99.99", 2)?),
    ];
    assert!(matches!(
        post_journal(unbal),
        Err(AccountingError::UnbalancedCurrency { .. })
    ));

    let mut mixed_scale = base;
    mixed_scale.lines = vec![
        line(&cash, EntrySide::Debit, usd("100.00", 2)?),
        line(&equity, EntrySide::Credit, usd("100.000", 3)?),
    ];
    assert!(matches!(
        post_journal(mixed_scale),
        Err(AccountingError::Domain(_))
    ));
    Ok(())
}

#[test]
fn multi_currency_fx_clearing_balances_per_currency() -> TestResult {
    let cash_eur = acct("cash_eur", AccountType::Asset, "EUR", "1020")?;
    let clear_eur = acct("fx_clear_eur", AccountType::Clearing, "EUR", "1991")?;
    let clear_usd = acct("fx_clear_usd", AccountType::Clearing, "USD", "1992")?;
    let cash_usd = acct("cash_usd", AccountType::Asset, "USD", "1010")?;

    let entry = post_journal(JournalEntryDraft {
        entry_id: JournalEntryId::parse("je-fx-1")?,
        environment: LedgerEnvironment::Research,
        idempotency_key: "fx-1".to_string(),
        external_event_id: None,
        effective_at: ts("2026-01-10T12:00:00Z")?,
        recorded_at: ts("2026-01-10T12:00:01Z")?,
        reverses_entry_id: None,
        description: "Convert EUR to USD via clearing".to_string(),
        lines: vec![
            line(&clear_eur, EntrySide::Debit, eur("100.00", 2)?),
            line(&cash_eur, EntrySide::Credit, eur("100.00", 2)?),
            line(&cash_usd, EntrySide::Debit, usd("108.50", 2)?),
            line(&clear_usd, EntrySide::Credit, usd("108.50", 2)?),
        ],
        quantities: vec![],
    })?;

    verify_ledger_balanced(&[entry])?;
    Ok(())
}

#[test]
fn reversal_and_reversal_of_reversal_chain_with_quantities() -> TestResult {
    let cash = acct("cash_usd", AccountType::Asset, "USD", "1010")?;
    let sec = acct("sec_usd", AccountType::Asset, "USD", "1210")?;
    let qty_move = QuantityMovement {
        account_id: sec.id.clone(),
        instrument_id: InstrumentId::parse("SYNTH_VTI")?,
        quantity: Quantity::new("10.5000", 4)?,
    };

    let original = post_journal(JournalEntryDraft {
        entry_id: JournalEntryId::parse("je-orig")?,
        environment: LedgerEnvironment::Research,
        idempotency_key: "buy-1".to_string(),
        external_event_id: None,
        effective_at: ts("2026-01-10T12:00:00Z")?,
        recorded_at: ts("2026-01-10T12:00:01Z")?,
        reverses_entry_id: None,
        description: "Buy synthetic shares".to_string(),
        lines: vec![
            line(&sec, EntrySide::Debit, usd("500.00", 2)?),
            line(&cash, EntrySide::Credit, usd("500.00", 2)?),
        ],
        quantities: vec![qty_move],
    })?;

    assert!(matches!(
        build_reversal(
            &original,
            JournalEntryId::parse("je-orig")?,
            "rev-self".to_string(),
            ts("2026-01-10T13:00:00Z")?,
            ts("2026-01-10T13:00:01Z")?,
            "self".to_string(),
        ),
        Err(AccountingError::SelfReversal)
    ));

    let rev1 = build_reversal(
        &original,
        JournalEntryId::parse("je-rev-1")?,
        "rev-1".to_string(),
        ts("2026-01-10T13:00:00Z")?,
        ts("2026-01-10T13:00:01Z")?,
        "Reverse error".to_string(),
    )?;
    assert_eq!(rev1.reverses_entry_id.as_ref(), Some(&original.entry_id));
    assert_eq!(rev1.quantities[0].quantity.to_decimal_string(), "-10.5000");

    let balances_zero = compute_account_balances(&[original.clone(), rev1.clone()])?;
    for val in balances_zero.values() {
        assert_eq!(val.to_decimal_string(), "0.00");
    }

    let rev2 = build_reversal(
        &rev1,
        JournalEntryId::parse("je-rev-2")?,
        "rev-2".to_string(),
        ts("2026-01-10T14:00:00Z")?,
        ts("2026-01-10T14:00:01Z")?,
        "Restore original".to_string(),
    )?;
    assert_eq!(rev2.reverses_entry_id.as_ref(), Some(&rev1.entry_id));
    assert_eq!(rev2.quantities[0].quantity.to_decimal_string(), "10.5000");

    let balances_restored = compute_account_balances(&[original, rev1, rev2])?;
    let sec_key = (
        LedgerAccountId::parse("sec_usd")?,
        CurrencyCode::parse("USD")?,
    );
    assert_eq!(
        balances_restored
            .get(&sec_key)
            .ok_or("missing sec balance")?
            .to_decimal_string(),
        "500.00"
    );
    Ok(())
}

#[test]
fn fx_rate_direct_multiply_and_rounding_residual() -> TestResult {
    let eur_ccy = CurrencyCode::parse("EUR")?;
    let usd_ccy = CurrencyCode::parse("USD")?;

    assert!(matches!(
        FxRate::new(eur_ccy, eur_ccy, FixedDecimal::parse("1.0000", 4)?),
        Err(AccountingError::SameFxCurrency)
    ));
    assert!(matches!(
        FxRate::new(eur_ccy, usd_ccy, FixedDecimal::parse("0.0000", 4)?),
        Err(AccountingError::ZeroFxRate)
    ));
    assert!(matches!(
        FxRate::new(eur_ccy, usd_ccy, FixedDecimal::parse("-1.0800", 4)?),
        Err(AccountingError::InvalidFxRate)
    ));

    let rate = FxRate::new(eur_ccy, usd_ccy, FixedDecimal::parse("1.0855", 4)?)?;
    let policy = RoundingPolicy::new("fx-v1", RoundingMode::HalfEven, 2)?;

    let result = convert_fx(&eur("10.00", 2)?, &rate, &policy)?;
    assert_eq!(result.target.currency(), usd_ccy);
    assert_eq!(result.target.to_decimal_string(), "10.86");
    assert_eq!(result.residual_quote, "-0.005000");

    // source_scale + rate_scale > 12 must succeed with exact residual precision
    let high_src = eur("1.12345678", 8)?;
    let high_rate = FxRate::new(eur_ccy, usd_ccy, FixedDecimal::parse("1.234567", 6)?)?;
    let high_res = convert_fx(&high_src, &high_rate, &policy)?;
    assert_eq!(high_res.residual_scale, 14);
    assert_eq!(high_res.target.to_decimal_string(), "1.39");

    assert!(matches!(
        convert_fx(&usd("10.00", 2)?, &rate, &policy),
        Err(AccountingError::CurrencyMismatch { .. })
    ));
    Ok(())
}

#[test]
fn reject_mixed_environment_slices_and_long_memo() -> TestResult {
    let cash = acct("cash_usd", AccountType::Asset, "USD", "1010")?;
    let equity = acct("contrib_usd", AccountType::Equity, "USD", "3010")?;

    let mut long_memo_line = line(&cash, EntrySide::Debit, usd("10.00", 2)?);
    long_memo_line.memo = Some("x".repeat(257));
    assert!(matches!(
        post_journal(JournalEntryDraft {
            entry_id: JournalEntryId::parse("je-memo")?,
            environment: LedgerEnvironment::Research,
            idempotency_key: "memo-1".to_string(),
            external_event_id: None,
            effective_at: ts("2026-01-10T12:00:00Z")?,
            recorded_at: ts("2026-01-10T12:00:01Z")?,
            reverses_entry_id: None,
            description: "long memo".to_string(),
            lines: vec![
                long_memo_line,
                line(&equity, EntrySide::Credit, usd("10.00", 2)?),
            ],
            quantities: vec![],
        }),
        Err(AccountingError::InvalidField { field: "memo", .. })
    ));

    let e_res = post_journal(JournalEntryDraft {
        entry_id: JournalEntryId::parse("je-env-r")?,
        environment: LedgerEnvironment::Research,
        idempotency_key: "env-r".to_string(),
        external_event_id: None,
        effective_at: ts("2026-01-10T12:00:00Z")?,
        recorded_at: ts("2026-01-10T12:00:01Z")?,
        reverses_entry_id: None,
        description: "research".to_string(),
        lines: vec![
            line(&cash, EntrySide::Debit, usd("10.00", 2)?),
            line(&equity, EntrySide::Credit, usd("10.00", 2)?),
        ],
        quantities: vec![],
    })?;
    let e_live = post_journal(JournalEntryDraft {
        entry_id: JournalEntryId::parse("je-env-l")?,
        environment: LedgerEnvironment::Live,
        idempotency_key: "env-l".to_string(),
        external_event_id: None,
        effective_at: ts("2026-01-10T12:00:00Z")?,
        recorded_at: ts("2026-01-10T12:00:01Z")?,
        reverses_entry_id: None,
        description: "live".to_string(),
        lines: vec![
            line(&cash, EntrySide::Debit, usd("20.00", 2)?),
            line(&equity, EntrySide::Credit, usd("20.00", 2)?),
        ],
        quantities: vec![],
    })?;

    assert!(matches!(
        compute_account_balances(&[e_res.clone(), e_live.clone()]),
        Err(AccountingError::EnvironmentMismatch { .. })
    ));
    assert!(matches!(
        verify_ledger_balanced(&[e_res, e_live]),
        Err(AccountingError::EnvironmentMismatch { .. })
    ));
    Ok(())
}

#[test]
fn zero_quantity_movement_rejected() -> TestResult {
    let cash = acct("cash_usd", AccountType::Asset, "USD", "1010")?;
    let equity = acct("contrib_usd", AccountType::Equity, "USD", "3010")?;
    let err = post_journal(JournalEntryDraft {
        entry_id: JournalEntryId::parse("je-q0")?,
        environment: LedgerEnvironment::Research,
        idempotency_key: "q0".to_string(),
        external_event_id: None,
        effective_at: ts("2026-01-10T12:00:00Z")?,
        recorded_at: ts("2026-01-10T12:00:01Z")?,
        reverses_entry_id: None,
        description: "zero qty".to_string(),
        lines: vec![
            line(&cash, EntrySide::Debit, usd("10.00", 2)?),
            line(&equity, EntrySide::Credit, usd("10.00", 2)?),
        ],
        quantities: vec![QuantityMovement {
            account_id: cash.id.clone(),
            instrument_id: InstrumentId::parse("SYNTH_VTI")?,
            quantity: Quantity::new("0.0000", 4)?,
        }],
    });
    assert!(matches!(err, Err(AccountingError::NonPositiveAmount)));
    Ok(())
}

#[test]
fn enums_display_getters_validation_and_widening_fx() -> TestResult {
    for raw in [
        "asset",
        "liability",
        "equity",
        "income",
        "expense",
        "clearing",
    ] {
        let t = AccountType::parse(raw)?;
        assert_eq!(t.as_str(), raw);
        let expected_debit = matches!(t, AccountType::Asset | AccountType::Expense);
        assert_eq!(t.normal_balance_is_debit(), expected_debit);
    }
    assert!(matches!(
        AccountType::parse("bogus"),
        Err(AccountingError::InvalidAccountType(_))
    ));

    assert_eq!(EntrySide::parse("debit")?.as_str(), "debit");
    assert_eq!(EntrySide::parse("credit")?.as_str(), "credit");
    assert_eq!(EntrySide::Debit.opposite(), EntrySide::Credit);
    assert_eq!(EntrySide::Credit.opposite(), EntrySide::Debit);
    assert!(matches!(
        EntrySide::parse("sideways"),
        Err(AccountingError::InvalidEntrySide(_))
    ));

    for env_raw in ["research", "simulated", "shadow", "live"] {
        assert_eq!(LedgerEnvironment::parse(env_raw)?.as_str(), env_raw);
    }
    assert!(matches!(
        LedgerEnvironment::parse("prod"),
        Err(AccountingError::InvalidEnvironment(_))
    ));

    assert!(matches!(
        LedgerAccount::new(
            LedgerAccountId::parse("a1")?,
            AccountType::Asset,
            CurrencyCode::parse("USD")?,
            "   ".to_string(),
        ),
        Err(AccountingError::InvalidField { field: "code", .. })
    ));

    let cash = acct("cash_usd", AccountType::Asset, "USD", "1010")?;
    let eq = acct("contrib_usd", AccountType::Equity, "USD", "3010")?;
    let valid_lines = vec![
        line(&cash, EntrySide::Debit, usd("10.00", 2)?),
        line(&eq, EntrySide::Credit, usd("10.00", 2)?),
    ];

    assert!(matches!(
        post_journal(JournalEntryDraft {
            entry_id: JournalEntryId::parse("je-bad-idem")?,
            environment: LedgerEnvironment::Research,
            idempotency_key: "   ".to_string(),
            external_event_id: None,
            effective_at: ts("2026-01-10T12:00:00Z")?,
            recorded_at: ts("2026-01-10T12:00:01Z")?,
            reverses_entry_id: None,
            description: "bad idem".to_string(),
            lines: valid_lines.clone(),
            quantities: vec![],
        }),
        Err(AccountingError::InvalidField {
            field: "idempotency_key",
            ..
        })
    ));

    assert!(matches!(
        post_journal(JournalEntryDraft {
            entry_id: JournalEntryId::parse("je-bad-ext")?,
            environment: LedgerEnvironment::Research,
            idempotency_key: "ok-idem".to_string(),
            external_event_id: Some("   ".to_string()),
            effective_at: ts("2026-01-10T12:00:00Z")?,
            recorded_at: ts("2026-01-10T12:00:01Z")?,
            reverses_entry_id: None,
            description: "bad ext".to_string(),
            lines: valid_lines.clone(),
            quantities: vec![],
        }),
        Err(AccountingError::InvalidField {
            field: "external_event_id",
            ..
        })
    ));

    assert!(matches!(
        post_journal(JournalEntryDraft {
            entry_id: JournalEntryId::parse("je-self-rev")?,
            environment: LedgerEnvironment::Research,
            idempotency_key: "ok-idem".to_string(),
            external_event_id: None,
            effective_at: ts("2026-01-10T12:00:00Z")?,
            recorded_at: ts("2026-01-10T12:00:01Z")?,
            reverses_entry_id: Some(JournalEntryId::parse("je-self-rev")?),
            description: "self".to_string(),
            lines: valid_lines.clone(),
            quantities: vec![],
        }),
        Err(AccountingError::SelfReversal)
    ));

    let entry = post_journal(JournalEntryDraft {
        entry_id: JournalEntryId::parse("je-canon")?,
        environment: LedgerEnvironment::Research,
        idempotency_key: "canon-1".to_string(),
        external_event_id: Some("evt-1".to_string()),
        effective_at: ts("2026-01-10T12:00:00Z")?,
        recorded_at: ts("2026-01-10T12:00:01Z")?,
        reverses_entry_id: None,
        description: "canonical check".to_string(),
        lines: valid_lines,
        quantities: vec![],
    })?;
    let canon = maxfolio_accounting::to_canonical_entry(&entry);
    assert_eq!(canon.content_hash, entry.content_hash);
    assert_eq!(canon.lines.len(), 2);

    // Widening FX conversion (target_scale >= product_scale) yields zero residual
    let eur_ccy = CurrencyCode::parse("EUR")?;
    let usd_ccy = CurrencyCode::parse("USD")?;
    let rate = FxRate::new(eur_ccy, usd_ccy, FixedDecimal::parse("1.25", 2)?)?;
    assert_eq!(rate.base(), eur_ccy);
    assert_eq!(rate.quote(), usd_ccy);
    assert_eq!(rate.rate().to_decimal_string(), "1.25");
    let wide_policy = RoundingPolicy::new("fx-wide", RoundingMode::HalfUp, 6)?;
    let wide = convert_fx(&eur("2.00", 2)?, &rate, &wide_policy)?;
    assert_eq!(wide.target.to_decimal_string(), "2.500000");
    assert_eq!(wide.residual_quote, "0.0000");

    // Display impl coverage for error variants
    let errors: Vec<AccountingError> = vec![
        AccountingError::EmptyJournal,
        AccountingError::InsufficientLines,
        AccountingError::NonPositiveAmount,
        AccountingError::CurrencyMismatch {
            expected: usd_ccy,
            actual: eur_ccy,
        },
        AccountingError::EnvironmentMismatch {
            expected: LedgerEnvironment::Research,
            actual: LedgerEnvironment::Live,
        },
        AccountingError::UnbalancedCurrency {
            currency: usd_ccy,
            debits: "10.00".to_string(),
            credits: "9.00".to_string(),
        },
        AccountingError::InvalidAccountType("x".to_string()),
        AccountingError::InvalidEntrySide("x".to_string()),
        AccountingError::InvalidEnvironment("x".to_string()),
        AccountingError::InvalidField {
            field: "f",
            reason: "r",
        },
        AccountingError::InvalidFxRate,
        AccountingError::ZeroFxRate,
        AccountingError::SameFxCurrency,
        AccountingError::SelfReversal,
        AccountingError::Overflow,
    ];
    for err in errors {
        assert!(!err.to_string().is_empty());
    }
    Ok(())
}

proptest! {
    #[test]
    fn prop_balanced_entry_reversal_cancels_and_permutation_invariant(
        cents in 1i64..10_000_000i64,
        fee_cents in 1i64..100_000i64,
    ) {
        let cash = acct("cash_usd", AccountType::Asset, "USD", "1010")
            .map_err(|e| TestCaseError::fail(e.to_string()))?;
        let asset = acct("sec_usd", AccountType::Asset, "USD", "1210")
            .map_err(|e| TestCaseError::fail(e.to_string()))?;
        let fee = acct("fee_usd", AccountType::Expense, "USD", "5010")
            .map_err(|e| TestCaseError::fail(e.to_string()))?;

        let total_cents = cents + fee_cents;
        let fmt_cents = |c: i64| format!("{}.{:02}", c / 100, c % 100);

        let lines = vec![
            line(&asset, EntrySide::Debit, usd(&fmt_cents(cents), 2)
                .map_err(|e| TestCaseError::fail(e.to_string()))?),
            line(&fee, EntrySide::Debit, usd(&fmt_cents(fee_cents), 2)
                .map_err(|e| TestCaseError::fail(e.to_string()))?),
            line(&cash, EntrySide::Credit, usd(&fmt_cents(total_cents), 2)
                .map_err(|e| TestCaseError::fail(e.to_string()))?),
        ];
        let mut rev_lines = lines.clone();
        rev_lines.reverse();

        let eff = ts("2026-01-10T12:00:00Z")
            .map_err(|e| TestCaseError::fail(e.to_string()))?;
        let rec = ts("2026-01-10T12:00:01Z")
            .map_err(|e| TestCaseError::fail(e.to_string()))?;

        let entry = post_journal(JournalEntryDraft {
            entry_id: JournalEntryId::parse("je-p1")
                .map_err(|e| TestCaseError::fail(e.to_string()))?,
            environment: LedgerEnvironment::Research,
            idempotency_key: "p1".to_string(),
            external_event_id: None,
            effective_at: eff,
            recorded_at: rec,
            reverses_entry_id: None,
            description: "prop".to_string(),
            lines,
            quantities: vec![],
        }).map_err(|e| TestCaseError::fail(e.to_string()))?;

        let entry_perm = post_journal(JournalEntryDraft {
            entry_id: JournalEntryId::parse("je-p1")
                .map_err(|e| TestCaseError::fail(e.to_string()))?,
            environment: LedgerEnvironment::Research,
            idempotency_key: "p1".to_string(),
            external_event_id: None,
            effective_at: eff,
            recorded_at: rec,
            reverses_entry_id: None,
            description: "prop".to_string(),
            lines: rev_lines,
            quantities: vec![],
        }).map_err(|e| TestCaseError::fail(e.to_string()))?;

        let b1 = compute_account_balances(std::slice::from_ref(&entry))
            .map_err(|e| TestCaseError::fail(e.to_string()))?;
        let b2 = compute_account_balances(std::slice::from_ref(&entry_perm))
            .map_err(|e| TestCaseError::fail(e.to_string()))?;
        prop_assert_eq!(b1, b2);

        let rev = build_reversal(
            &entry,
            JournalEntryId::parse("je-p1-rev")
                .map_err(|e| TestCaseError::fail(e.to_string()))?,
            "p1-rev".to_string(),
            ts("2026-01-10T13:00:00Z").map_err(|e| TestCaseError::fail(e.to_string()))?,
            ts("2026-01-10T13:00:01Z").map_err(|e| TestCaseError::fail(e.to_string()))?,
            "rev".to_string(),
        ).map_err(|e| TestCaseError::fail(e.to_string()))?;

        let net = compute_account_balances(&[entry, rev])
            .map_err(|e| TestCaseError::fail(e.to_string()))?;
        for val in net.values() {
            prop_assert_eq!(val.to_decimal_string(), "0.00");
        }

        let unbal = post_journal(JournalEntryDraft {
            entry_id: JournalEntryId::parse("je-p1-bad")
                .map_err(|e| TestCaseError::fail(e.to_string()))?,
            environment: LedgerEnvironment::Research,
            idempotency_key: "p1-bad".to_string(),
            external_event_id: None,
            effective_at: eff,
            recorded_at: rec,
            reverses_entry_id: None,
            description: "bad".to_string(),
            lines: vec![
                line(&asset, EntrySide::Debit, usd(&fmt_cents(cents + 1), 2)
                    .map_err(|e| TestCaseError::fail(e.to_string()))?),
                line(&fee, EntrySide::Debit, usd(&fmt_cents(fee_cents), 2)
                    .map_err(|e| TestCaseError::fail(e.to_string()))?),
                line(&cash, EntrySide::Credit, usd(&fmt_cents(total_cents), 2)
                    .map_err(|e| TestCaseError::fail(e.to_string()))?),
            ],
            quantities: vec![],
        });
        let is_unbalanced = matches!(unbal, Err(AccountingError::UnbalancedCurrency { .. }));
        prop_assert!(is_unbalanced);
    }
}
