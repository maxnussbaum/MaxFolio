//! Comprehensive acceptance, boundary, failure, and property tests for M03b
//! position, tax-lot, and residual-cash projection replay.

use maxfolio_accounting::{
    AccountingError, DistributionKind, LedgerEnvironment, LotHoldFlag, LotSelectionMethod,
    LotStatus, PositionEvent, PositionEventPayload, ProjectionViewMode, ReplayPolicy,
    TransferredLot, compare_replay_results, hash_position_event, replay_positions,
    verify_replay_conservation,
};
use maxfolio_domain::{
    CurrencyCode, InstrumentId, LedgerAccountId, Money, Quantity, RoundingMode, Timestamp,
};
use proptest::prelude::*;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn ts(s: &str) -> Result<Timestamp, Box<dyn std::error::Error>> {
    Ok(Timestamp::parse_rfc3339(s)?)
}

fn usd(s: &str) -> Result<Money, Box<dyn std::error::Error>> {
    Ok(Money::new(s, "USD", 2)?)
}

fn qty(s: &str) -> Result<Quantity, Box<dyn std::error::Error>> {
    Ok(Quantity::new(s, 6)?)
}

fn acct(s: &str) -> Result<LedgerAccountId, Box<dyn std::error::Error>> {
    Ok(LedgerAccountId::parse(s)?)
}

fn inst(s: &str) -> Result<InstrumentId, Box<dyn std::error::Error>> {
    Ok(InstrumentId::parse(s)?)
}

fn usd_code() -> Result<CurrencyCode, Box<dyn std::error::Error>> {
    Ok(CurrencyCode::parse("USD")?)
}

fn default_policy() -> Result<ReplayPolicy, Box<dyn std::error::Error>> {
    Ok(ReplayPolicy::new(
        "1",
        RoundingMode::HalfEven,
        2,
        6,
        LotSelectionMethod::Fifo,
    )?)
}

#[allow(clippy::too_many_arguments)]
fn buy_event(
    event_id: &str,
    seq: u64,
    effective: &str,
    account: &str,
    instrument: &str,
    lot_id: &str,
    quantity: &str,
    basis: Option<&str>,
    fees: &str,
) -> Result<PositionEvent, Box<dyn std::error::Error>> {
    let total_cost_basis = match basis {
        Some(b) => Some(usd(b)?),
        None => None,
    };
    Ok(PositionEvent {
        event_id: event_id.to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: seq,
        effective_at: ts(effective)?,
        settlement_at: None,
        recorded_at: ts(effective)?,
        linked_journal_entry_id: None,
        account_id: acct(account)?,
        instrument_id: inst(instrument)?,
        currency: usd_code()?,
        payload: PositionEventPayload::BuyFill {
            lot_id: lot_id.to_owned(),
            quantity: qty(quantity)?,
            total_cost_basis,
            fees: usd(fees)?,
            tax_term_origin: None,
            hold_flag: LotHoldFlag::None,
        },
    })
}

