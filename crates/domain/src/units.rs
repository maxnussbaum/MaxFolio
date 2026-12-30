//! Exact units, fixed-scale decimals, currencies, and explicit rounding policies.
//!
//! All types in this module are pure, deterministic, and independent from I/O,
//! clocks, providers, and floating-point arithmetic.

use std::fmt;
use std::str::FromStr;

use rust_decimal::{Decimal, RoundingStrategy};

/// Maximum supported fractional scale for [`FixedDecimal`], [`Money`], and [`Quantity`].
pub const MAX_SCALE: u8 = 12;

/// Domain validation and arithmetic error for unit and precision operations.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DomainError {
    InvalidCurrency(String),
    InvalidDecimal(String),
    InvalidScale {
        scale: u8,
        max_scale: u8,
    },
    PrecisionExceeded {
        value_scale: u8,
        allowed_scale: u8,
    },
    ScaleMismatch {
        left: u8,
        right: u8,
    },
    CurrencyMismatch {
        left: CurrencyCode,
        right: CurrencyCode,
    },
    InvalidRoundingPolicy(String),
    Overflow,
}

impl fmt::Display for DomainError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidCurrency(value) => write!(f, "invalid currency code: {value:?}"),
            Self::InvalidDecimal(value) => write!(f, "invalid decimal literal: {value:?}"),
            Self::InvalidScale { scale, max_scale } => {
                write!(f, "invalid scale {scale}: maximum allowed is {max_scale}")
            }
            Self::PrecisionExceeded {
                value_scale,
                allowed_scale,
            } => write!(
                f,
                "precision exceeded: value has scale {value_scale}, allowed scale is {allowed_scale}"
            ),
            Self::ScaleMismatch { left, right } => {
                write!(
                    f,
                    "scale mismatch: left has scale {left}, right has scale {right}"
                )
            }
            Self::CurrencyMismatch { left, right } => {
                write!(f, "currency mismatch: left is {left}, right is {right}")
            }
            Self::InvalidRoundingPolicy(reason) => {
                write!(f, "invalid rounding policy: {reason}")
            }
            Self::Overflow => write!(f, "decimal arithmetic overflow"),
        }
    }
}

impl std::error::Error for DomainError {}

/// ISO-style 3-letter ASCII uppercase currency code.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct CurrencyCode([u8; 3]);

impl CurrencyCode {
    /// Parses a strictly 3-byte ASCII uppercase currency code.
    pub fn parse(raw: &str) -> Result<Self, DomainError> {
        let bytes = raw.as_bytes();
        if bytes.len() != 3 || !bytes.iter().all(|b| b.is_ascii_uppercase()) {
            return Err(DomainError::InvalidCurrency(raw.to_string()));
        }
        Ok(Self([bytes[0], bytes[1], bytes[2]]))
    }

    /// Returns the currency code as a UTF-8 string slice.
    pub fn as_str(&self) -> &str {
        std::str::from_utf8(&self.0).unwrap_or_default()
    }
}

impl fmt::Display for CurrencyCode {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.as_str())
    }
}

impl serde::Serialize for CurrencyCode {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(self.as_str())
    }
}

impl<'de> serde::Deserialize<'de> for CurrencyCode {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let raw = String::deserialize(deserializer)?;
        Self::parse(&raw).map_err(serde::de::Error::custom)
    }
}

impl FromStr for CurrencyCode {
    type Err = DomainError;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        Self::parse(s)
    }
}

/// Supported explicit rounding modes.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RoundingMode {
    HalfEven,
    HalfUp,
    TowardZero,
    Floor,
    Ceil,
}

