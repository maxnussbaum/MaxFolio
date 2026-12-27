use maxfolio_accounting::{
    AccountingError, BorrowingApproval, DistributionKind, LedgerEnvironment, LotSelectionMethod,
    PhysicalCashBalance, PhysicalPositionBalance, ResidualDistributionMode, SleeveAllocationWeight,
    SleeveFillIntent, VirtualAllocationPolicy, VirtualEventPayload, VirtualOwnershipEvent,
    allocate_across_sleeves, hash_virtual_event, replay_virtual_ownership,
    verify_virtual_reconciliation,
};
use maxfolio_domain::{
    CurrencyCode, FixedDecimal, InstrumentId, LedgerAccountId, Money, RoundingMode, SleeveId,
    Timestamp,
};
use proptest::prelude::*;

fn ts(nanos: i64) -> Timestamp {
    Timestamp::from_unix_nanos(i128::from(nanos)).unwrap_or_else(|_| {
        Timestamp::parse_rfc3339("2026-01-01T00:00:00Z").unwrap_or_else(|_| unreachable!())
    })
}

fn acct(raw: &str) -> Result<LedgerAccountId, AccountingError> {
    Ok(LedgerAccountId::parse(raw)?)
}

fn sleeve(raw: &str) -> Result<SleeveId, AccountingError> {
    Ok(SleeveId::parse(raw)?)
}

fn inst(raw: &str) -> Result<InstrumentId, AccountingError> {
    Ok(InstrumentId::parse(raw)?)
}

fn usd() -> Result<CurrencyCode, AccountingError> {
    Ok(CurrencyCode::parse("USD")?)
}

fn policy(mode: ResidualDistributionMode) -> Result<VirtualAllocationPolicy, AccountingError> {
    VirtualAllocationPolicy::new(
        "1",
        RoundingMode::HalfEven,
        2,
        6,
        mode,
        LotSelectionMethod::Fifo,
    )
}

fn weight(id: &str, w: &str) -> Result<SleeveAllocationWeight, AccountingError> {
    Ok(SleeveAllocationWeight {
        sleeve_id: sleeve(id)?,
        weight: w.to_owned(),
        weight_scale: 0,
    })
}

fn ev(
    event_id: &str,
    seq: u64,
    effective_nanos: i64,
    payload: VirtualEventPayload,
) -> Result<VirtualOwnershipEvent, AccountingError> {
    Ok(VirtualOwnershipEvent {
        event_id: event_id.to_owned(),
        environment: LedgerEnvironment::Research,
        sequence_no: seq,
        effective_at: ts(effective_nanos),
        recorded_at: ts(effective_nanos),
        linked_journal_entry_id: None,
        account_id: acct("acct_shared")?,
        currency: usd()?,
        payload,
    })
}