#[test]
fn partial_fills_fifo_replay_and_conservation() -> TestResult {
    let events = vec![
        buy_event(
            "e1",
            1,
            "2026-01-02T14:00:00Z",
            "acct-a",
            "ETF-A",
            "lot-1",
            "10.000000",
            Some("1000.00"),
            "1.00",
        )?,
        buy_event(
            "e2",
            2,
            "2026-01-05T14:00:00Z",
            "acct-a",
            "ETF-A",
            "lot-2",
            "5.000000",
            Some("600.00"),
            "0.50",
        )?,
        PositionEvent {
            event_id: "e3".to_owned(),
            environment: LedgerEnvironment::Research,
            sequence_no: 3,
            effective_at: ts("2026-01-10T14:00:00Z")?,
            settlement_at: Some(ts("2026-01-12T14:00:00Z")?),
            recorded_at: ts("2026-01-10T14:00:00Z")?,
            linked_journal_entry_id: None,
            account_id: acct("acct-a")?,
            instrument_id: inst("ETF-A")?,
            currency: usd_code()?,
            payload: PositionEventPayload::SellFill {
                quantity: qty("12.000000")?,
                proceeds: usd("1500.00")?,
                fees: usd("2.00")?,
                method: LotSelectionMethod::Fifo,
                specific_lot_ids: vec![],
            },
        },
    ];

    let policy = default_policy()?;
    let result = replay_positions(&events, &policy)?;
    verify_replay_conservation(&result)?;

    assert_eq!(result.positions.len(), 1);
    let pos = &result.positions[0];
    assert_eq!(pos.quantity.to_decimal_string(), "3.000000");
    assert_eq!(pos.total_cost_basis.to_decimal_string(), "360.00");
    assert_eq!(pos.open_lot_count, 1);
    assert_eq!(pos.closed_lot_count, 1);

    let lot1 = result
        .lots
        .iter()
        .find(|l| l.lot_id == "lot-1")
        .ok_or("missing lot-1")?;
    assert_eq!(lot1.status, LotStatus::Closed);
    assert_eq!(lot1.quantity_open.to_decimal_string(), "0.000000");
    assert_eq!(lot1.quantity_closed.to_decimal_string(), "10.000000");
    assert_eq!(lot1.cost_basis_remaining.to_decimal_string(), "0.00");
    assert_eq!(lot1.cost_basis_closed.to_decimal_string(), "1000.00");

    let lot2 = result
        .lots
        .iter()
        .find(|l| l.lot_id == "lot-2")
        .ok_or("missing lot-2")?;
    assert_eq!(lot2.status, LotStatus::Open);
    assert_eq!(lot2.quantity_open.to_decimal_string(), "3.000000");
    assert_eq!(lot2.cost_basis_remaining.to_decimal_string(), "360.00");

    assert_eq!(
        result.residual_cash[0].balance.to_decimal_string(),
        "1496.50"
    );

    let result2 = replay_positions(&events, &policy)?;
    assert!(compare_replay_results(&result, &result2));
    Ok(())
}

#[test]
fn lot_selection_lifo_hifo_and_specific_id() -> TestResult {
    let policy = default_policy()?;
    let base_events = vec![
        buy_event(
            "e1",
            1,
            "2026-01-01T10:00:00Z",
            "acct-a",
            "ETF-A",
            "lot-low",
            "10.000000",
            Some("1000.00"),
            "0.00",
        )?,
        buy_event(
            "e2",
            2,
            "2026-01-02T10:00:00Z",
            "acct-a",
            "ETF-A",
            "lot-high",
            "10.000000",
            Some("2000.00"),
            "0.00",
        )?,
        buy_event(
            "e3",
            3,
            "2026-01-03T10:00:00Z",
            "acct-a",
            "ETF-A",
            "lot-mid",
            "10.000000",
            Some("1500.00"),
            "0.00",
        )?,
    ];

    let mut lifo_events = base_events.clone();
    lifo_events.push(PositionEvent {
        event_id: "s-lifo".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 4,
        effective_at: ts("2026-01-10T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-10T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-a")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::SellFill {
            quantity: qty("10.000000")?,
            proceeds: usd("1800.00")?,
            fees: usd("0.00")?,
            method: LotSelectionMethod::Lifo,
            specific_lot_ids: vec![],
        },
    });
    let lifo = replay_positions(&lifo_events, &policy)?;
    assert_eq!(
        lifo.lots
            .iter()
            .find(|l| l.lot_id == "lot-mid")
            .ok_or("missing lot-mid")?
            .status,
        LotStatus::Closed
    );
    assert_eq!(
        lifo.positions[0].total_cost_basis.to_decimal_string(),
        "3000.00"
    );

    let mut hifo_events = base_events.clone();
    hifo_events.push(PositionEvent {
        event_id: "s-hifo".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 4,
        effective_at: ts("2026-01-10T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-10T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-a")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::SellFill {
            quantity: qty("10.000000")?,
            proceeds: usd("1800.00")?,
            fees: usd("0.00")?,
            method: LotSelectionMethod::Hifo,
            specific_lot_ids: vec![],
        },
    });
    let hifo = replay_positions(&hifo_events, &policy)?;
    assert_eq!(
        hifo.lots
            .iter()
            .find(|l| l.lot_id == "lot-high")
            .ok_or("missing lot-high")?
            .status,
        LotStatus::Closed
    );
    assert_eq!(
        hifo.positions[0].total_cost_basis.to_decimal_string(),
        "2500.00"
    );

    let mut spec_events = base_events;
    spec_events.push(PositionEvent {
        event_id: "s-spec".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 4,
        effective_at: ts("2026-01-10T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-10T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-a")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::SellFill {
            quantity: qty("10.000000")?,
            proceeds: usd("1800.00")?,
            fees: usd("0.00")?,
            method: LotSelectionMethod::SpecificId,
            specific_lot_ids: vec![
                ("lot-low".to_owned(), qty("4.000000")?),
                ("lot-high".to_owned(), qty("6.000000")?),
            ],
        },
    });
    let spec = replay_positions(&spec_events, &policy)?;
    assert_eq!(
        spec.lots
            .iter()
            .find(|l| l.lot_id == "lot-low")
            .ok_or("missing lot-low")?
            .quantity_open
            .to_decimal_string(),
        "6.000000"
    );
    assert_eq!(
        spec.lots
            .iter()
            .find(|l| l.lot_id == "lot-high")
            .ok_or("missing lot-high")?
            .cost_basis_remaining
            .to_decimal_string(),
        "800.00"
    );
    Ok(())
}

