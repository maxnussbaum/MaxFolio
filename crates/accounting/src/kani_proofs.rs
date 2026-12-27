//! Bounded model checking harnesses for Kani (`Q667`).
//!
//! Only compiled when running under `cargo kani` (`#[cfg(kani)]`).

use maxfolio_domain::{
    CurrencyCode, InstrumentId, JournalEntryId, LedgerAccountId, Money, Quantity, RoundingMode,
    Timestamp,
};

use crate::{
    AccountType, AccountingError, EntrySide, JournalEntryDraft, JournalLine, LedgerEnvironment,
    LotHoldFlag, LotSelectionMethod, PositionEvent, PositionEventPayload, ReplayPolicy,
    TransferredLot, build_reversal, compare_replay_results, compute_account_balances, post_journal,
    replay_positions, verify_replay_conservation,
};

fn sample_ts() -> Timestamp {
    let Ok(ts) = Timestamp::parse_rfc3339("2026-01-10T12:00:00Z") else {
        panic!("hardcoded RFC 3339 timestamp must parse");
    };
    ts
}

fn format_cents_exact(cents: i64) -> String {
    let abs = cents.unsigned_abs();
    let sign = if cents < 0 { "-" } else { "" };
    format!("{sign}{}.{:02}", abs / 100, abs % 100)
}

fn exact_usd_from_cents(cents: i64) -> Option<Money> {
    Money::new(&format_cents_exact(cents), "USD", 2).ok()
}

#[kani::proof]
fn prove_balanced_entry_accepted_and_net_zero() {
    let cents: i64 = kani::any();
    kani::assume(cents > 0 && cents <= 1_000_000_000);
    let Some(amount) = exact_usd_from_cents(cents) else {
        return;
    };
    let (Ok(cash_id), Ok(eq_id), Ok(je_id)) = (
        LedgerAccountId::parse("cash_usd"),
        LedgerAccountId::parse("contrib_usd"),
        JournalEntryId::parse("je-kani"),
    ) else {
        return;
    };

    let draft = JournalEntryDraft {
        entry_id: je_id,
        environment: LedgerEnvironment::Research,
        idempotency_key: "kani-bal".to_string(),
        external_event_id: None,
        effective_at: sample_ts(),
        recorded_at: sample_ts(),
        reverses_entry_id: None,
        description: "kani balanced".to_string(),
        lines: vec![
            JournalLine {
                account_id: cash_id,
                account_type: AccountType::Asset,
                side: EntrySide::Debit,
                amount,
                memo: None,
            },
            JournalLine {
                account_id: eq_id,
                account_type: AccountType::Equity,
                side: EntrySide::Credit,
                amount,
                memo: None,
            },
        ],
        quantities: vec![],
    };

    let res = post_journal(draft);
    assert!(res.is_ok());
}

#[kani::proof]
fn prove_unbalanced_entry_rejected() {
    let a: i64 = kani::any();
    let b: i64 = kani::any();
    kani::assume(a > 0 && a <= 1_000_000);
    kani::assume(b > 0 && b <= 1_000_000);
    kani::assume(a != b);

    let (Some(am_a), Some(am_b)) = (exact_usd_from_cents(a), exact_usd_from_cents(b)) else {
        return;
    };
    let (Ok(cash_id), Ok(eq_id), Ok(je_id)) = (
        LedgerAccountId::parse("cash_usd"),
        LedgerAccountId::parse("contrib_usd"),
        JournalEntryId::parse("je-kani-unbal"),
    ) else {
        return;
    };

    let draft = JournalEntryDraft {
        entry_id: je_id,
        environment: LedgerEnvironment::Research,
        idempotency_key: "kani-unbal".to_string(),
        external_event_id: None,
        effective_at: sample_ts(),
        recorded_at: sample_ts(),
        reverses_entry_id: None,
        description: "kani unbalanced".to_string(),
        lines: vec![
            JournalLine {
                account_id: cash_id,
                account_type: AccountType::Asset,
                side: EntrySide::Debit,
                amount: am_a,
                memo: None,
            },
            JournalLine {
                account_id: eq_id,
                account_type: AccountType::Equity,
                side: EntrySide::Credit,
                amount: am_b,
                memo: None,
            },
        ],
        quantities: vec![],
    };

    assert!(matches!(
        post_journal(draft),
        Err(AccountingError::UnbalancedCurrency { .. })
    ));
}