impl RoundingMode {
    /// Returns the canonical string identifier for this rounding mode.
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::HalfEven => "half_even",
            Self::HalfUp => "half_up",
            Self::TowardZero => "toward_zero",
            Self::Floor => "floor",
            Self::Ceil => "ceil",
        }
    }

    /// Parses a canonical rounding mode identifier.
    pub fn parse(raw: &str) -> Result<Self, DomainError> {
        match raw {
            "half_even" => Ok(Self::HalfEven),
            "half_up" => Ok(Self::HalfUp),
            "toward_zero" => Ok(Self::TowardZero),
            "floor" => Ok(Self::Floor),
            "ceil" => Ok(Self::Ceil),
            _ => Err(DomainError::InvalidRoundingPolicy(format!(
                "unknown rounding mode: {raw:?}"
            ))),
        }
    }

    const fn to_strategy(self) -> RoundingStrategy {
        match self {
            Self::HalfEven => RoundingStrategy::MidpointNearestEven,
            Self::HalfUp => RoundingStrategy::MidpointAwayFromZero,
            Self::TowardZero => RoundingStrategy::ToZero,
            Self::Floor => RoundingStrategy::ToNegativeInfinity,
            Self::Ceil => RoundingStrategy::ToPositiveInfinity,
        }
    }
}

/// Versioned, explicit rounding policy specifying mode and target fractional scale.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RoundingPolicy {
    version: String,
    mode: RoundingMode,
    target_scale: u8,
}

impl RoundingPolicy {
    /// Constructs a validated rounding policy.
    pub fn new(version: &str, mode: RoundingMode, target_scale: u8) -> Result<Self, DomainError> {
        if version.trim().is_empty() {
            return Err(DomainError::InvalidRoundingPolicy(
                "version must not be empty or whitespace".to_string(),
            ));
        }
        validate_scale(target_scale)?;
        Ok(Self {
            version: version.to_string(),
            mode,
            target_scale,
        })
    }

    /// Returns the policy version identifier.
    pub fn version(&self) -> &str {
        &self.version
    }

    /// Returns the rounding mode.
    pub fn mode(&self) -> RoundingMode {
        self.mode
    }

    /// Returns the target fractional scale.
    pub fn target_scale(&self) -> u8 {
        self.target_scale
    }
}

/// Exact fixed-scale decimal backed by `rust_decimal::Decimal`.
///
/// Invariant: `self.scale <= MAX_SCALE`, `self.inner.scale() == u32::from(self.scale)`,
/// and zero is always normalized to positive zero.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct FixedDecimal {
    inner: Decimal,
    scale: u8,
}

impl FixedDecimal {
    /// Strictly parses a base-10 decimal literal at the exact requested scale.
    ///
    /// Rejects leading `+`, whitespace, scientific notation, missing integer or
    /// fractional digits around `.`, non-ASCII characters, scales above
    /// [`MAX_SCALE`], and fractional precision exceeding `scale`.
    pub fn parse(raw: &str, scale: u8) -> Result<Self, DomainError> {
        validate_scale(scale)?;
        let frac_len = validate_decimal_literal(raw)?;
        if frac_len > usize::from(scale) {
            return Err(DomainError::PrecisionExceeded {
                value_scale: u8::try_from(frac_len).unwrap_or(u8::MAX),
                allowed_scale: scale,
            });
        }
        let parsed = Decimal::from_str_exact(raw)
            .map_err(|err| DomainError::InvalidDecimal(err.to_string()))?;
        let inner = normalize_exact(parsed, scale)?;
        Ok(Self { inner, scale })
    }

    /// Constructs an exact fixed-scale decimal from an integer mantissa and scale.
    ///
    /// For example, `FixedDecimal::from_i128_with_scale(1234, 2)` represents `12.34`.
    /// Rejects scales above [`MAX_SCALE`] and values outside `rust_decimal::Decimal` range.
    pub fn from_i128_with_scale(value: i128, scale: u8) -> Result<Self, DomainError> {
        validate_scale(scale)?;
        let inner = Decimal::try_from_i128_with_scale(value, u32::from(scale))
            .map_err(|_| DomainError::Overflow)?;
        Ok(Self { inner, scale })
    }

    /// Returns the exact scale zero value.
    pub fn zero(scale: u8) -> Result<Self, DomainError> {
        validate_scale(scale)?;
        let inner = Decimal::try_from_i128_with_scale(0, u32::from(scale))
            .map_err(|_| DomainError::Overflow)?;
        Ok(Self { inner, scale })
    }

