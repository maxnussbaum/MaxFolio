use maxfolio_accounting::kernels::{
    accumulate_side_i128, allocate_pro_rata_i128, balance_net_i128, divide_with_residual_i128,
    reduce_lot_i128, transfer_lot_i128,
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
}
