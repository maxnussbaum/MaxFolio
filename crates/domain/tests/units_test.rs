use maxfolio_domain::{
    CurrencyCode, DomainError, FixedDecimal, MAX_SCALE, Money, Quantity, RoundedMoney,
    RoundedQuantity, RoundingMode, RoundingPolicy,
};
use proptest::prelude::*;

type TestResult = Result<(), Box<dyn std::error::Error>>;

const DECIMAL_MAX: &str = "79228162514264337593543950335";
const DECIMAL_MIN: &str = "-79228162514264337593543950335";

#[test]
fn max_scale_is_twelve() {
    assert_eq!(MAX_SCALE, 12);
}

#[test]
fn currency_code_accepts_valid_three_letter_ascii_uppercase() -> TestResult {
    for code in ["USD", "EUR", "GBP", "JPY", "CHF"] {
        let parsed = CurrencyCode::parse(code)?;
        assert_eq!(parsed.as_str(), code);
    }
    Ok(())
}

#[test]
fn currency_code_rejects_invalid_inputs() {
    for invalid in [
        "", "usd", "UsD", "US", "USDD", "US1", "123", "U$D", " USD", "USD ", "ÜSD", "€UR",
    ] {
        let err = CurrencyCode::parse(invalid);
        assert!(
            matches!(err, Err(DomainError::InvalidCurrency(_))),
            "expected InvalidCurrency for {invalid:?}, got {err:?}"
        );
    }
}

#[test]
fn rounding_mode_round_trips_and_rejects_invalid_names() -> TestResult {
    let modes = [
        RoundingMode::HalfEven,
        RoundingMode::HalfUp,
        RoundingMode::TowardZero,
        RoundingMode::Floor,
        RoundingMode::Ceil,
    ];
    for mode in modes {
        let parsed = RoundingMode::parse(mode.as_str())?;
        assert_eq!(parsed, mode);
    }
    for invalid in ["", "   ", "unknown", "bankers"] {
        let err = RoundingMode::parse(invalid);
        assert!(
            matches!(err, Err(DomainError::InvalidRoundingPolicy(_))),
            "expected InvalidRoundingPolicy for {invalid:?}, got {err:?}"
        );
    }
    Ok(())
}

#[test]
fn rounding_policy_rejects_invalid_version_and_scale() {
    for version in ["", "   ", "\t\n"] {
        let err = RoundingPolicy::new(version, RoundingMode::HalfEven, 2);
        assert!(
            matches!(err, Err(DomainError::InvalidRoundingPolicy(_))),
            "expected InvalidRoundingPolicy for version {version:?}, got {err:?}"
        );
    }
    for scale in [13u8, 255u8] {
        let err = RoundingPolicy::new("v1", RoundingMode::HalfEven, scale);
        assert!(
            matches!(
                err,
                Err(DomainError::InvalidScale {
                    scale: s,
                    max_scale: MAX_SCALE
                }) if s == scale
            ),
            "expected InvalidScale for scale {scale}, got {err:?}"
        );
    }
}

#[test]
fn fixed_decimal_valid_parse_and_negative_zero_normalization() -> TestResult {
    let cases = [
        ("0", 0, "0"),
        ("-0", 0, "0"),
        ("0", 2, "0.00"),
        ("-0.00", 2, "0.00"),
        ("123.4", 2, "123.40"),
        ("123.45", 2, "123.45"),
        ("-123.45", 2, "-123.45"),
        ("0.000000000001", MAX_SCALE, "0.000000000001"),
    ];
    for (raw, scale, expected) in cases {
        let value = FixedDecimal::parse(raw, scale)?;
        assert_eq!(value.scale(), scale);
        assert_eq!(value.to_decimal_string(), expected);
    }
    Ok(())
}

#[test]
fn fixed_decimal_rejects_invalid_scale() {
    for scale in [13u8, 255u8] {
        let err = FixedDecimal::parse("1", scale);
        assert!(
            matches!(
                err,
                Err(DomainError::InvalidScale {
                    scale: s,
                    max_scale: MAX_SCALE
                }) if s == scale
            ),
            "expected InvalidScale for scale {scale}, got {err:?}"
        );
    }
}