    /// Returns the exact scale one value.
    pub fn one(scale: u8) -> Result<Self, DomainError> {
        validate_scale(scale)?;
        let factor = 10i128
            .checked_pow(u32::from(scale))
            .ok_or(DomainError::Overflow)?;
        let inner = Decimal::try_from_i128_with_scale(factor, u32::from(scale))
            .map_err(|_| DomainError::Overflow)?;
        Ok(Self { inner, scale })
    }

    /// Returns `true` if this value is zero.
    pub fn is_zero(&self) -> bool {
        self.inner.is_zero()
    }

    /// Returns `true` if this value is strictly negative.
    pub fn is_negative(&self) -> bool {
        self.inner.is_sign_negative() && !self.inner.is_zero()
    }

    /// Compares two fixed decimals requiring identical scales.
    pub fn checked_cmp(&self, other: &Self) -> Result<std::cmp::Ordering, DomainError> {
        if self.scale != other.scale {
            return Err(DomainError::ScaleMismatch {
                left: self.scale,
                right: other.scale,
            });
        }
        Ok(self.inner.cmp(&other.inner))
    }

    /// Returns the fractional scale.
    pub fn scale(&self) -> u8 {
        self.scale
    }

    /// Formats the value with exact trailing zeros matching `self.scale()`.
    pub fn to_decimal_string(&self) -> String {
        self.inner.to_string()
    }

    /// Checked addition requiring identical scales.
    pub fn checked_add(&self, other: &Self) -> Result<Self, DomainError> {
        if self.scale != other.scale {
            return Err(DomainError::ScaleMismatch {
                left: self.scale,
                right: other.scale,
            });
        }
        let sum = self
            .inner
            .checked_add(other.inner)
            .ok_or(DomainError::Overflow)?;
        let inner = normalize_exact(sum, self.scale)?;
        Ok(Self {
            inner,
            scale: self.scale,
        })
    }

    /// Checked subtraction requiring identical scales.
    pub fn checked_sub(&self, other: &Self) -> Result<Self, DomainError> {
        if self.scale != other.scale {
            return Err(DomainError::ScaleMismatch {
                left: self.scale,
                right: other.scale,
            });
        }
        let diff = self
            .inner
            .checked_sub(other.inner)
            .ok_or(DomainError::Overflow)?;
        let inner = normalize_exact(diff, self.scale)?;
        Ok(Self {
            inner,
            scale: self.scale,
        })
    }

    /// Checked multiplication returning exact scale `self.scale + other.scale`.
    ///
    /// Fails closed if the combined scale exceeds [`MAX_SCALE`] or overflows `Decimal`.
    pub fn checked_mul(&self, other: &Self) -> Result<Self, DomainError> {
        let target_scale = self
            .scale
            .checked_add(other.scale)
            .ok_or(DomainError::Overflow)?;
        validate_scale(target_scale)?;
        let product = self
            .inner
            .checked_mul(other.inner)
            .ok_or(DomainError::Overflow)?;
        let inner = normalize_exact(product, target_scale)?;
        Ok(Self {
            inner,
            scale: target_scale,
        })
    }

    /// Returns the signed integer mantissa at `self.scale()`.
    pub fn mantissa(&self) -> i128 {
        self.inner.mantissa()
    }

    /// Exact rescaling without implicit rounding.
    ///
    /// Widening pads trailing zeros; narrowing succeeds only when all dropped
    /// fractional digits are zero.
    pub fn rescale(&self, target_scale: u8) -> Result<Self, DomainError> {
        validate_scale(target_scale)?;
        let inner = normalize_exact(self.inner, target_scale)?;
        Ok(Self {
            inner,
            scale: target_scale,
        })
    }

    /// Rounds this value under `policy`, returning `(rounded, residual)` such that
    /// `rounded.rescale(self.scale()) + residual == self`.
    pub fn round_with_policy(&self, policy: &RoundingPolicy) -> Result<(Self, Self), DomainError> {
        let target_scale = policy.target_scale();
        if target_scale >= self.scale {
            let rounded = self.rescale(target_scale)?;
            let residual = Self::zero(self.scale)?;
            return Ok((rounded, residual));
        }

        let rounded_raw = self
            .inner
            .round_dp_with_strategy(u32::from(target_scale), policy.mode().to_strategy());
        let rounded_inner = normalize_exact(rounded_raw, target_scale)?;
        let rounded_at_orig = normalize_exact(rounded_inner, self.scale)?;
        let residual_raw = self
            .inner
            .checked_sub(rounded_at_orig)
            .ok_or(DomainError::Overflow)?;
        let residual_inner = normalize_exact(residual_raw, self.scale)?;

        Ok((
            Self {
                inner: rounded_inner,
                scale: target_scale,
            },
            Self {
                inner: residual_inner,
                scale: self.scale,
            },
        ))
    }
}