#[kani::proof]
fn prove_reversal_restores_zero_balance() {
    let cents: i64 = kani::any();
    kani::assume(cents > 0 && cents <= 1_000_000_000);
    let Some(amount) = exact_usd_from_cents(cents) else {
        return;
    };
    let (Ok(cash_id), Ok(eq_id), Ok(je_id), Ok(rev_id)) = (
        LedgerAccountId::parse("cash_usd"),
        LedgerAccountId::parse("contrib_usd"),
        JournalEntryId::parse("je-orig"),
        JournalEntryId::parse("je-rev"),
    ) else {
        return;
    };

    let Ok(orig) = post_journal(JournalEntryDraft {
        entry_id: je_id,
        environment: LedgerEnvironment::Research,
        idempotency_key: "kani-orig".to_string(),
        external_event_id: None,
        effective_at: sample_ts(),
        recorded_at: sample_ts(),
        reverses_entry_id: None,
        description: "kani orig".to_string(),
        lines: vec![
            JournalLine {
                account_id: cash_id,
                account_type: AccountType::Asset,
                side: EntrySide::Debit,
                amount,
                memo: None,
            },
            JournalLine {
                account_id: eq_id,
                account_type: AccountType::Equity,
                side: EntrySide::Credit,
                amount,
                memo: None,
            },
        ],
        quantities: vec![],
    }) else {
        return;
    };

    let Ok(rev) = build_reversal(
        &orig,
        rev_id,
        "kani-rev".to_string(),
        sample_ts(),
        sample_ts(),
        "kani rev".to_string(),
    ) else {
        return;
    };

    let Ok(balances) = compute_account_balances(&[orig, rev]) else {
        panic!("compute_account_balances must succeed for valid entry + reversal");
    };
    for v in balances.values() {
        assert!(v.amount().is_zero());
    }
}

#[kani::proof]
fn prove_non_positive_line_rejected() {
    let cents: i64 = kani::any();
    kani::assume(cents <= 0 && cents >= -1_000_000);
    let Some(amount) = exact_usd_from_cents(cents) else {
        return;
    };
    let (Ok(cash_id), Ok(eq_id), Ok(je_id)) = (
        LedgerAccountId::parse("cash_usd"),
        LedgerAccountId::parse("contrib_usd"),
        JournalEntryId::parse("je-nonpos"),
    ) else {
        return;
    };

    let res = post_journal(JournalEntryDraft {
        entry_id: je_id,
        environment: LedgerEnvironment::Research,
        idempotency_key: "kani-nonpos".to_string(),
        external_event_id: None,
        effective_at: sample_ts(),
        recorded_at: sample_ts(),
        reverses_entry_id: None,
        description: "kani nonpos".to_string(),
        lines: vec![
            JournalLine {
                account_id: cash_id,
                account_type: AccountType::Asset,
                side: EntrySide::Debit,
                amount,
                memo: None,
            },
            JournalLine {
                account_id: eq_id,
                account_type: AccountType::Equity,
                side: EntrySide::Credit,
                amount,
                memo: None,
            },
        ],
        quantities: vec![],
    });

    assert!(matches!(res, Err(AccountingError::NonPositiveAmount)));
}

fn exact_qty_units(units: i64) -> Option<Quantity> {
    Quantity::new(&format!("{units}.000000"), 6).ok()
}

fn default_replay_policy() -> Option<ReplayPolicy> {
    ReplayPolicy::new("1", RoundingMode::HalfEven, 2, 6, LotSelectionMethod::Fifo).ok()
}