#[test]
fn forward_and_reverse_splits_conserve_basis_and_cash_in_lieu() -> TestResult {
    let policy = default_policy()?;
    let events = vec![
        buy_event(
            "e1",
            1,
            "2026-01-01T10:00:00Z",
            "acct-a",
            "ETF-S",
            "lot-1",
            "10.000000",
            Some("1000.00"),
            "0.00",
        )?,
        PositionEvent {
            event_id: "e2".to_owned(),
            environment: LedgerEnvironment::Research,
            sequence_no: 2,
            effective_at: ts("2026-02-01T10:00:00Z")?,
            settlement_at: None,
            recorded_at: ts("2026-02-01T10:00:00Z")?,
            linked_journal_entry_id: None,
            account_id: acct("acct-a")?,
            instrument_id: inst("ETF-S")?,
            currency: usd_code()?,
            payload: PositionEventPayload::Split {
                numerator: 3,
                denominator: 1,
                cash_in_lieu: usd("0.00")?,
                fractional_share_policy: RoundingMode::HalfEven,
            },
        },
        PositionEvent {
            event_id: "e3".to_owned(),
            environment: LedgerEnvironment::Research,
            sequence_no: 3,
            effective_at: ts("2026-03-01T10:00:00Z")?,
            settlement_at: None,
            recorded_at: ts("2026-03-01T10:00:00Z")?,
            linked_journal_entry_id: None,
            account_id: acct("acct-a")?,
            instrument_id: inst("ETF-S")?,
            currency: usd_code()?,
            payload: PositionEventPayload::Split {
                numerator: 1,
                denominator: 4,
                cash_in_lieu: usd("12.34")?,
                fractional_share_policy: RoundingMode::HalfEven,
            },
        },
    ];

    let result = replay_positions(&events, &policy)?;
    verify_replay_conservation(&result)?;
    assert_eq!(result.positions[0].quantity.to_decimal_string(), "7.500000");
    assert_eq!(
        result.positions[0].total_cost_basis.to_decimal_string(),
        "1000.00"
    );
    assert_eq!(result.residual_cash[0].balance.to_decimal_string(), "12.34");
    assert_eq!(result.lots[0].adjustment_chain, vec!["e2", "e3"]);
    Ok(())
}