#[test]
fn fixed_decimal_rejects_excess_fractional_digits_without_implicit_rounding() {
    let err = FixedDecimal::parse("1.234", 2);
    assert!(
        matches!(
            err,
            Err(DomainError::PrecisionExceeded {
                value_scale: 3,
                allowed_scale: 2
            })
        ),
        "expected PrecisionExceeded, got {err:?}"
    );

    let err_max = FixedDecimal::parse("0.0000000000001", MAX_SCALE);
    assert!(
        matches!(
            err_max,
            Err(DomainError::PrecisionExceeded {
                value_scale: 13,
                allowed_scale: MAX_SCALE
            })
        ),
        "expected PrecisionExceeded at MAX_SCALE, got {err_max:?}"
    );
}

#[test]
fn fixed_decimal_rejects_malformed_strings() {
    for invalid in [
        "", "   ", "1e-5", "1E5", "+1.23", " 1.23", "1.23 ", "1.2.3", ".5", "5.", "abc", "NaN",
        "inf", "-inf",
    ] {
        let err = FixedDecimal::parse(invalid, 2);
        assert!(
            matches!(err, Err(DomainError::InvalidDecimal(_))),
            "expected InvalidDecimal for {invalid:?}, got {err:?}"
        );
    }
}

#[test]
fn fixed_decimal_checked_arithmetic_and_overflow() -> TestResult {
    let a = FixedDecimal::parse("0.10", 2)?;
    let b = FixedDecimal::parse("0.20", 2)?;
    assert_eq!(a.checked_add(&b)?.to_decimal_string(), "0.30");
    assert_eq!(b.checked_sub(&a)?.to_decimal_string(), "0.10");

    let c = FixedDecimal::parse("0.200", 3)?;
    assert!(matches!(
        a.checked_add(&c),
        Err(DomainError::ScaleMismatch { left: 2, right: 3 })
    ));
    assert!(matches!(
        a.checked_sub(&c),
        Err(DomainError::ScaleMismatch { left: 2, right: 3 })
    ));

    let max = FixedDecimal::parse(DECIMAL_MAX, 0)?;
    let min = FixedDecimal::parse(DECIMAL_MIN, 0)?;
    let one = FixedDecimal::parse("1", 0)?;
    assert!(matches!(max.checked_add(&one), Err(DomainError::Overflow)));
    assert!(matches!(min.checked_sub(&one), Err(DomainError::Overflow)));
    Ok(())
}

#[test]
fn fixed_decimal_rescale_widens_and_rejects_invalid_target_scale() -> TestResult {
    let value = FixedDecimal::parse("12.34", 2)?;
    let widened = value.rescale(4)?;
    assert_eq!(widened.scale(), 4);
    assert_eq!(widened.to_decimal_string(), "12.3400");

    assert!(matches!(
        value.rescale(13),
        Err(DomainError::InvalidScale {
            scale: 13,
            max_scale: MAX_SCALE
        })
    ));
    Ok(())
}