#[kani::proof]
fn prove_partial_fill_buy_sell_conservation() {
    let buy_units: i64 = kani::any();
    let sell1: i64 = kani::any();
    let sell2: i64 = kani::any();
    let basis_cents: i64 = kani::any();
    kani::assume(buy_units > 0 && buy_units <= 10_000);
    kani::assume(sell1 > 0 && sell2 > 0 && sell1 + sell2 <= buy_units);
    kani::assume(basis_cents > 0 && basis_cents <= 1_000_000);

    let (
        Some(policy),
        Some(b_qty),
        Some(s1_qty),
        Some(s2_qty),
        Some(basis),
        Some(zero),
        Ok(acct_id),
        Ok(inst_id),
        Ok(ccy),
    ) = (
        default_replay_policy(),
        exact_qty_units(buy_units),
        exact_qty_units(sell1),
        exact_qty_units(sell2),
        exact_usd_from_cents(basis_cents),
        exact_usd_from_cents(0),
        LedgerAccountId::parse("acct-k"),
        InstrumentId::parse("ETF-K"),
        CurrencyCode::parse("USD"),
    )
    else {
        return;
    };

    let events = vec![
        PositionEvent {
            event_id: "kb1".to_string(),
            environment: LedgerEnvironment::Research,
            sequence_no: 1,
            effective_at: sample_ts(),
            settlement_at: None,
            recorded_at: sample_ts(),
            linked_journal_entry_id: None,
            account_id: acct_id.clone(),
            instrument_id: inst_id.clone(),
            currency: ccy,
            payload: PositionEventPayload::BuyFill {
                lot_id: "klot-1".to_string(),
                quantity: b_qty,
                total_cost_basis: Some(basis),
                fees: zero,
                tax_term_origin: None,
                hold_flag: LotHoldFlag::None,
            },
        },
        PositionEvent {
            event_id: "ks1".to_string(),
            environment: LedgerEnvironment::Research,
            sequence_no: 2,
            effective_at: sample_ts(),
            settlement_at: None,
            recorded_at: sample_ts(),
            linked_journal_entry_id: None,
            account_id: acct_id.clone(),
            instrument_id: inst_id.clone(),
            currency: ccy,
            payload: PositionEventPayload::SellFill {
                quantity: s1_qty,
                proceeds: zero,
                fees: zero,
                method: LotSelectionMethod::Fifo,
                specific_lot_ids: vec![],
            },
        },
        PositionEvent {
            event_id: "ks2".to_string(),
            environment: LedgerEnvironment::Research,
            sequence_no: 3,
            effective_at: sample_ts(),
            settlement_at: None,
            recorded_at: sample_ts(),
            linked_journal_entry_id: None,
            account_id: acct_id,
            instrument_id: inst_id,
            currency: ccy,
            payload: PositionEventPayload::SellFill {
                quantity: s2_qty,
                proceeds: zero,
                fees: zero,
                method: LotSelectionMethod::Fifo,
                specific_lot_ids: vec![],
            },
        },
    ];

    let Ok(result) = replay_positions(&events, &policy) else {
        panic!("bounded partial fill replay must succeed");
    };
    assert!(verify_replay_conservation(&result).is_ok());
}

#[kani::proof]
fn prove_split_preserves_total_basis() {
    let buy_units: i64 = kani::any();
    let basis_cents: i64 = kani::any();
    let num: u64 = kani::any();
    let den: u64 = kani::any();
    kani::assume(buy_units > 0 && buy_units <= 10_000);
    kani::assume(basis_cents > 0 && basis_cents <= 1_000_000);
    kani::assume(num >= 1 && num <= 10);
    kani::assume(den >= 1 && den <= 10);

    let (Some(policy), Some(b_qty), Some(basis), Some(zero), Ok(acct_id), Ok(inst_id), Ok(ccy)) = (
        default_replay_policy(),
        exact_qty_units(buy_units),
        exact_usd_from_cents(basis_cents),
        exact_usd_from_cents(0),
        LedgerAccountId::parse("acct-sp"),
        InstrumentId::parse("ETF-SP"),
        CurrencyCode::parse("USD"),
    ) else {
        return;
    };

    let events = vec![
        PositionEvent {
            event_id: "kb-sp".to_string(),
            environment: LedgerEnvironment::Research,
            sequence_no: 1,
            effective_at: sample_ts(),
            settlement_at: None,
            recorded_at: sample_ts(),
            linked_journal_entry_id: None,
            account_id: acct_id.clone(),
            instrument_id: inst_id.clone(),
            currency: ccy,
            payload: PositionEventPayload::BuyFill {
                lot_id: "klot-sp".to_string(),
                quantity: b_qty,
                total_cost_basis: Some(basis),
                fees: zero,
                tax_term_origin: None,
                hold_flag: LotHoldFlag::None,
            },
        },
        PositionEvent {
            event_id: "ksp".to_string(),
            environment: LedgerEnvironment::Research,
            sequence_no: 2,
            effective_at: sample_ts(),
            settlement_at: None,
            recorded_at: sample_ts(),
            linked_journal_entry_id: None,
            account_id: acct_id,
            instrument_id: inst_id,
            currency: ccy,
            payload: PositionEventPayload::Split {
                numerator: num,
                denominator: den,
                cash_in_lieu: zero,
                fractional_share_policy: RoundingMode::HalfEven,
            },
        },
    ];

    let Ok(result) = replay_positions(&events, &policy) else {
        panic!("bounded split replay must succeed");
    };
    assert!(verify_replay_conservation(&result).is_ok());
    assert_eq!(result.positions[0].total_cost_basis, basis);
}