#[test]
fn distributions_cash_roc_excess_and_drip() -> TestResult {
    let policy = default_policy()?;
    let events = vec![
        buy_event(
            "e1",
            1,
            "2026-01-01T10:00:00Z",
            "acct-a",
            "ETF-D",
            "lot-1",
            "10.000000",
            Some("100.00"),
            "0.00",
        )?,
        PositionEvent {
            event_id: "e2".to_owned(),
            environment: LedgerEnvironment::Research,
            sequence_no: 2,
            effective_at: ts("2026-02-01T10:00:00Z")?,
            settlement_at: None,
            recorded_at: ts("2026-02-01T10:00:00Z")?,
            linked_journal_entry_id: None,
            account_id: acct("acct-a")?,
            instrument_id: inst("ETF-D")?,
            currency: usd_code()?,
            payload: PositionEventPayload::Distribution {
                kind: DistributionKind::CashDividend,
                gross_amount: usd("25.00")?,
                withholding: usd("5.00")?,
                reinvested_lot_id: None,
                reinvested_quantity: None,
            },
        },
        PositionEvent {
            event_id: "e3".to_owned(),
            environment: LedgerEnvironment::Research,
            sequence_no: 3,
            effective_at: ts("2026-03-01T10:00:00Z")?,
            settlement_at: None,
            recorded_at: ts("2026-03-01T10:00:00Z")?,
            linked_journal_entry_id: None,
            account_id: acct("acct-a")?,
            instrument_id: inst("ETF-D")?,
            currency: usd_code()?,
            payload: PositionEventPayload::Distribution {
                kind: DistributionKind::ReturnOfCapital,
                gross_amount: usd("120.00")?,
                withholding: usd("0.00")?,
                reinvested_lot_id: None,
                reinvested_quantity: None,
            },
        },
        PositionEvent {
            event_id: "e4".to_owned(),
            environment: LedgerEnvironment::Research,
            sequence_no: 4,
            effective_at: ts("2026-04-01T10:00:00Z")?,
            settlement_at: None,
            recorded_at: ts("2026-04-01T10:00:00Z")?,
            linked_journal_entry_id: None,
            account_id: acct("acct-a")?,
            instrument_id: inst("ETF-D")?,
            currency: usd_code()?,
            payload: PositionEventPayload::Distribution {
                kind: DistributionKind::ReinvestedDistribution,
                gross_amount: usd("35.00")?,
                withholding: usd("5.00")?,
                reinvested_lot_id: Some("lot-drip".to_owned()),
                reinvested_quantity: Some(qty("2.000000")?),
            },
        },
    ];

    let result = replay_positions(&events, &policy)?;
    verify_replay_conservation(&result)?;

    assert_eq!(
        result.positions[0].quantity.to_decimal_string(),
        "12.000000"
    );
    assert_eq!(
        result.positions[0].total_cost_basis.to_decimal_string(),
        "30.00"
    );
    assert_eq!(
        result.residual_cash[0].balance.to_decimal_string(),
        "140.00"
    );
    assert_eq!(result.realized_events.len(), 1);
    assert_eq!(
        result.realized_events[0]
            .realized_gain_loss
            .to_decimal_string(),
        "20.00"
    );
    Ok(())
}

#[test]
fn basis_preserving_transfer_has_no_taxable_event() -> TestResult {
    let policy = default_policy()?;
    let events = vec![
        buy_event(
            "e1",
            1,
            "2026-01-01T10:00:00Z",
            "acct-src",
            "ETF-T",
            "lot-1",
            "10.000000",
            Some("1000.00"),
            "0.00",
        )?,
        PositionEvent {
            event_id: "e2".to_owned(),
            environment: LedgerEnvironment::Research,
            sequence_no: 2,
            effective_at: ts("2026-02-01T10:00:00Z")?,
            settlement_at: None,
            recorded_at: ts("2026-02-01T10:00:00Z")?,
            linked_journal_entry_id: None,
            account_id: acct("acct-src")?,
            instrument_id: inst("ETF-T")?,
            currency: usd_code()?,
            payload: PositionEventPayload::TransferOut {
                transfer_id: "xfer-1".to_owned(),
                to_account_id: acct("acct-dst")?,
                quantity: qty("4.000000")?,
                method: LotSelectionMethod::Fifo,
                specific_lot_ids: vec![],
            },
        },
        PositionEvent {
            event_id: "e3".to_owned(),
            environment: LedgerEnvironment::Research,
            sequence_no: 3,
            effective_at: ts("2026-02-01T10:05:00Z")?,
            settlement_at: None,
            recorded_at: ts("2026-02-01T10:05:00Z")?,
            linked_journal_entry_id: None,
            account_id: acct("acct-dst")?,
            instrument_id: inst("ETF-T")?,
            currency: usd_code()?,
            payload: PositionEventPayload::TransferIn {
                transfer_id: "xfer-1".to_owned(),
                from_account_id: acct("acct-src")?,
                transferred_lots: vec![TransferredLot {
                    lot_id: "lot-dst-1".to_owned(),
                    transferred_from_lot_id: Some("lot-1".to_owned()),
                    acquired_at: ts("2026-01-01T10:00:00Z")?,
                    quantity: qty("4.000000")?,
                    cost_basis: usd("400.00")?,
                    hold_flag: LotHoldFlag::None,
                }],
            },
        },
    ];

    let result = replay_positions(&events, &policy)?;
    verify_replay_conservation(&result)?;
    assert!(result.realized_events.is_empty());

    let src = result
        .positions
        .iter()
        .find(|p| p.account_id.as_str() == "acct-src")
        .ok_or("missing acct-src")?;
    let dst = result
        .positions
        .iter()
        .find(|p| p.account_id.as_str() == "acct-dst")
        .ok_or("missing acct-dst")?;
    assert_eq!(src.quantity.to_decimal_string(), "6.000000");
    assert_eq!(src.total_cost_basis.to_decimal_string(), "600.00");
    assert_eq!(dst.quantity.to_decimal_string(), "4.000000");
    assert_eq!(dst.total_cost_basis.to_decimal_string(), "400.00");
    Ok(())
}