/// Monetary amount paired with an explicit [`CurrencyCode`].
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Money {
    amount: FixedDecimal,
    currency: CurrencyCode,
}

impl Money {
    /// Parses a monetary amount and currency code at the given scale.
    pub fn new(raw: &str, currency: &str, scale: u8) -> Result<Self, DomainError> {
        let currency = CurrencyCode::parse(currency)?;
        let amount = FixedDecimal::parse(raw, scale)?;
        Ok(Self { amount, currency })
    }

    /// Constructs a monetary amount from validated parts.
    pub fn from_parts(amount: FixedDecimal, currency: CurrencyCode) -> Self {
        Self { amount, currency }
    }

    /// Returns the underlying fixed decimal amount.
    pub fn amount(&self) -> &FixedDecimal {
        &self.amount
    }

    /// Returns the currency code.
    pub fn currency(&self) -> CurrencyCode {
        self.currency
    }

    /// Returns the fractional scale.
    pub fn scale(&self) -> u8 {
        self.amount.scale()
    }

    /// Formats the numeric amount with exact trailing zeros matching `self.scale()`.
    pub fn to_decimal_string(&self) -> String {
        self.amount.to_decimal_string()
    }

    /// Checked addition enforcing matching currency before scale and overflow.
    pub fn checked_add(&self, other: &Self) -> Result<Self, DomainError> {
        if self.currency != other.currency {
            return Err(DomainError::CurrencyMismatch {
                left: self.currency,
                right: other.currency,
            });
        }
        let amount = self.amount.checked_add(&other.amount)?;
        Ok(Self {
            amount,
            currency: self.currency,
        })
    }

    /// Checked subtraction enforcing matching currency before scale and overflow.
    pub fn checked_sub(&self, other: &Self) -> Result<Self, DomainError> {
        if self.currency != other.currency {
            return Err(DomainError::CurrencyMismatch {
                left: self.currency,
                right: other.currency,
            });
        }
        let amount = self.amount.checked_sub(&other.amount)?;
        Ok(Self {
            amount,
            currency: self.currency,
        })
    }

    /// Rounds this monetary amount under `policy`, preserving residual and policy metadata.
    pub fn round(&self, policy: &RoundingPolicy) -> Result<RoundedMoney, DomainError> {
        let (rounded, residual) = self.amount.round_with_policy(policy)?;
        Ok(RoundedMoney {
            value: Self {
                amount: rounded,
                currency: self.currency,
            },
            residual: Self {
                amount: residual,
                currency: self.currency,
            },
            policy_version: policy.version().to_string(),
            mode: policy.mode(),
        })
    }
}

/// Output of rounding a [`Money`] value, retaining residual and policy metadata.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RoundedMoney {
    pub value: Money,
    pub residual: Money,
    pub policy_version: String,
    pub mode: RoundingMode,
}

/// Non-currency quantity (e.g. shares or units) distinct from [`Money`].
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Quantity {
    value: FixedDecimal,
}

impl Quantity {
    /// Parses a quantity literal at the exact requested scale.
    pub fn new(raw: &str, scale: u8) -> Result<Self, DomainError> {
        let value = FixedDecimal::parse(raw, scale)?;
        Ok(Self { value })
    }

    /// Wraps a validated [`FixedDecimal`] as a quantity.
    pub fn from_decimal(value: FixedDecimal) -> Self {
        Self { value }
    }

    /// Returns the underlying fixed decimal value.
    pub fn value(&self) -> &FixedDecimal {
        &self.value
    }

    /// Returns the fractional scale.
    pub fn scale(&self) -> u8 {
        self.value.scale()
    }