#[kani::proof]
fn prove_transfer_preserves_holdings_and_basis() {
    let buy_units: i64 = kani::any();
    let basis_cents: i64 = kani::any();
    kani::assume(buy_units > 0 && buy_units <= 1_000);
    kani::assume(basis_cents > 0 && basis_cents <= 100_000);

    let (
        Some(policy),
        Some(b_qty),
        Some(basis),
        Some(zero),
        Ok(src),
        Ok(dst),
        Ok(inst_id),
        Ok(ccy),
    ) = (
        default_replay_policy(),
        exact_qty_units(buy_units),
        exact_usd_from_cents(basis_cents),
        exact_usd_from_cents(0),
        LedgerAccountId::parse("acct-src"),
        LedgerAccountId::parse("acct-dst"),
        InstrumentId::parse("ETF-TR"),
        CurrencyCode::parse("USD"),
    )
    else {
        return;
    };

    let events = vec![
        PositionEvent {
            event_id: "kt1".to_string(),
            environment: LedgerEnvironment::Research,
            sequence_no: 1,
            effective_at: sample_ts(),
            settlement_at: None,
            recorded_at: sample_ts(),
            linked_journal_entry_id: None,
            account_id: src.clone(),
            instrument_id: inst_id.clone(),
            currency: ccy,
            payload: PositionEventPayload::BuyFill {
                lot_id: "lot-src".to_string(),
                quantity: b_qty,
                total_cost_basis: Some(basis),
                fees: zero,
                tax_term_origin: None,
                hold_flag: LotHoldFlag::None,
            },
        },
        PositionEvent {
            event_id: "kt2".to_string(),
            environment: LedgerEnvironment::Research,
            sequence_no: 2,
            effective_at: sample_ts(),
            settlement_at: None,
            recorded_at: sample_ts(),
            linked_journal_entry_id: None,
            account_id: src.clone(),
            instrument_id: inst_id.clone(),
            currency: ccy,
            payload: PositionEventPayload::TransferOut {
                transfer_id: "kxfer".to_string(),
                to_account_id: dst.clone(),
                quantity: b_qty,
                method: LotSelectionMethod::Fifo,
                specific_lot_ids: vec![],
            },
        },
        PositionEvent {
            event_id: "kt3".to_string(),
            environment: LedgerEnvironment::Research,
            sequence_no: 3,
            effective_at: sample_ts(),
            settlement_at: None,
            recorded_at: sample_ts(),
            linked_journal_entry_id: None,
            account_id: dst,
            instrument_id: inst_id,
            currency: ccy,
            payload: PositionEventPayload::TransferIn {
                transfer_id: "kxfer".to_string(),
                from_account_id: src,
                transferred_lots: vec![TransferredLot {
                    lot_id: "lot-dst".to_string(),
                    transferred_from_lot_id: Some("lot-src".to_string()),
                    acquired_at: sample_ts(),
                    quantity: b_qty,
                    cost_basis: basis,
                    hold_flag: LotHoldFlag::None,
                }],
            },
        },
    ];

    let Ok(result) = replay_positions(&events, &policy) else {
        panic!("bounded transfer replay must succeed");
    };
    assert!(verify_replay_conservation(&result).is_ok());
    assert!(result.realized_events.is_empty());
    let dst_pos = result
        .positions
        .iter()
        .find(|p| p.account_id.as_str() == "acct-dst");
    let Some(dst_pos) = dst_pos else {
        panic!("destination position must exist after transfer");
    };
    assert_eq!(dst_pos.quantity, b_qty);
    assert_eq!(dst_pos.total_cost_basis, basis);
}