#[test]
fn held_and_unknown_basis_lots_block_sales_fail_closed() -> TestResult {
    let policy = default_policy()?;
    let events = vec![
        buy_event(
            "e1",
            1,
            "2026-01-01T10:00:00Z",
            "acct-a",
            "ETF-U",
            "lot-u",
            "5.000000",
            None,
            "0.00",
        )?,
        PositionEvent {
            event_id: "e2".to_owned(),
            environment: LedgerEnvironment::Research,
            sequence_no: 2,
            effective_at: ts("2026-01-05T10:00:00Z")?,
            settlement_at: None,
            recorded_at: ts("2026-01-05T10:00:00Z")?,
            linked_journal_entry_id: None,
            account_id: acct("acct-a")?,
            instrument_id: inst("ETF-U")?,
            currency: usd_code()?,
            payload: PositionEventPayload::SellFill {
                quantity: qty("1.000000")?,
                proceeds: usd("100.00")?,
                fees: usd("0.00")?,
                method: LotSelectionMethod::Fifo,
                specific_lot_ids: vec![],
            },
        },
    ];
    assert!(matches!(
        replay_positions(&events, &policy),
        Err(AccountingError::LotHeld { .. })
    ));

    let events2 = vec![
        buy_event(
            "e1",
            1,
            "2026-01-01T10:00:00Z",
            "acct-a",
            "ETF-U",
            "lot-h",
            "5.000000",
            Some("500.00"),
            "0.00",
        )?,
        PositionEvent {
            event_id: "e2".to_owned(),
            environment: LedgerEnvironment::Research,
            sequence_no: 2,
            effective_at: ts("2026-01-02T10:00:00Z")?,
            settlement_at: None,
            recorded_at: ts("2026-01-02T10:00:00Z")?,
            linked_journal_entry_id: None,
            account_id: acct("acct-a")?,
            instrument_id: inst("ETF-U")?,
            currency: usd_code()?,
            payload: PositionEventPayload::SetLotHold {
                lot_id: "lot-h".to_owned(),
                hold_flag: LotHoldFlag::DiscrepancyHold,
            },
        },
        PositionEvent {
            event_id: "e3".to_owned(),
            environment: LedgerEnvironment::Research,
            sequence_no: 3,
            effective_at: ts("2026-01-05T10:00:00Z")?,
            settlement_at: None,
            recorded_at: ts("2026-01-05T10:00:00Z")?,
            linked_journal_entry_id: None,
            account_id: acct("acct-a")?,
            instrument_id: inst("ETF-U")?,
            currency: usd_code()?,
            payload: PositionEventPayload::SellFill {
                quantity: qty("1.000000")?,
                proceeds: usd("100.00")?,
                fees: usd("0.00")?,
                method: LotSelectionMethod::Fifo,
                specific_lot_ids: vec![],
            },
        },
    ];
    assert!(matches!(
        replay_positions(&events2, &policy),
        Err(AccountingError::LotHeld { .. })
    ));
    Ok(())
}

#[test]
fn duplicate_event_id_and_invalid_split_ratio_and_oversell_rejected() -> TestResult {
    let policy = default_policy()?;
    let e1 = buy_event(
        "dup",
        1,
        "2026-01-01T10:00:00Z",
        "acct-a",
        "ETF-A",
        "lot-1",
        "5.000000",
        Some("500.00"),
        "0.00",
    )?;
    assert!(matches!(
        replay_positions(&[e1.clone(), e1.clone()], &policy),
        Err(AccountingError::DuplicateEventId(_))
    ));

    let bad_split = PositionEvent {
        event_id: "e2".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 2,
        effective_at: ts("2026-01-02T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-02T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-a")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::Split {
            numerator: 0,
            denominator: 2,
            cash_in_lieu: usd("0.00")?,
            fractional_share_policy: RoundingMode::HalfEven,
        },
    };
    assert!(matches!(
        replay_positions(&[e1.clone(), bad_split], &policy),
        Err(AccountingError::InvalidSplitRatio)
    ));

    let oversell = PositionEvent {
        event_id: "e3".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 2,
        effective_at: ts("2026-01-02T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-02T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-a")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::SellFill {
            quantity: qty("6.000000")?,
            proceeds: usd("600.00")?,
            fees: usd("0.00")?,
            method: LotSelectionMethod::Fifo,
            specific_lot_ids: vec![],
        },
    };
    assert!(matches!(
        replay_positions(&[e1.clone(), oversell], &policy),
        Err(AccountingError::InsufficientPosition { .. })
    ));

    assert_eq!(hash_position_event(&e1)?, hash_position_event(&e1)?);
    assert_eq!(ProjectionViewMode::parse("raw")?, ProjectionViewMode::Raw);
    Ok(())
}