#[test]
fn rounding_modes_handle_midpoint_ties_and_conserve_residuals() -> TestResult {
    let cases = [
        // (mode, input, expected_rounded, expected_residual)
        (RoundingMode::HalfEven, "1.235", "1.24", "-0.005"),
        (RoundingMode::HalfEven, "-1.235", "-1.24", "0.005"),
        (RoundingMode::HalfEven, "1.225", "1.22", "0.005"),
        (RoundingMode::HalfEven, "-1.225", "-1.22", "-0.005"),
        (RoundingMode::HalfUp, "1.235", "1.24", "-0.005"),
        (RoundingMode::HalfUp, "-1.235", "-1.24", "0.005"),
        (RoundingMode::HalfUp, "1.225", "1.23", "-0.005"),
        (RoundingMode::HalfUp, "-1.225", "-1.23", "0.005"),
        (RoundingMode::TowardZero, "1.235", "1.23", "0.005"),
        (RoundingMode::TowardZero, "-1.235", "-1.23", "-0.005"),
        (RoundingMode::TowardZero, "1.225", "1.22", "0.005"),
        (RoundingMode::TowardZero, "-1.225", "-1.22", "-0.005"),
        (RoundingMode::Floor, "1.235", "1.23", "0.005"),
        (RoundingMode::Floor, "-1.235", "-1.24", "0.005"),
        (RoundingMode::Floor, "1.225", "1.22", "0.005"),
        (RoundingMode::Floor, "-1.225", "-1.23", "0.005"),
        (RoundingMode::Ceil, "1.235", "1.24", "-0.005"),
        (RoundingMode::Ceil, "-1.235", "-1.23", "-0.005"),
        (RoundingMode::Ceil, "1.225", "1.23", "-0.005"),
        (RoundingMode::Ceil, "-1.225", "-1.22", "-0.005"),
    ];

    for (mode, raw, expected_rounded, expected_residual) in cases {
        let orig = FixedDecimal::parse(raw, 3)?;
        let policy = RoundingPolicy::new("policy-v1", mode, 2)?;
        let (rounded, residual) = orig.round_with_policy(&policy)?;
        assert_eq!(
            rounded.to_decimal_string(),
            expected_rounded,
            "mode {mode:?} input {raw}"
        );
        assert_eq!(
            residual.to_decimal_string(),
            expected_residual,
            "mode {mode:?} input {raw}"
        );
        assert_eq!(rounded.scale(), 2);
        assert_eq!(residual.scale(), 3);
        let reconstructed = rounded.rescale(3)?.checked_add(&residual)?;
        assert_eq!(reconstructed.to_decimal_string(), orig.to_decimal_string());
    }
    Ok(())
}

#[test]
fn rounding_widening_rescale_produces_zero_residual() -> TestResult {
    let orig = FixedDecimal::parse("12.34", 2)?;
    let policy = RoundingPolicy::new("policy-widen", RoundingMode::HalfEven, 4)?;
    let (rounded, residual) = orig.round_with_policy(&policy)?;
    assert_eq!(rounded.scale(), 4);
    assert_eq!(rounded.to_decimal_string(), "12.3400");
    assert_eq!(residual.scale(), 2);
    assert_eq!(residual.to_decimal_string(), "0.00");
    Ok(())
}

#[test]
fn money_enforces_currency_and_scale_and_rounds_with_residual() -> TestResult {
    let usd_a = Money::new("10.125", "USD", 3)?;
    let usd_b = Money::new("2.375", "USD", 3)?;
    let eur = Money::new("10.125", "EUR", 3)?;
    let usd_scale2 = Money::new("1.00", "USD", 2)?;

    assert_eq!(usd_a.currency().as_str(), "USD");
    assert_eq!(usd_a.scale(), 3);
    assert_eq!(usd_a.checked_add(&usd_b)?.to_decimal_string(), "12.500");
    assert_eq!(usd_a.checked_sub(&usd_b)?.to_decimal_string(), "7.750");

    assert!(matches!(
        usd_a.checked_add(&eur),
        Err(DomainError::CurrencyMismatch { left, right })
            if left.as_str() == "USD" && right.as_str() == "EUR"
    ));
    assert!(matches!(
        usd_a.checked_sub(&eur),
        Err(DomainError::CurrencyMismatch { left, right })
            if left.as_str() == "USD" && right.as_str() == "EUR"
    ));
    assert!(matches!(
        usd_a.checked_add(&usd_scale2),
        Err(DomainError::ScaleMismatch { left: 3, right: 2 })
    ));

    let policy = RoundingPolicy::new("money-v1", RoundingMode::HalfEven, 2)?;
    let rounded: RoundedMoney = usd_a.round(&policy)?;
    assert_eq!(rounded.policy_version, "money-v1");
    assert_eq!(rounded.mode, RoundingMode::HalfEven);
    assert_eq!(rounded.value.currency().as_str(), "USD");
    assert_eq!(rounded.residual.currency().as_str(), "USD");
    assert_eq!(rounded.value.to_decimal_string(), "10.12");
    assert_eq!(rounded.residual.to_decimal_string(), "0.005");
    Ok(())
}

