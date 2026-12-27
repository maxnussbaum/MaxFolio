use maxfolio_accounting::kernels::{
    accumulate_side_i128, allocate_hamilton_i128, allocate_pro_rata_i128,
    allocate_with_residual_bucket_i128, balance_net_i128, check_borrowing_guard_i128,
    check_reservation_guard_i128, divide_with_residual_i128, reduce_lot_i128, transfer_lot_i128,
};
use maxfolio_accounting::{AccountingError, EntrySide, allocate_pro_rata_basis};
use maxfolio_domain::{CurrencyCode, FixedDecimal, Money, Quantity, RoundingMode};
use proptest::prelude::*;
use rust_decimal::{Decimal, RoundingStrategy};

fn rounding_mode_strategy() -> impl Strategy<Value = RoundingMode> {
    prop_oneof![
        Just(RoundingMode::HalfEven),
        Just(RoundingMode::HalfUp),
        Just(RoundingMode::TowardZero),
        Just(RoundingMode::Floor),
        Just(RoundingMode::Ceil),
    ]
}

fn to_strategy(mode: RoundingMode) -> RoundingStrategy {
    match mode {
        RoundingMode::HalfEven => RoundingStrategy::MidpointNearestEven,
        RoundingMode::HalfUp => RoundingStrategy::MidpointAwayFromZero,
        RoundingMode::TowardZero => RoundingStrategy::ToZero,
        RoundingMode::Floor => RoundingStrategy::ToNegativeInfinity,
        RoundingMode::Ceil => RoundingStrategy::ToPositiveInfinity,
    }
}

#[test]
fn accumulate_and_balance_rejects_non_positive_and_nets_zero() -> Result<(), AccountingError> {
    assert_eq!(
        accumulate_side_i128(0, 0, EntrySide::Debit, 0),
        Err(AccountingError::NonPositiveAmount)
    );
    assert_eq!(
        accumulate_side_i128(0, 0, EntrySide::Credit, -5),
        Err(AccountingError::NonPositiveAmount)
    );
    let (d, c) = accumulate_side_i128(0, 0, EntrySide::Debit, 100)?;
    let (d, c) = accumulate_side_i128(d, c, EntrySide::Credit, 40)?;
    let (d, c) = accumulate_side_i128(d, c, EntrySide::Credit, 60)?;
    assert_eq!(balance_net_i128(d, c)?, 0);
    Ok(())
}

#[test]
fn reduce_and_transfer_fail_closed_on_held_and_excess() {
    assert!(matches!(
        reduce_lot_i128(100, 1000, 50, true, RoundingMode::HalfEven),
        Err(AccountingError::LotHeld { .. })
    ));
    assert!(matches!(
        transfer_lot_i128(100, 1000, 0, 0, 50, true, RoundingMode::HalfEven),
        Err(AccountingError::LotHeld { .. })
    ));
    assert!(matches!(
        reduce_lot_i128(100, 1000, 101, false, RoundingMode::HalfEven),
        Err(AccountingError::InvalidField {
            field: "sell_qty",
            ..
        })
    ));
}