#[test]
fn review_findings_regression_guards() -> TestResult {
    let policy = default_policy()?;
    let eur =
        |s: &str| -> Result<Money, Box<dyn std::error::Error>> { Ok(Money::new(s, "EUR", 2)?) };

    // #1: Foreign currency fees / cash-in-lieu / distribution / transfer lot basis rejected
    let bad_fee = PositionEvent {
        event_id: "rf-fee".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 1,
        effective_at: ts("2026-01-01T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-01T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-a")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::BuyFill {
            lot_id: "rf-lot-1".to_owned(),
            quantity: qty("1.000000")?,
            total_cost_basis: Some(usd("100.00")?),
            fees: eur("1.00")?,
            tax_term_origin: None,
            hold_flag: LotHoldFlag::None,
        },
    };
    assert!(matches!(
        replay_positions(&[bad_fee], &policy),
        Err(AccountingError::CurrencyMismatch { .. })
    ));

    let base_buy = buy_event(
        "rf-b1",
        1,
        "2026-01-01T10:00:00Z",
        "acct-a",
        "ETF-A",
        "rf-lot-a",
        "1.000000",
        Some("100.00"),
        "0.00",
    )?;

    // #1: SellFill fees currency mismatch reports actual EUR currency
    let bad_sell_fee = PositionEvent {
        event_id: "rf-sf".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 2,
        effective_at: ts("2026-01-02T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-02T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-a")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::SellFill {
            quantity: qty("1.000000")?,
            proceeds: usd("110.00")?,
            fees: eur("1.00")?,
            method: LotSelectionMethod::Fifo,
            specific_lot_ids: vec![],
        },
    };
    assert_eq!(
        replay_positions(&[base_buy.clone(), bad_sell_fee], &policy),
        Err(AccountingError::CurrencyMismatch {
            expected: usd_code()?,
            actual: CurrencyCode::parse("EUR")?,
        })
    );

    // #2: Cross-account SetLotHold rejected fail-closed
    let cross_hold = PositionEvent {
        event_id: "rf-hold".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 2,
        effective_at: ts("2026-01-02T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-02T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-other")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::SetLotHold {
            lot_id: "rf-lot-a".to_owned(),
            hold_flag: LotHoldFlag::DiscrepancyHold,
        },
    };
    assert!(matches!(
        replay_positions(&[base_buy.clone(), cross_hold], &policy),
        Err(AccountingError::LotNotFound(_))
    ));

    // #4: Duplicate unmatched transfer_id rejected
    let t1 = PositionEvent {
        event_id: "rf-t1".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 2,
        effective_at: ts("2026-01-02T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-02T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-a")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::TransferOut {
            transfer_id: "dup-xfer".to_owned(),
            to_account_id: acct("acct-b")?,
            quantity: qty("0.500000")?,
            method: LotSelectionMethod::Fifo,
            specific_lot_ids: vec![],
        },
    };
    let t2 = PositionEvent {
        event_id: "rf-t2".to_owned(),
        sequence_no: 3,
        ..t1.clone()
    };
    assert!(matches!(
        replay_positions(&[base_buy.clone(), t1, t2], &policy),
        Err(AccountingError::TransferMismatch { .. })
    ));

    // #5: Withholding > gross distribution rejected before creating lot/cash
    let bad_dist = PositionEvent {
        event_id: "rf-d".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 2,
        effective_at: ts("2026-01-02T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-02T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-a")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::Distribution {
            kind: DistributionKind::ReinvestedDistribution,
            gross_amount: usd("10.00")?,
            withholding: usd("15.00")?,
            reinvested_lot_id: Some("lot-bad".to_owned()),
            reinvested_quantity: Some(qty("1.000000")?),
        },
    };
    assert!(matches!(
        replay_positions(&[base_buy.clone(), bad_dist], &policy),
        Err(AccountingError::NonPositiveAmount)
    ));

    // #7: Reverse split rounding lot qty to zero closes the lot cleanly (no stranded basis)
    let tiny_buy = buy_event(
        "rf-tiny",
        1,
        "2026-01-01T10:00:00Z",
        "acct-a",
        "ETF-Z",
        "lot-tiny",
        "0.000001",
        Some("10.00"),
        "0.00",
    )?;
    let rev_split = PositionEvent {
        event_id: "rf-rs".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 2,
        effective_at: ts("2026-01-02T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-02T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-a")?,
        instrument_id: inst("ETF-Z")?,
        currency: usd_code()?,
        payload: PositionEventPayload::Split {
            numerator: 1,
            denominator: 1000,
            cash_in_lieu: usd("9.99")?,
            fractional_share_policy: RoundingMode::HalfEven,
        },
    };
    let res_rs = replay_positions(&[tiny_buy, rev_split], &policy)?;
    verify_replay_conservation(&res_rs)?;
    assert_eq!(res_rs.lots[0].status, LotStatus::Closed);
    assert_eq!(
        res_rs.lots[0].cost_basis_remaining.to_decimal_string(),
        "0.00"
    );
    assert_eq!(
        res_rs.lots[0].cost_basis_closed.to_decimal_string(),
        "10.00"
    );

    // #6: verify_replay_conservation rejects orphaned open lots with dropped position
    let mut tampered = replay_positions(std::slice::from_ref(&base_buy), &policy)?;
    tampered.positions.clear();
    assert!(matches!(
        verify_replay_conservation(&tampered),
        Err(AccountingError::InvalidField { .. })
    ));

    // Robin #3: Paired TransferIn with forged transferred_from_lot_id is rejected
    let tx_out = PositionEvent {
        event_id: "rf-txo".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 2,
        effective_at: ts("2026-01-02T10:00:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-02T10:00:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-a")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::TransferOut {
            transfer_id: "prov-xfer".to_owned(),
            to_account_id: acct("acct-b")?,
            quantity: qty("1.000000")?,
            method: LotSelectionMethod::Fifo,
            specific_lot_ids: vec![],
        },
    };
    let tx_in_forged = PositionEvent {
        event_id: "rf-txi-bad".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 3,
        effective_at: ts("2026-01-02T10:05:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-02T10:05:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-b")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::TransferIn {
            transfer_id: "prov-xfer".to_owned(),
            from_account_id: acct("acct-a")?,
            transferred_lots: vec![TransferredLot {
                lot_id: "lot-b-bad".to_owned(),
                transferred_from_lot_id: Some("forged-lot-id".to_owned()),
                acquired_at: ts("2026-01-01T10:00:00Z")?,
                quantity: qty("1.000000")?,
                cost_basis: usd("100.00")?,
                hold_flag: LotHoldFlag::None,
            }],
        },
    };
    assert!(matches!(
        replay_positions(&[base_buy.clone(), tx_out.clone(), tx_in_forged], &policy),
        Err(AccountingError::TransferMismatch { .. })
    ));

    let tx_in_ok = PositionEvent {
        event_id: "rf-txi-ok".to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: 3,
        effective_at: ts("2026-01-02T10:05:00Z")?,
        settlement_at: None,
        recorded_at: ts("2026-01-02T10:05:00Z")?,
        linked_journal_entry_id: None,
        account_id: acct("acct-b")?,
        instrument_id: inst("ETF-A")?,
        currency: usd_code()?,
        payload: PositionEventPayload::TransferIn {
            transfer_id: "prov-xfer".to_owned(),
            from_account_id: acct("acct-a")?,
            transferred_lots: vec![TransferredLot {
                lot_id: "lot-b-ok".to_owned(),
                transferred_from_lot_id: Some("rf-lot-a".to_owned()),
                acquired_at: ts("2026-01-01T10:00:00Z")?,
                quantity: qty("1.000000")?,
                cost_basis: usd("100.00")?,
                hold_flag: LotHoldFlag::None,
            }],
        },
    };
    let ok_tx = replay_positions(&[base_buy, tx_out, tx_in_ok], &policy)?;
    let dst_lot = ok_tx
        .lots
        .iter()
        .find(|l| l.lot_id == "lot-b-ok")
        .ok_or("missing lot-b-ok")?;
    assert_eq!(dst_lot.adjustment_chain, vec!["rf-txo", "rf-txi-ok"]);

    Ok(())
}