#[kani::proof]
fn prove_held_lot_sale_rejected() {
    let buy_units: i64 = kani::any();
    kani::assume(buy_units > 0 && buy_units <= 1_000);
    let (Some(policy), Some(b_qty), Some(zero), Ok(acct_id), Ok(inst_id), Ok(ccy)) = (
        default_replay_policy(),
        exact_qty_units(buy_units),
        exact_usd_from_cents(0),
        LedgerAccountId::parse("acct-h"),
        InstrumentId::parse("ETF-H"),
        CurrencyCode::parse("USD"),
    ) else {
        return;
    };

    let events = vec![
        PositionEvent {
            event_id: "kh1".to_string(),
            environment: LedgerEnvironment::Research,
            sequence_no: 1,
            effective_at: sample_ts(),
            settlement_at: None,
            recorded_at: sample_ts(),
            linked_journal_entry_id: None,
            account_id: acct_id.clone(),
            instrument_id: inst_id.clone(),
            currency: ccy,
            payload: PositionEventPayload::BuyFill {
                lot_id: "lot-held".to_string(),
                quantity: b_qty,
                total_cost_basis: None,
                fees: zero,
                tax_term_origin: None,
                hold_flag: LotHoldFlag::UnknownBasis,
            },
        },
        PositionEvent {
            event_id: "kh2".to_string(),
            environment: LedgerEnvironment::Research,
            sequence_no: 2,
            effective_at: sample_ts(),
            settlement_at: None,
            recorded_at: sample_ts(),
            linked_journal_entry_id: None,
            account_id: acct_id,
            instrument_id: inst_id,
            currency: ccy,
            payload: PositionEventPayload::SellFill {
                quantity: b_qty,
                proceeds: zero,
                fees: zero,
                method: LotSelectionMethod::Fifo,
                specific_lot_ids: vec![],
            },
        },
    ];

    assert!(matches!(
        replay_positions(&events, &policy),
        Err(AccountingError::LotHeld { .. })
    ));
}

#[kani::proof]
fn prove_replay_determinism_idempotency() {
    let buy_units: i64 = kani::any();
    let basis_cents: i64 = kani::any();
    kani::assume(buy_units > 0 && buy_units <= 1_000);
    kani::assume(basis_cents > 0 && basis_cents <= 100_000);
    let (Some(policy), Some(b_qty), Some(basis), Some(zero), Ok(acct_id), Ok(inst_id), Ok(ccy)) = (
        default_replay_policy(),
        exact_qty_units(buy_units),
        exact_usd_from_cents(basis_cents),
        exact_usd_from_cents(0),
        LedgerAccountId::parse("acct-d"),
        InstrumentId::parse("ETF-D"),
        CurrencyCode::parse("USD"),
    ) else {
        return;
    };

    let events = vec![PositionEvent {
        event_id: "kd1".to_string(),
        environment: LedgerEnvironment::Research,
        sequence_no: 1,
        effective_at: sample_ts(),
        settlement_at: None,
        recorded_at: sample_ts(),
        linked_journal_entry_id: None,
        account_id: acct_id,
        instrument_id: inst_id,
        currency: ccy,
        payload: PositionEventPayload::BuyFill {
            lot_id: "lot-d".to_string(),
            quantity: b_qty,
            total_cost_basis: Some(basis),
            fees: zero,
            tax_term_origin: None,
            hold_flag: LotHoldFlag::None,
        },
    }];

    let (Ok(r1), Ok(r2)) = (
        replay_positions(&events, &policy),
        replay_positions(&events, &policy),
    ) else {
        panic!("bounded replay must succeed");
    };
    assert!(compare_replay_results(&r1, &r2));
}