proptest! {
    #[test]
    fn prop_divide_with_residual_matches_rust_decimal(
        numerator in -10_000_000i64..=10_000_000i64,
        scale in 1u32..=4u32,
        mode in rounding_mode_strategy(),
    ) {
        let divisor = 10i128.pow(scale);
        let (q, r) = divide_with_residual_i128(i128::from(numerator), divisor, mode)
            .map_err(|e| TestCaseError::fail(format!("kernel failed: {e:?}")))?;
        prop_assert_eq!(q * divisor + r, i128::from(numerator));

        let dec = Decimal::try_from_i128_with_scale(i128::from(numerator), scale)
            .map_err(|e| TestCaseError::fail(format!("decimal failed: {e:?}")))?;
        let rounded_dec = dec.round_dp_with_strategy(0, to_strategy(mode));
        let expected_q = rounded_dec.mantissa() / 10i128.pow(rounded_dec.scale());
        prop_assert_eq!(q, expected_q);
    }

    #[test]
    fn prop_allocate_pro_rata_matches_production(
        total_cents in 0i64..=1_000_000i64,
        w1 in 0i64..=10_000i64,
        w2 in 0i64..=10_000i64,
        w3 in 0i64..=10_000i64,
        mode in rounding_mode_strategy(),
    ) {
        let mut out = [0i128; 3];
        allocate_pro_rata_i128(
            i128::from(total_cents),
            &[i128::from(w1), i128::from(w2), i128::from(w3)],
            &mut out,
            mode,
        ).map_err(|e| TestCaseError::fail(format!("kernel failed: {e:?}")))?;

        let ccy = CurrencyCode::parse("USD")
            .map_err(|e| TestCaseError::fail(format!("ccy failed: {e:?}")))?;
        let total = Money::from_parts(
            FixedDecimal::from_i128_with_scale(i128::from(total_cents), 2)
                .map_err(|e| TestCaseError::fail(format!("total failed: {e:?}")))?,
            ccy,
        );
        let weights = [
            Quantity::from_decimal(FixedDecimal::from_i128_with_scale(i128::from(w1), 0)
                .map_err(|e| TestCaseError::fail(format!("w1 failed: {e:?}")))?),
            Quantity::from_decimal(FixedDecimal::from_i128_with_scale(i128::from(w2), 0)
                .map_err(|e| TestCaseError::fail(format!("w2 failed: {e:?}")))?),
            Quantity::from_decimal(FixedDecimal::from_i128_with_scale(i128::from(w3), 0)
                .map_err(|e| TestCaseError::fail(format!("w3 failed: {e:?}")))?),
        ];
        let prod = allocate_pro_rata_basis(&total, &weights, mode)
            .map_err(|e| TestCaseError::fail(format!("prod failed: {e:?}")))?;

        for i in 0..3 {
            let expected = FixedDecimal::from_i128_with_scale(out[i], 2)
                .map_err(|e| TestCaseError::fail(format!("expected failed: {e:?}")))?;
            prop_assert_eq!(prod[i].amount(), &expected);
        }
    }

    #[test]
    fn prop_allocate_hamilton_conserves_exact_total(
        total in 0i64..=1_000_000i64,
        w1 in 0i64..=10_000i64,
        w2 in 0i64..=10_000i64,
        w3 in 0i64..=10_000i64,
    ) {
        let weights = [i128::from(w1), i128::from(w2), i128::from(w3)];
        let mut out = [0i128; 3];
        let residual = allocate_hamilton_i128(i128::from(total), &weights, &mut out)
            .map_err(|e| TestCaseError::fail(format!("hamilton failed: {e:?}")))?;
        let sum: i128 = out.iter().sum();
        if w1 == 0 && w2 == 0 && w3 == 0 {
            prop_assert_eq!(sum, 0);
            prop_assert_eq!(residual, i128::from(total));
        } else {
            prop_assert_eq!(sum, i128::from(total));
            prop_assert_eq!(residual, 0);
            for (slot, &w) in out.iter().zip(weights.iter()) {
                prop_assert!(*slot >= 0);
                if w == 0 {
                    prop_assert_eq!(*slot, 0);
                }
            }
        }
    }

    #[test]
    fn prop_allocate_residual_bucket_conserves_exact_total(
        total in 0i64..=1_000_000i64,
        w1 in 0i64..=10_000i64,
        w2 in 0i64..=10_000i64,
        w3 in 0i64..=10_000i64,
    ) {
        let weights = [i128::from(w1), i128::from(w2), i128::from(w3)];
        let mut out = [0i128; 3];
        let residual = allocate_with_residual_bucket_i128(i128::from(total), &weights, &mut out)
            .map_err(|e| TestCaseError::fail(format!("residual bucket failed: {e:?}")))?;
        let sum: i128 = out.iter().sum();
        prop_assert_eq!(sum + residual, i128::from(total));
        prop_assert!(residual >= 0);
        if w1 != 0 || w2 != 0 || w3 != 0 {
            prop_assert!(residual < 3);
        }
    }
}

#[test]
fn hamilton_tie_break_is_deterministic_by_index() -> Result<(), AccountingError> {
    let mut out = [0i128; 3];
    // 100 / 3 = 33 rem 1 -> index 0 wins tie
    let residual = allocate_hamilton_i128(100, &[1, 1, 1], &mut out)?;
    assert_eq!(out, [34, 33, 33]);
    assert_eq!(residual, 0);

    // 101 / 3 = 33 rem 2 -> indices 0 and 1 win tie
    let residual = allocate_hamilton_i128(101, &[1, 1, 1], &mut out)?;
    assert_eq!(out, [34, 34, 33]);
    assert_eq!(residual, 0);

    // Largest remainder strictly beats earlier index
    let residual = allocate_hamilton_i128(10, &[1, 2, 2], &mut out)?;
    // 10 * 1 / 5 = 2, 4, 4 exact
    assert_eq!(out, [2, 4, 4]);
    assert_eq!(residual, 0);

    let residual = allocate_hamilton_i128(1, &[1, 3, 2], &mut out)?;
    // 1/6, 3/6, 2/6 -> index 1 has largest remainder (3/6)
    assert_eq!(out, [0, 1, 0]);
    assert_eq!(residual, 0);
    Ok(())
}

#[test]
fn borrowing_and_reservation_guards_fail_closed() -> Result<(), AccountingError> {
    // Borrowing disallowed (limit = 0)
    assert!(check_borrowing_guard_i128(100, -101, 0).is_err());
    assert_eq!(check_borrowing_guard_i128(100, -100, 0)?, 0);
    // Borrowing allowed within limit
    assert_eq!(check_borrowing_guard_i128(100, -150, 50)?, -50);
    assert!(check_borrowing_guard_i128(100, -151, 50).is_err());
    // Negative approved limit rejected
    assert!(check_borrowing_guard_i128(100, 0, -1).is_err());

    // Reservation guard
    assert_eq!(check_reservation_guard_i128(500, 200, 300)?, 500);
    assert!(check_reservation_guard_i128(500, 200, 301).is_err());
    assert!(check_reservation_guard_i128(500, 200, 0).is_err());
    assert!(check_reservation_guard_i128(500, 200, -10).is_err());
    Ok(())
}