proptest! {
    #[test]
    fn prop_buy_partial_sells_split_conserve_quantity_and_basis(
        buy_units in 1i64..=100_000i64,
        basis_cents in 1i64..=10_000_000i64,
        sell_frac_1 in 0i64..=50i64,
        sell_frac_2 in 0i64..=50i64,
        split_num in 1u64..=5u64,
    ) {
        let sell_1 = (buy_units * sell_frac_1) / 100;
        let sell_2 = (buy_units * sell_frac_2) / 100;
        let Ok(policy) = default_policy() else {
            prop_assert!(false, "default policy must build");
            return Ok(());
        };
        let Ok(b1) = buy_event(
            "b1",
            1,
            "2026-01-01T10:00:00Z",
            "acct-p",
            "ETF-P",
            "lot-p1",
            &format!("{buy_units}.000000"),
            Some(&format!("{}.{:02}", basis_cents / 100, basis_cents % 100)),
            "0.00",
        ) else {
            prop_assert!(false, "buy event must build");
            return Ok(());
        };
        let mut events = vec![b1];
        if sell_1 > 0
            && let (Ok(effective_at), Ok(account_id), Ok(instrument_id), Ok(currency), Ok(quantity), Ok(proceeds), Ok(fees)) = (
                ts("2026-01-02T10:00:00Z"),
                acct("acct-p"),
                inst("ETF-P"),
                usd_code(),
                qty(&format!("{sell_1}.000000")),
                usd("100.00"),
                usd("0.00"),
            )
        {
            events.push(PositionEvent {
                event_id: "s1".to_owned(),
                environment: LedgerEnvironment::Research,
                sequence_no: 2,
                effective_at,
                settlement_at: None,
                recorded_at: effective_at,
                linked_journal_entry_id: None,
                account_id,
                instrument_id,
                currency,
                payload: PositionEventPayload::SellFill {
                    quantity,
                    proceeds,
                    fees,
                    method: LotSelectionMethod::Fifo,
                    specific_lot_ids: vec![],
                },
            });
        }
        if sell_2 > 0
            && let (Ok(effective_at), Ok(account_id), Ok(instrument_id), Ok(currency), Ok(quantity), Ok(proceeds), Ok(fees)) = (
                ts("2026-01-03T10:00:00Z"),
                acct("acct-p"),
                inst("ETF-P"),
                usd_code(),
                qty(&format!("{sell_2}.000000")),
                usd("100.00"),
                usd("0.00"),
            )
        {
            events.push(PositionEvent {
                event_id: "s2".to_owned(),
                environment: LedgerEnvironment::Research,
                sequence_no: 3,
                effective_at,
                settlement_at: None,
                recorded_at: effective_at,
                linked_journal_entry_id: None,
                account_id,
                instrument_id,
                currency,
                payload: PositionEventPayload::SellFill {
                    quantity,
                    proceeds,
                    fees,
                    method: LotSelectionMethod::Fifo,
                    specific_lot_ids: vec![],
                },
            });
        }
        if let (Ok(effective_at), Ok(account_id), Ok(instrument_id), Ok(currency), Ok(cash_in_lieu)) = (
            ts("2026-01-04T10:00:00Z"),
            acct("acct-p"),
            inst("ETF-P"),
            usd_code(),
            usd("0.00"),
        ) {
            events.push(PositionEvent {
                event_id: "sp1".to_owned(),
                environment: LedgerEnvironment::Research,
                sequence_no: 4,
                effective_at,
                settlement_at: None,
                recorded_at: effective_at,
                linked_journal_entry_id: None,
                account_id,
                instrument_id,
                currency,
                payload: PositionEventPayload::Split {
                    numerator: split_num,
                    denominator: 1,
                    cash_in_lieu,
                    fractional_share_policy: RoundingMode::HalfEven,
                },
            });
        }

        let r1 = replay_positions(&events, &policy);
        let mut reversed = events;
        reversed.reverse();
        let r2 = replay_positions(&reversed, &policy);

        if let (Ok(res1), Ok(res2)) = (r1, r2) {
            prop_assert!(verify_replay_conservation(&res1).is_ok());
            prop_assert!(compare_replay_results(&res1, &res2));
            let expected_qty = (buy_units - sell_1 - sell_2) * (split_num as i64);
            prop_assert_eq!(
                res1.positions[0].quantity.to_decimal_string(),
                format!("{expected_qty}.000000")
            );
        } else {
            prop_assert!(false, "replay failed for valid bounded sequence");
        }
    }
}
