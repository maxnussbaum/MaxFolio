//! Explicit FX quote conversion helper (direct multiplication only, no implicit division).

use maxfolio_domain::{CurrencyCode, FixedDecimal, Money, RoundingMode, RoundingPolicy};
use rust_decimal::{Decimal, RoundingStrategy};

use crate::types::AccountingError;

/// Explicit FX quote: `rate` units of `quote` currency per `1` unit of `base` currency.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct FxRate {
    base: CurrencyCode,
    quote: CurrencyCode,
    rate: FixedDecimal,
}

impl FxRate {
    pub fn new(
        base: CurrencyCode,
        quote: CurrencyCode,
        rate: FixedDecimal,
    ) -> Result<Self, AccountingError> {
        if base == quote {
            return Err(AccountingError::SameFxCurrency);
        }
        if rate.is_zero() {
            return Err(AccountingError::ZeroFxRate);
        }
        if rate.is_negative() {
            return Err(AccountingError::InvalidFxRate);
        }
        Ok(Self { base, quote, rate })
    }

    pub fn base(&self) -> CurrencyCode {
        self.base
    }

    pub fn quote(&self) -> CurrencyCode {
        self.quote
    }

    pub fn rate(&self) -> &FixedDecimal {
        &self.rate
    }
}

/// Result of converting a monetary amount via an explicit [`FxRate`] and [`RoundingPolicy`].
///
/// `residual_quote` is stored as an exact base-10 string with `residual_scale` so valid
/// inputs where `source_scale + rate_scale > MAX_SCALE` (up to scale 24) retain full
/// unrounded precision.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FxConversionResult {
    pub source: Money,
    pub target: Money,
    pub residual_quote: String,
    pub residual_scale: u8,
    pub rate: FxRate,
    pub policy_version: String,
    pub mode: RoundingMode,
}

const fn to_rounding_strategy(mode: RoundingMode) -> RoundingStrategy {
    match mode {
        RoundingMode::HalfEven => RoundingStrategy::MidpointNearestEven,
        RoundingMode::HalfUp => RoundingStrategy::MidpointAwayFromZero,
        RoundingMode::TowardZero => RoundingStrategy::ToZero,
        RoundingMode::Floor => RoundingStrategy::ToNegativeInfinity,
        RoundingMode::Ceil => RoundingStrategy::ToPositiveInfinity,
    }
}

/// Converts `source` (`base` currency) into `quote` currency by direct multiplication only.
///
/// Implicit division is intentionally disallowed: callers must supply an explicit inverse
/// rate when converting in the opposite direction. Rounding residuals are returned explicitly.
pub fn convert_fx(
    source: &Money,
    rate: &FxRate,
    policy: &RoundingPolicy,
) -> Result<FxConversionResult, AccountingError> {
    if source.currency() != rate.base {
        return Err(AccountingError::CurrencyMismatch {
            expected: rate.base,
            actual: source.currency(),
        });
    }

    let source_dec = Decimal::from_str_exact(&source.to_decimal_string())
        .map_err(|_| AccountingError::Overflow)?;
    let rate_dec = Decimal::from_str_exact(&rate.rate.to_decimal_string())
        .map_err(|_| AccountingError::Overflow)?;

    let exact_product = source_dec
        .checked_mul(rate_dec)
        .ok_or(AccountingError::Overflow)?;
    let product_scale = source
        .scale()
        .checked_add(rate.rate.scale())
        .ok_or(AccountingError::Overflow)?;
    let target_scale = policy.target_scale();

    let (rounded_dec, residual_dec, residual_scale) = if target_scale >= product_scale {
        let formatted_target = format!("{exact_product:.prec$}", prec = usize::from(target_scale));
        let target_fixed = FixedDecimal::parse(&formatted_target, target_scale)?;
        let zero_residual = Decimal::try_from_i128_with_scale(0, u32::from(product_scale))
            .map_err(|_| AccountingError::Overflow)?;
        (target_fixed, zero_residual, product_scale)
    } else {
        let rounded_raw = exact_product
            .round_dp_with_strategy(u32::from(target_scale), to_rounding_strategy(policy.mode()));
        let formatted_target = format!("{rounded_raw:.prec$}", prec = usize::from(target_scale));
        let target_fixed = FixedDecimal::parse(&formatted_target, target_scale)?;
        let residual_raw = exact_product
            .checked_sub(rounded_raw)
            .ok_or(AccountingError::Overflow)?;
        (target_fixed, residual_raw, product_scale)
    };

    let residual_quote = if residual_dec.is_zero() && residual_dec.is_sign_negative() {
        format!(
            "{:.prec$}",
            Decimal::ZERO,
            prec = usize::from(residual_scale)
        )
    } else {
        format!("{residual_dec:.prec$}", prec = usize::from(residual_scale))
    };

    Ok(FxConversionResult {
        source: *source,
        target: Money::from_parts(rounded_dec, rate.quote),
        residual_quote,
        residual_scale,
        rate: *rate,
        policy_version: policy.version().to_owned(),
        mode: policy.mode(),
    })
}