#[test]
fn internal_transfers_are_non_economic_non_taxable_and_reconcile() -> Result<(), AccountingError> {
    let pol = policy(ResidualDistributionMode::LargestRemainder)?;
    let events = vec![
        ev(
            "ev-dep-a",
            1,
            100,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("sleeve_a")?,
                amount: "1000.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-buy-a",
            2,
            200,
            VirtualEventPayload::NettedFillAllocation {
                physical_fill_id: "fill-1".to_owned(),
                instrument_id: inst("ETF_A")?,
                is_buy: true,
                filled_qty: "10.000000".to_owned(),
                quantity_scale: 6,
                total_notional: "500.00".to_owned(),
                total_fees: "1.00".to_owned(),
                money_scale: 2,
                intents: vec![SleeveFillIntent {
                    sleeve_id: sleeve("sleeve_a")?,
                    requested_qty: "10.000000".to_owned(),
                    quantity_scale: 6,
                    priority: 1,
                }],
                internally_netted_qty: "0.000000".to_owned(),
                borrowing_approvals: Vec::new(),
            },
        )?,
        ev(
            "ev-cash-xfer",
            3,
            300,
            VirtualEventPayload::CapitalTransfer {
                transfer_id: "cx-1".to_owned(),
                from_sleeve_id: sleeve("sleeve_a")?,
                to_sleeve_id: sleeve("sleeve_b")?,
                amount: "200.00".to_owned(),
                money_scale: 2,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-pos-xfer",
            4,
            400,
            VirtualEventPayload::PositionTransfer {
                transfer_id: "px-1".to_owned(),
                from_sleeve_id: sleeve("sleeve_a")?,
                to_sleeve_id: sleeve("sleeve_b")?,
                instrument_id: inst("ETF_A")?,
                quantity: "4.000000".to_owned(),
                quantity_scale: 6,
                basis_transferred: "200.40".to_owned(),
                money_scale: 2,
            },
        )?,
    ];

    let result = replay_virtual_ownership(&events, &pol)?;
    assert_eq!(result.event_count, 4);

    let cash_xfer_audit = result
        .audit_trail
        .iter()
        .find(|a| a.event_id == "ev-cash-xfer")
        .ok_or(AccountingError::Overflow)?;
    assert!(cash_xfer_audit.is_internal_transfer);
    assert!(!cash_xfer_audit.is_external_flow);
    assert!(!cash_xfer_audit.is_economic_pnl);
    assert!(!cash_xfer_audit.is_taxable_event);

    let pos_xfer_audit = result
        .audit_trail
        .iter()
        .find(|a| a.event_id == "ev-pos-xfer")
        .ok_or(AccountingError::Overflow)?;
    assert!(pos_xfer_audit.is_internal_transfer);
    assert!(!pos_xfer_audit.is_external_flow);
    assert!(!pos_xfer_audit.is_economic_pnl);
    assert!(!pos_xfer_audit.is_taxable_event);

    // Physical cash = 1000.00 - 501.00 = 499.00 (sleeve_a: 299.00, sleeve_b: 200.00)
    // Physical position = 10.000000 shares, basis 501.00 (sleeve_a: 6 / 300.60, sleeve_b: 4 / 200.40)
    verify_virtual_reconciliation(
        &result,
        &[PhysicalCashBalance {
            account_id: acct("acct_shared")?,
            currency: usd()?,
            balance: "499.00".to_owned(),
            money_scale: 2,
        }],
        &[PhysicalPositionBalance {
            account_id: acct("acct_shared")?,
            instrument_id: inst("ETF_A")?,
            currency: usd()?,
            quantity: "10.000000".to_owned(),
            quantity_scale: 6,
            cost_basis: "501.00".to_owned(),
            money_scale: 2,
        }],
        &pol,
    )?;

    // Deliberate mismatch must fail closed.
    let err = verify_virtual_reconciliation(
        &result,
        &[PhysicalCashBalance {
            account_id: acct("acct_shared")?,
            currency: usd()?,
            balance: "499.01".to_owned(),
            money_scale: 2,
        }],
        &[],
        &pol,
    );
    assert!(matches!(
        err,
        Err(AccountingError::ReconciliationMismatch { .. })
    ));

    // Event hashing is deterministic.
    assert_eq!(
        hash_virtual_event(&events[0])?,
        hash_virtual_event(&events[0])?
    );
    Ok(())
}

#[test]
fn borrowing_approval_enforced_fail_closed() -> Result<(), AccountingError> {
    let pol = policy(ResidualDistributionMode::LargestRemainder)?;
    let events_no_approval = vec![
        ev(
            "ev-dep",
            1,
            100,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("sleeve_a")?,
                amount: "100.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-xfer",
            2,
            200,
            VirtualEventPayload::CapitalTransfer {
                transfer_id: "cx-1".to_owned(),
                from_sleeve_id: sleeve("sleeve_a")?,
                to_sleeve_id: sleeve("sleeve_b")?,
                amount: "150.00".to_owned(),
                money_scale: 2,
                borrowing_approval: None,
            },
        )?,
    ];
    let err = replay_virtual_ownership(&events_no_approval, &pol);
    assert!(matches!(
        err,
        Err(AccountingError::BorrowingNotApproved { .. })
    ));

    // With explicit approval sufficient for 50.00 deficit: succeeds and tracks borrowed = 50.00
    let mut events_with_approval = events_no_approval.clone();
    events_with_approval[1].payload = VirtualEventPayload::CapitalTransfer {
        transfer_id: "cx-1".to_owned(),
        from_sleeve_id: sleeve("sleeve_a")?,
        to_sleeve_id: sleeve("sleeve_b")?,
        amount: "150.00".to_owned(),
        money_scale: 2,
        borrowing_approval: Some(BorrowingApproval {
            approval_id: "apr-1".to_owned(),
            sleeve_id: sleeve("sleeve_a")?,
            approved_by: "operator".to_owned(),
            currency: usd()?,
            max_borrowing: "50.00".to_owned(),
            money_scale: 2,
            expires_at: Some(ts(500)),
        }),
    };
    let result = replay_virtual_ownership(&events_with_approval, &pol)?;
    let a_cash = result
        .sleeve_cash
        .iter()
        .find(|c| c.sleeve_id.as_str() == "sleeve_a")
        .ok_or(AccountingError::Overflow)?;
    assert_eq!(a_cash.balance, "-50.00");
    assert_eq!(a_cash.borrowed, "50.00");

    // Expired approval fails closed
    events_with_approval[1].payload = VirtualEventPayload::CapitalTransfer {
        transfer_id: "cx-1".to_owned(),
        from_sleeve_id: sleeve("sleeve_a")?,
        to_sleeve_id: sleeve("sleeve_b")?,
        amount: "150.00".to_owned(),
        money_scale: 2,
        borrowing_approval: Some(BorrowingApproval {
            approval_id: "apr-exp".to_owned(),
            sleeve_id: sleeve("sleeve_a")?,
            approved_by: "operator".to_owned(),
            currency: usd()?,
            max_borrowing: "50.00".to_owned(),
            money_scale: 2,
            expires_at: Some(ts(150)),
        }),
    };
    assert!(replay_virtual_ownership(&events_with_approval, &pol).is_err());
    Ok(())
}

#[test]
fn reservations_and_residual_bucket_and_income_attribution() -> Result<(), AccountingError> {
    let pol = policy(ResidualDistributionMode::ResidualBucket)?;
    let events = vec![
        ev(
            "ev-dep-1",
            1,
            100,
            VirtualEventPayload::DistributionAttribution {
                distribution_id: "div-1".to_owned(),
                instrument_id: inst("ETF_A")?,
                distribution_kind: DistributionKind::CashDividend,
                gross_amount: "100.00".to_owned(),
                withholding: "0.00".to_owned(),
                money_scale: 2,
                weights: vec![weight("s1", "1")?, weight("s2", "1")?, weight("s3", "1")?],
            },
        )?,
        ev(
            "ev-res-1",
            2,
            200,
            VirtualEventPayload::ReserveFunds {
                reservation_id: "res-1".to_owned(),
                sleeve_id: sleeve("s1")?,
                amount: "60.00".to_owned(),
                money_scale: 2,
                physical_cash_ceiling: "100.00".to_owned(),
            },
        )?,
        ev(
            "ev-res-2",
            3,
            300,
            VirtualEventPayload::ReserveFunds {
                reservation_id: "res-2".to_owned(),
                sleeve_id: sleeve("s2")?,
                amount: "40.00".to_owned(),
                money_scale: 2,
                physical_cash_ceiling: "100.00".to_owned(),
            },
        )?,
    ];
    let result = replay_virtual_ownership(&events, &pol)?;
    assert_eq!(result.rounding_residuals.len(), 1);
    assert_eq!(result.rounding_residuals[0].amount, "0.01");

    // Physical cash = 33.33 * 3 + 0.01 residual = 100.00 exactly
    verify_virtual_reconciliation(
        &result,
        &[PhysicalCashBalance {
            account_id: acct("acct_shared")?,
            currency: usd()?,
            balance: "100.00".to_owned(),
            money_scale: 2,
        }],
        &[],
        &pol,
    )?;

    // Over-reservation fails closed
    let mut over = events.clone();
    over.push(ev(
        "ev-res-3",
        4,
        400,
        VirtualEventPayload::ReserveFunds {
            reservation_id: "res-3".to_owned(),
            sleeve_id: sleeve("s3")?,
            amount: "0.01".to_owned(),
            money_scale: 2,
            physical_cash_ceiling: "100.00".to_owned(),
        },
    )?);
    assert!(matches!(
        replay_virtual_ownership(&over, &pol),
        Err(AccountingError::ReservationExceeded { .. })
    ));
    Ok(())
}

#[test]
fn fee_interest_and_corporate_action_reconcile() -> Result<(), AccountingError> {
    let pol = policy(ResidualDistributionMode::LargestRemainder)?;
    let events = vec![
        ev(
            "ev-dep",
            1,
            100,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("a")?,
                amount: "1000.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-buy",
            2,
            200,
            VirtualEventPayload::NettedFillAllocation {
                physical_fill_id: "f1".to_owned(),
                instrument_id: inst("ETF_X")?,
                is_buy: true,
                filled_qty: "4.000000".to_owned(),
                quantity_scale: 6,
                total_notional: "400.00".to_owned(),
                total_fees: "0.00".to_owned(),
                money_scale: 2,
                intents: vec![SleeveFillIntent {
                    sleeve_id: sleeve("a")?,
                    requested_qty: "4.000000".to_owned(),
                    quantity_scale: 6,
                    priority: 1,
                }],
                internally_netted_qty: "0.000000".to_owned(),
                borrowing_approvals: Vec::new(),
            },
        )?,
        ev(
            "ev-fee",
            3,
            300,
            VirtualEventPayload::FeeAllocation {
                fee_id: "fee-1".to_owned(),
                total_amount: "10.00".to_owned(),
                money_scale: 2,
                weights: vec![weight("a", "1")?],
                borrowing_approvals: Vec::new(),
            },
        )?,
        ev(
            "ev-int",
            4,
            400,
            VirtualEventPayload::InterestMarginAttribution {
                entry_id: "int-1".to_owned(),
                is_expense: false,
                total_amount: "5.00".to_owned(),
                money_scale: 2,
                weights: vec![weight("a", "1")?],
                borrowing_approvals: Vec::new(),
            },
        )?,
        ev(
            "ev-split",
            5,
            500,
            VirtualEventPayload::CorporateActionAttribution {
                action_id: "sp-1".to_owned(),
                instrument_id: inst("ETF_X")?,
                numerator: 2,
                denominator: 1,
                cash_in_lieu: "1.25".to_owned(),
                money_scale: 2,
                weights: vec![weight("a", "1")?],
            },
        )?,
    ];
    let result = replay_virtual_ownership(&events, &pol)?;
    verify_virtual_reconciliation(
        &result,
        &[PhysicalCashBalance {
            account_id: acct("acct_shared")?,
            currency: usd()?,
            balance: "596.25".to_owned(),
            money_scale: 2,
        }],
        &[PhysicalPositionBalance {
            account_id: acct("acct_shared")?,
            instrument_id: inst("ETF_X")?,
            currency: usd()?,
            quantity: "8.000000".to_owned(),
            quantity_scale: 6,
            cost_basis: "400.00".to_owned(),
            money_scale: 2,
        }],
        &pol,
    )?;
    Ok(())
}

proptest! {
    #[test]
    fn prop_allocate_across_sleeves_order_independent_and_conserving(
        total_cents in 0i64..=100_000i64,
        w_a in 1i64..=500i64,
        w_b in 0i64..=500i64,
        w_c in 0i64..=500i64,
        mode_idx in 0u8..=2u8,
    ) {
        let mode = match mode_idx {
            0 => ResidualDistributionMode::LargestRemainder,
            1 => ResidualDistributionMode::LastSleeve,
            _ => ResidualDistributionMode::ResidualBucket,
        };
        let pol = policy(mode).map_err(|e| TestCaseError::fail(format!("{e}")))?;
        let ccy = usd().map_err(|e| TestCaseError::fail(format!("{e}")))?;
        let total = Money::from_parts(
            FixedDecimal::from_i128_with_scale(i128::from(total_cents), 2)
                .map_err(|e| TestCaseError::fail(format!("{e}")))?,
            ccy,
        );
        let ws1 = vec![
            weight("s_a", &w_a.to_string()).map_err(|e| TestCaseError::fail(format!("{e}")))?,
            weight("s_b", &w_b.to_string()).map_err(|e| TestCaseError::fail(format!("{e}")))?,
            weight("s_c", &w_c.to_string()).map_err(|e| TestCaseError::fail(format!("{e}")))?,
        ];
        let ws2 = vec![ws1[2].clone(), ws1[0].clone(), ws1[1].clone()];

        let (alloc1, res1) = allocate_across_sleeves(&total, &ws1, &pol)
            .map_err(|e| TestCaseError::fail(format!("{e}")))?;
        let (alloc2, res2) = allocate_across_sleeves(&total, &ws2, &pol)
            .map_err(|e| TestCaseError::fail(format!("{e}")))?;

        // Order-independent
        prop_assert_eq!(&alloc1, &alloc2);
        prop_assert_eq!(res1, res2);

        // Exact conservation
        let sum: i128 = alloc1
            .iter()
            .map(|(_, m)| {
                let d = rust_decimal::Decimal::from_str_exact(&m.to_decimal_string())
                    .unwrap_or(rust_decimal::Decimal::ZERO);
                d.mantissa() * 10i128.pow(2u32.saturating_sub(d.scale()))
            })
            .sum();
        let res_d = rust_decimal::Decimal::from_str_exact(&res1.to_decimal_string())
            .map_err(|e| TestCaseError::fail(format!("{e}")))?;
        let res_m = res_d.mantissa() * 10i128.pow(2u32.saturating_sub(res_d.scale()));
        prop_assert_eq!(sum + res_m, i128::from(total_cents));
    }
}

#[test]
fn regression_partial_netted_fill_uses_qty_shares_not_requested_qty() -> Result<(), AccountingError>
{
    let pol = policy(ResidualDistributionMode::LargestRemainder)?;
    let events = vec![
        ev(
            "ev-dep-a",
            1,
            100,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("sleeve_a")?,
                amount: "200.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-dep-b",
            2,
            101,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("sleeve_b")?,
                amount: "200.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-partial",
            3,
            200,
            VirtualEventPayload::NettedFillAllocation {
                physical_fill_id: "fill-p".to_owned(),
                instrument_id: inst("ETF_A")?,
                is_buy: true,
                filled_qty: "0.000001".to_owned(),
                quantity_scale: 6,
                total_notional: "100.00".to_owned(),
                total_fees: "1.00".to_owned(),
                money_scale: 2,
                intents: vec![
                    SleeveFillIntent {
                        sleeve_id: sleeve("sleeve_a")?,
                        requested_qty: "1.000000".to_owned(),
                        quantity_scale: 6,
                        priority: 1,
                    },
                    SleeveFillIntent {
                        sleeve_id: sleeve("sleeve_b")?,
                        requested_qty: "1.000000".to_owned(),
                        quantity_scale: 6,
                        priority: 1,
                    },
                ],
                internally_netted_qty: "0.500000".to_owned(),
                borrowing_approvals: Vec::new(),
            },
        )?,
    ];
    let result = replay_virtual_ownership(&events, &pol)?;
    let a_cash = result
        .sleeve_cash
        .iter()
        .find(|c| c.sleeve_id.as_str() == "sleeve_a")
        .ok_or(AccountingError::Overflow)?;
    let b_cash = result
        .sleeve_cash
        .iter()
        .find(|c| c.sleeve_id.as_str() == "sleeve_b")
        .ok_or(AccountingError::Overflow)?;
    // At quantity_scale 6, 0.000001 splits to [0.000001, 0.000000] via Hamilton tie-break.
    // sleeve_a gets the micro-share and pays full $101.00; sleeve_b gets 0 and pays $0.00.
    assert_eq!(a_cash.balance, "99.00");
    assert_eq!(b_cash.balance, "200.00");

    let audit = result
        .audit_trail
        .iter()
        .find(|a| a.event_id == "ev-partial")
        .ok_or(AccountingError::Overflow)?;
    assert_eq!(audit.internally_netted_qty.as_deref(), Some("0.500000"));
    Ok(())
}

#[test]
fn regression_positive_inflow_allowed_on_approved_negative_balance() -> Result<(), AccountingError>
{
    let pol = policy(ResidualDistributionMode::LargestRemainder)?;
    let events = vec![
        ev(
            "ev-dep-1",
            1,
            100,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("sleeve_a")?,
                amount: "100.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-wd",
            2,
            200,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("sleeve_a")?,
                amount: "150.00".to_owned(),
                money_scale: 2,
                is_deposit: false,
                borrowing_approval: Some(BorrowingApproval {
                    approval_id: "apr-1".to_owned(),
                    sleeve_id: sleeve("sleeve_a")?,
                    approved_by: "operator".to_owned(),
                    currency: usd()?,
                    max_borrowing: "50.00".to_owned(),
                    money_scale: 2,
                    expires_at: None,
                }),
            },
        )?,
        ev(
            "ev-repay",
            3,
            300,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("sleeve_a")?,
                amount: "10.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
    ];
    let result = replay_virtual_ownership(&events, &pol)?;
    let a_cash = result
        .sleeve_cash
        .iter()
        .find(|c| c.sleeve_id.as_str() == "sleeve_a")
        .ok_or(AccountingError::Overflow)?;
    assert_eq!(a_cash.balance, "-40.00");
    assert_eq!(a_cash.borrowed, "40.00");
    Ok(())
}

#[test]
fn regression_phantom_virtual_balances_fail_reconciliation() -> Result<(), AccountingError> {
    let pol = policy(ResidualDistributionMode::LargestRemainder)?;
    let events = vec![ev(
        "ev-dep",
        1,
        100,
        VirtualEventPayload::ExternalCashFlow {
            sleeve_id: sleeve("sleeve_a")?,
            amount: "100.00".to_owned(),
            money_scale: 2,
            is_deposit: true,
            borrowing_approval: None,
        },
    )?];
    let result = replay_virtual_ownership(&events, &pol)?;
    let err = verify_virtual_reconciliation(&result, &[], &[], &pol);
    assert!(matches!(
        err,
        Err(AccountingError::ReconciliationMismatch { .. })
    ));
    Ok(())
}

#[test]
fn regression_corporate_action_splits_all_holding_sleeves() -> Result<(), AccountingError> {
    let pol = policy(ResidualDistributionMode::LargestRemainder)?;
    let events = vec![
        ev(
            "ev-dep-a",
            1,
            100,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("a")?,
                amount: "1000.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-dep-b",
            2,
            101,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("b")?,
                amount: "1000.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-buy",
            3,
            200,
            VirtualEventPayload::NettedFillAllocation {
                physical_fill_id: "f1".to_owned(),
                instrument_id: inst("ETF_Z")?,
                is_buy: true,
                filled_qty: "10.000000".to_owned(),
                quantity_scale: 6,
                total_notional: "1000.00".to_owned(),
                total_fees: "0.00".to_owned(),
                money_scale: 2,
                intents: vec![
                    SleeveFillIntent {
                        sleeve_id: sleeve("a")?,
                        requested_qty: "5.000000".to_owned(),
                        quantity_scale: 6,
                        priority: 1,
                    },
                    SleeveFillIntent {
                        sleeve_id: sleeve("b")?,
                        requested_qty: "5.000000".to_owned(),
                        quantity_scale: 6,
                        priority: 1,
                    },
                ],
                internally_netted_qty: "0.000000".to_owned(),
                borrowing_approvals: Vec::new(),
            },
        )?,
        // Intentionally omit sleeve "b" from weights: both holding sleeves must still split!
        ev(
            "ev-split",
            4,
            300,
            VirtualEventPayload::CorporateActionAttribution {
                action_id: "sp-2".to_owned(),
                instrument_id: inst("ETF_Z")?,
                numerator: 2,
                denominator: 1,
                cash_in_lieu: "0.00".to_owned(),
                money_scale: 2,
                weights: vec![weight("a", "1")?],
            },
        )?,
    ];
    let result = replay_virtual_ownership(&events, &pol)?;
    let a_pos = result
        .sleeve_positions
        .iter()
        .find(|p| p.sleeve_id.as_str() == "a")
        .ok_or(AccountingError::Overflow)?;
    let b_pos = result
        .sleeve_positions
        .iter()
        .find(|p| p.sleeve_id.as_str() == "b")
        .ok_or(AccountingError::Overflow)?;
    assert_eq!(a_pos.quantity, "10.000000");
    assert_eq!(b_pos.quantity, "10.000000");
    Ok(())
}

#[test]
fn regression_reserve_on_zero_cash_sleeve_and_invalid_amounts() -> Result<(), AccountingError> {
    let pol = policy(ResidualDistributionMode::LargestRemainder)?;
    let events = vec![ev(
        "ev-res",
        1,
        100,
        VirtualEventPayload::ReserveFunds {
            reservation_id: "res-zero".to_owned(),
            sleeve_id: sleeve("s_zero")?,
            amount: "25.00".to_owned(),
            money_scale: 2,
            physical_cash_ceiling: "100.00".to_owned(),
        },
    )?];
    let result = replay_virtual_ownership(&events, &pol)?;
    let zero_row = result
        .sleeve_cash
        .iter()
        .find(|c| c.sleeve_id.as_str() == "s_zero")
        .ok_or(AccountingError::Overflow)?;
    assert_eq!(zero_row.balance, "0.00");
    assert_eq!(zero_row.reserved, "25.00");

    let non_pos = vec![ev(
        "ev-res-bad",
        1,
        100,
        VirtualEventPayload::ReserveFunds {
            reservation_id: "res-bad".to_owned(),
            sleeve_id: sleeve("s_zero")?,
            amount: "0.00".to_owned(),
            money_scale: 2,
            physical_cash_ceiling: "100.00".to_owned(),
        },
    )?];
    assert!(matches!(
        replay_virtual_ownership(&non_pos, &pol),
        Err(AccountingError::NonPositiveAmount)
    ));
    Ok(())
}

#[test]
fn regression_residual_bucket_netted_fill_buy_and_sell_conservation() -> Result<(), AccountingError>
{
    let pol = policy(ResidualDistributionMode::ResidualBucket)?;

    // Buy leaving a non-zero notional residual fails closed so cost basis never drifts.
    let buy_events = vec![
        ev(
            "ev-dep-1",
            1,
            100,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("s1")?,
                amount: "100.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-dep-2",
            2,
            101,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("s2")?,
                amount: "100.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-dep-3",
            3,
            102,
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id: sleeve("s3")?,
                amount: "100.00".to_owned(),
                money_scale: 2,
                is_deposit: true,
                borrowing_approval: None,
            },
        )?,
        ev(
            "ev-buy-res",
            4,
            200,
            VirtualEventPayload::NettedFillAllocation {
                physical_fill_id: "fb".to_owned(),
                instrument_id: inst("ETF_R")?,
                is_buy: true,
                filled_qty: "3.000000".to_owned(),
                quantity_scale: 6,
                total_notional: "100.00".to_owned(),
                total_fees: "0.00".to_owned(),
                money_scale: 2,
                intents: vec![
                    SleeveFillIntent {
                        sleeve_id: sleeve("s1")?,
                        requested_qty: "1.000000".to_owned(),
                        quantity_scale: 6,
                        priority: 1,
                    },
                    SleeveFillIntent {
                        sleeve_id: sleeve("s2")?,
                        requested_qty: "1.000000".to_owned(),
                        quantity_scale: 6,
                        priority: 1,
                    },
                    SleeveFillIntent {
                        sleeve_id: sleeve("s3")?,
                        requested_qty: "1.000000".to_owned(),
                        quantity_scale: 6,
                        priority: 1,
                    },
                ],
                internally_netted_qty: "0.000000".to_owned(),
                borrowing_approvals: Vec::new(),
            },
        )?,
    ];
    assert!(matches!(
        replay_virtual_ownership(&buy_events, &pol),
        Err(AccountingError::InvalidAllocationWeights { .. })
    ));

    // Sell with exact buy basis (99.00) and non-zero notional_res (0.01) & fee_res (0.01):
    // net residual = 0.01 - 0.01 = 0.00, proceeds sum = 99.00 == physical 99.00.
    let mut sell_events = buy_events[..3].to_vec();
    sell_events.push(ev(
        "ev-buy-exact",
        4,
        200,
        VirtualEventPayload::NettedFillAllocation {
            physical_fill_id: "fb-exact".to_owned(),
            instrument_id: inst("ETF_R")?,
            is_buy: true,
            filled_qty: "3.000000".to_owned(),
            quantity_scale: 6,
            total_notional: "99.00".to_owned(),
            total_fees: "0.00".to_owned(),
            money_scale: 2,
            intents: vec![
                SleeveFillIntent {
                    sleeve_id: sleeve("s1")?,
                    requested_qty: "1.000000".to_owned(),
                    quantity_scale: 6,
                    priority: 1,
                },
                SleeveFillIntent {
                    sleeve_id: sleeve("s2")?,
                    requested_qty: "1.000000".to_owned(),
                    quantity_scale: 6,
                    priority: 1,
                },
                SleeveFillIntent {
                    sleeve_id: sleeve("s3")?,
                    requested_qty: "1.000000".to_owned(),
                    quantity_scale: 6,
                    priority: 1,
                },
            ],
            internally_netted_qty: "0.000000".to_owned(),
            borrowing_approvals: Vec::new(),
        },
    )?);
    sell_events.push(ev(
        "ev-sell-res",
        5,
        300,
        VirtualEventPayload::NettedFillAllocation {
            physical_fill_id: "fs".to_owned(),
            instrument_id: inst("ETF_R")?,
            is_buy: false,
            filled_qty: "3.000000".to_owned(),
            quantity_scale: 6,
            total_notional: "100.00".to_owned(),
            total_fees: "1.00".to_owned(),
            money_scale: 2,
            intents: vec![
                SleeveFillIntent {
                    sleeve_id: sleeve("s1")?,
                    requested_qty: "1.000000".to_owned(),
                    quantity_scale: 6,
                    priority: 1,
                },
                SleeveFillIntent {
                    sleeve_id: sleeve("s2")?,
                    requested_qty: "1.000000".to_owned(),
                    quantity_scale: 6,
                    priority: 1,
                },
                SleeveFillIntent {
                    sleeve_id: sleeve("s3")?,
                    requested_qty: "1.000000".to_owned(),
                    quantity_scale: 6,
                    priority: 1,
                },
            ],
            internally_netted_qty: "0.000000".to_owned(),
            borrowing_approvals: Vec::new(),
        },
    )?);
    let result = replay_virtual_ownership(&sell_events, &pol)?;
    // Physical cash = 300.00 - 99.00 + 99.00 = 300.00 exactly.
    verify_virtual_reconciliation(
        &result,
        &[PhysicalCashBalance {
            account_id: acct("acct_shared")?,
            currency: usd()?,
            balance: "300.00".to_owned(),
            money_scale: 2,
        }],
        &[],
        &pol,
    )?;
    Ok(())
}