#[test]
fn quantity_enforces_scale_and_rounds_with_residual() -> TestResult {
    let q1 = Quantity::new("1.2345", 4)?;
    let q2 = Quantity::new("0.7655", 4)?;
    let q_scale2 = Quantity::new("1.00", 2)?;

    assert_eq!(q1.scale(), 4);
    assert_eq!(q1.checked_add(&q2)?.to_decimal_string(), "2.0000");
    assert_eq!(q1.checked_sub(&q2)?.to_decimal_string(), "0.4690");
    assert!(matches!(
        q1.checked_add(&q_scale2),
        Err(DomainError::ScaleMismatch { left: 4, right: 2 })
    ));

    let policy = RoundingPolicy::new("qty-v1", RoundingMode::TowardZero, 2)?;
    let rounded: RoundedQuantity = q1.round(&policy)?;
    assert_eq!(rounded.policy_version, "qty-v1");
    assert_eq!(rounded.mode, RoundingMode::TowardZero);
    assert_eq!(rounded.value.scale(), 2);
    assert_eq!(rounded.value.to_decimal_string(), "1.23");
    assert_eq!(rounded.residual.scale(), 4);
    assert_eq!(rounded.residual.to_decimal_string(), "0.0045");
    Ok(())
}

fn format_scaled(unscaled: i64, scale: u8) -> String {
    if scale == 0 {
        return unscaled.to_string();
    }
    let negative = unscaled < 0;
    let abs = unscaled.unsigned_abs().to_string();
    let scale_usize = usize::from(scale);
    let sign = if negative && unscaled != 0 { "-" } else { "" };
    if abs.len() <= scale_usize {
        let zeros = "0".repeat(scale_usize - abs.len());
        format!("{sign}0.{zeros}{abs}")
    } else {
        let split = abs.len() - scale_usize;
        format!("{sign}{}.{}", &abs[..split], &abs[split..])
    }
}

fn rounding_mode_strategy() -> impl Strategy<Value = RoundingMode> {
    prop_oneof![
        Just(RoundingMode::HalfEven),
        Just(RoundingMode::HalfUp),
        Just(RoundingMode::TowardZero),
        Just(RoundingMode::Floor),
        Just(RoundingMode::Ceil),
    ]
}