    /// Formats the numeric quantity with exact trailing zeros matching `self.scale()`.
    pub fn to_decimal_string(&self) -> String {
        self.value.to_decimal_string()
    }

    /// Checked addition requiring identical scales.
    pub fn checked_add(&self, other: &Self) -> Result<Self, DomainError> {
        let value = self.value.checked_add(&other.value)?;
        Ok(Self { value })
    }

    /// Checked subtraction requiring identical scales.
    pub fn checked_sub(&self, other: &Self) -> Result<Self, DomainError> {
        let value = self.value.checked_sub(&other.value)?;
        Ok(Self { value })
    }

    /// Rounds this quantity under `policy`, preserving residual and policy metadata.
    pub fn round(&self, policy: &RoundingPolicy) -> Result<RoundedQuantity, DomainError> {
        let (rounded, residual) = self.value.round_with_policy(policy)?;
        Ok(RoundedQuantity {
            value: Self { value: rounded },
            residual: Self { value: residual },
            policy_version: policy.version().to_string(),
            mode: policy.mode(),
        })
    }
}

/// Output of rounding a [`Quantity`] value, retaining residual and policy metadata.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RoundedQuantity {
    pub value: Quantity,
    pub residual: Quantity,
    pub policy_version: String,
    pub mode: RoundingMode,
}

fn validate_scale(scale: u8) -> Result<(), DomainError> {
    if scale > MAX_SCALE {
        return Err(DomainError::InvalidScale {
            scale,
            max_scale: MAX_SCALE,
        });
    }
    Ok(())
}

/// Validates strict decimal syntax and returns the number of fractional digits.
fn validate_decimal_literal(raw: &str) -> Result<usize, DomainError> {
    if raw.is_empty() {
        return Err(DomainError::InvalidDecimal(raw.to_string()));
    }
    let body = raw.strip_prefix('-').unwrap_or(raw);
    if body.is_empty() {
        return Err(DomainError::InvalidDecimal(raw.to_string()));
    }
    if let Some((int_part, frac_part)) = body.split_once('.') {
        if int_part.is_empty()
            || frac_part.is_empty()
            || !int_part.bytes().all(|b| b.is_ascii_digit())
            || !frac_part.bytes().all(|b| b.is_ascii_digit())
        {
            return Err(DomainError::InvalidDecimal(raw.to_string()));
        }
        Ok(frac_part.len())
    } else {
        if !body.bytes().all(|b| b.is_ascii_digit()) {
            return Err(DomainError::InvalidDecimal(raw.to_string()));
        }
        Ok(0)
    }
}

/// Rescales `value` to exact `target_scale` without implicit rounding and
/// normalizes `-0` to positive zero.
fn normalize_exact(value: Decimal, target_scale: u8) -> Result<Decimal, DomainError> {
    let target_u32 = u32::from(target_scale);
    if value.is_zero() {
        return Decimal::try_from_i128_with_scale(0, target_u32).map_err(|_| DomainError::Overflow);
    }

    let current_scale = value.scale();
    if current_scale == target_u32 {
        return Ok(value);
    }

    let mantissa = value.mantissa();
    if target_u32 > current_scale {
        let diff = target_u32 - current_scale;
        let factor = 10i128.checked_pow(diff).ok_or(DomainError::Overflow)?;
        let scaled = mantissa.checked_mul(factor).ok_or(DomainError::Overflow)?;
        Decimal::try_from_i128_with_scale(scaled, target_u32).map_err(|_| DomainError::Overflow)
    } else {
        let diff = current_scale - target_u32;
        let divisor = 10i128.checked_pow(diff).ok_or(DomainError::Overflow)?;
        if mantissa % divisor != 0 {
            let min_scale = u8::try_from(value.normalize().scale()).unwrap_or(u8::MAX);
            return Err(DomainError::PrecisionExceeded {
                value_scale: min_scale,
                allowed_scale: target_scale,
            });
        }
        let scaled = mantissa / divisor;
        Decimal::try_from_i128_with_scale(scaled, target_u32).map_err(|_| DomainError::Overflow)
    }
}