proptest! {
    #[test]
    fn prop_decimal_string_round_trip(
        unscaled in -1_000_000_000_000i64..=1_000_000_000_000i64,
        scale in 0u8..=MAX_SCALE,
    ) {
        let raw = format_scaled(unscaled, scale);
        let parsed = FixedDecimal::parse(&raw, scale)
            .map_err(|e| TestCaseError::fail(format!("parse failed: {e:?}")))?;
        let rendered = parsed.to_decimal_string();
        let reparsed = FixedDecimal::parse(&rendered, scale)
            .map_err(|e| TestCaseError::fail(format!("reparse failed: {e:?}")))?;
        prop_assert_eq!(parsed.scale(), scale);
        prop_assert_eq!(reparsed.to_decimal_string(), rendered);
    }

    #[test]
    fn prop_checked_add_commutative_and_sub_inverse(
        a_raw in -1_000_000_000i64..=1_000_000_000i64,
        b_raw in -1_000_000_000i64..=1_000_000_000i64,
        scale in 0u8..=MAX_SCALE,
    ) {
        let a_str = format_scaled(a_raw, scale);
        let b_str = format_scaled(b_raw, scale);

        let a = FixedDecimal::parse(&a_str, scale)
            .map_err(|e| TestCaseError::fail(format!("parse a failed: {e:?}")))?;
        let b = FixedDecimal::parse(&b_str, scale)
            .map_err(|e| TestCaseError::fail(format!("parse b failed: {e:?}")))?;

        let ab = a.checked_add(&b)
            .map_err(|e| TestCaseError::fail(format!("a+b failed: {e:?}")))?;
        let ba = b.checked_add(&a)
            .map_err(|e| TestCaseError::fail(format!("b+a failed: {e:?}")))?;
        prop_assert_eq!(ab.to_decimal_string(), ba.to_decimal_string());

        let restored = ab.checked_sub(&b)
            .map_err(|e| TestCaseError::fail(format!("(a+b)-b failed: {e:?}")))?;
        prop_assert_eq!(restored.to_decimal_string(), a.to_decimal_string());

        let ma = Money::new(&a_str, "USD", scale)
            .map_err(|e| TestCaseError::fail(format!("money a failed: {e:?}")))?;
        let mb = Money::new(&b_str, "USD", scale)
            .map_err(|e| TestCaseError::fail(format!("money b failed: {e:?}")))?;
        let mab = ma.checked_add(&mb)
            .map_err(|e| TestCaseError::fail(format!("money a+b failed: {e:?}")))?;
        let m_restored = mab.checked_sub(&mb)
            .map_err(|e| TestCaseError::fail(format!("money (a+b)-b failed: {e:?}")))?;
        prop_assert_eq!(m_restored.to_decimal_string(), ma.to_decimal_string());

        let qa = Quantity::new(&a_str, scale)
            .map_err(|e| TestCaseError::fail(format!("qty a failed: {e:?}")))?;
        let qb = Quantity::new(&b_str, scale)
            .map_err(|e| TestCaseError::fail(format!("qty b failed: {e:?}")))?;
        let qab = qa.checked_add(&qb)
            .map_err(|e| TestCaseError::fail(format!("qty a+b failed: {e:?}")))?;
        let q_restored = qab.checked_sub(&qb)
            .map_err(|e| TestCaseError::fail(format!("qty (a+b)-b failed: {e:?}")))?;
        prop_assert_eq!(q_restored.to_decimal_string(), qa.to_decimal_string());
    }

    #[test]
    fn prop_cross_currency_always_rejected(
        a_raw in -1_000_000i64..=1_000_000i64,
        b_raw in -1_000_000i64..=1_000_000i64,
        scale in 0u8..=MAX_SCALE,
    ) {
        let a_str = format_scaled(a_raw, scale);
        let b_str = format_scaled(b_raw, scale);
        let usd = Money::new(&a_str, "USD", scale)
            .map_err(|e| TestCaseError::fail(format!("usd failed: {e:?}")))?;
        let eur = Money::new(&b_str, "EUR", scale)
            .map_err(|e| TestCaseError::fail(format!("eur failed: {e:?}")))?;
        let add_mismatch = matches!(
            usd.checked_add(&eur),
            Err(DomainError::CurrencyMismatch { .. })
        );
        let sub_mismatch = matches!(
            usd.checked_sub(&eur),
            Err(DomainError::CurrencyMismatch { .. })
        );
        prop_assert!(add_mismatch);
        prop_assert!(sub_mismatch);
    }

    #[test]
    fn prop_rounding_conservation_all_modes(
        unscaled in -1_000_000_000i64..=1_000_000_000i64,
        orig_scale in 0u8..=MAX_SCALE,
        target_scale in 0u8..=MAX_SCALE,
        mode in rounding_mode_strategy(),
    ) {
        let raw = format_scaled(unscaled, orig_scale);
        let orig = FixedDecimal::parse(&raw, orig_scale)
            .map_err(|e| TestCaseError::fail(format!("parse failed: {e:?}")))?;
        let policy = RoundingPolicy::new("prop-v1", mode, target_scale)
            .map_err(|e| TestCaseError::fail(format!("policy failed: {e:?}")))?;
        let (rounded, residual) = orig.round_with_policy(&policy)
            .map_err(|e| TestCaseError::fail(format!("round failed: {e:?}")))?;

        prop_assert_eq!(rounded.scale(), target_scale);
        prop_assert_eq!(residual.scale(), orig_scale);

        if target_scale >= orig_scale {
            let widened = orig.rescale(target_scale)
                .map_err(|e| TestCaseError::fail(format!("rescale orig failed: {e:?}")))?;
            let zero = FixedDecimal::parse("0", orig_scale)
                .map_err(|e| TestCaseError::fail(format!("zero failed: {e:?}")))?;
            prop_assert_eq!(rounded.to_decimal_string(), widened.to_decimal_string());
            prop_assert_eq!(residual.to_decimal_string(), zero.to_decimal_string());
        } else {
            let widened_rounded = rounded.rescale(orig_scale)
                .map_err(|e| TestCaseError::fail(format!("rescale rounded failed: {e:?}")))?;
            let reconstructed = widened_rounded.checked_add(&residual)
                .map_err(|e| TestCaseError::fail(format!("reconstruct failed: {e:?}")))?;
            prop_assert_eq!(reconstructed.to_decimal_string(), orig.to_decimal_string());
        }
    }

    #[test]
    fn prop_from_i128_with_scale_matches_parse(
        unscaled in -1_000_000_000i64..=1_000_000_000i64,
        scale in 0u8..=MAX_SCALE,
    ) {
        let raw = format_scaled(unscaled, scale);
        let parsed = FixedDecimal::parse(&raw, scale)
            .map_err(|e| TestCaseError::fail(format!("parse failed: {e:?}")))?;
        let direct = FixedDecimal::from_i128_with_scale(i128::from(unscaled), scale)
            .map_err(|e| TestCaseError::fail(format!("from_i128_with_scale failed: {e:?}")))?;
        prop_assert_eq!(direct, parsed);
        prop_assert_eq!(direct.scale(), scale);
        prop_assert_eq!(direct.to_decimal_string(), parsed.to_decimal_string());
    }
}

#[test]
fn from_i128_with_scale_boundaries() -> Result<(), DomainError> {
    let pos = FixedDecimal::from_i128_with_scale(1234, 2)?;
    assert_eq!(pos.to_decimal_string(), "12.34");
    assert_eq!(pos.scale(), 2);

    let neg = FixedDecimal::from_i128_with_scale(-1234, 2)?;
    assert_eq!(neg.to_decimal_string(), "-12.34");
    assert!(neg.is_negative());

    let zero = FixedDecimal::from_i128_with_scale(0, 6)?;
    assert_eq!(zero.to_decimal_string(), "0.000000");
    assert!(zero.is_zero());
    assert!(!zero.is_negative());

    let max_scale = FixedDecimal::from_i128_with_scale(42, MAX_SCALE)?;
    assert_eq!(max_scale.scale(), MAX_SCALE);
    assert_eq!(max_scale.to_decimal_string(), "0.000000000042");

    assert_eq!(
        FixedDecimal::from_i128_with_scale(1, MAX_SCALE + 1),
        Err(DomainError::InvalidScale {
            scale: MAX_SCALE + 1,
            max_scale: MAX_SCALE,
        })
    );

    let max_mantissa: i128 = 79_228_162_514_264_337_593_543_950_335;
    assert!(FixedDecimal::from_i128_with_scale(max_mantissa, 0).is_ok());
    assert_eq!(
        FixedDecimal::from_i128_with_scale(max_mantissa + 1, 0),
        Err(DomainError::Overflow)
    );
    assert!(FixedDecimal::from_i128_with_scale(-max_mantissa, 0).is_ok());
    assert_eq!(
        FixedDecimal::from_i128_with_scale(-max_mantissa - 1, 0),
        Err(DomainError::Overflow)
    );
    assert_eq!(
        FixedDecimal::from_i128_with_scale(i128::MAX, 2),
        Err(DomainError::Overflow)
    );
    assert_eq!(
        FixedDecimal::from_i128_with_scale(i128::MIN, 2),
        Err(DomainError::Overflow)
    );
    Ok(())
}
