//! Pure deterministic position, tax-lot, and residual-cash projection replay (`M03b`).
//!
//! All arithmetic uses exact fixed-scale decimals (`rust_decimal::Decimal` /
//! [`maxfolio_domain::FixedDecimal`]) with explicit versioned [`ReplayPolicy`].
//! Zero floating-point arithmetic, zero `unsafe`, zero hidden state.

use std::cmp::Ordering;
use std::collections::{BTreeMap, BTreeSet};

use maxfolio_domain::{
    ContentHash, CurrencyCode, FixedDecimal, InstrumentId, JournalEntryId, LedgerAccountId, Money,
    Quantity, RoundingMode, Timestamp, sha256_hex,
};
use rust_decimal::{Decimal, RoundingStrategy};
use serde::{Deserialize, Serialize};

use crate::types::{AccountingError, LedgerEnvironment, MAX_KEY_LEN};

/// Tax-lot selection strategy (`Q84`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LotSelectionMethod {
    Fifo,
    Lifo,
    Hifo,
    SpecificId,
}

impl LotSelectionMethod {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Fifo => "fifo",
            Self::Lifo => "lifo",
            Self::Hifo => "hifo",
            Self::SpecificId => "specific_id",
        }
    }

    pub fn parse(raw: &str) -> Result<Self, AccountingError> {
        match raw {
            "fifo" => Ok(Self::Fifo),
            "lifo" => Ok(Self::Lifo),
            "hifo" => Ok(Self::Hifo),
            "specific_id" => Ok(Self::SpecificId),
            _ => Err(AccountingError::InvalidField {
                field: "lot_selection_method",
                reason: "expected fifo, lifo, hifo, or specific_id",
            }),
        }
    }
}

/// Lifecycle status of a tax lot (`Q196`: closed lots are preserved, never deleted).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LotStatus {
    Open,
    Closed,
}

impl LotStatus {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Open => "open",
            Self::Closed => "closed",
        }
    }
}

/// Fail-closed hold flag blocking sales of uncertain lots (`Q83`, `Q85`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LotHoldFlag {
    None,
    UnknownBasis,
    DiscrepancyHold,
}

impl LotHoldFlag {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::None => "none",
            Self::UnknownBasis => "unknown_basis",
            Self::DiscrepancyHold => "discrepancy_hold",
        }
    }

    pub fn parse(raw: &str) -> Result<Self, AccountingError> {
        match raw {
            "none" => Ok(Self::None),
            "unknown_basis" => Ok(Self::UnknownBasis),
            "discrepancy_hold" => Ok(Self::DiscrepancyHold),
            _ => Err(AccountingError::InvalidField {
                field: "hold_flag",
                reason: "expected none, unknown_basis, or discrepancy_hold",
            }),
        }
    }

    pub const fn is_held(self) -> bool {
        !matches!(self, Self::None)
    }
}

/// Classification of corporate distribution events (`Q193`, `Q194`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DistributionKind {
    CashDividend,
    ReturnOfCapital,
    ReinvestedDistribution,
}

impl DistributionKind {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::CashDividend => "cash_dividend",
            Self::ReturnOfCapital => "return_of_capital",
            Self::ReinvestedDistribution => "reinvested_distribution",
        }
    }
}

/// Replay projection view mode separating raw authoritative vs adjusted research (`Q195`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ProjectionViewMode {
    Raw,
    Adjusted,
}

impl ProjectionViewMode {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Raw => "raw",
            Self::Adjusted => "adjusted",
        }
    }

    pub fn parse(raw: &str) -> Result<Self, AccountingError> {
        match raw {
            "raw" => Ok(Self::Raw),
            "adjusted" => Ok(Self::Adjusted),
            _ => Err(AccountingError::InvalidField {
                field: "view_mode",
                reason: "expected raw or adjusted",
            }),
        }
    }
}

/// Versioned rounding and default lot-selection policy governing replay (`Q187`, `Q188`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ReplayPolicy {
    pub policy_version: String,
    pub rounding_mode: RoundingMode,
    pub money_scale: u8,
    pub quantity_scale: u8,
    pub default_lot_method: LotSelectionMethod,
}

impl ReplayPolicy {
    pub fn new(
        policy_version: &str,
        rounding_mode: RoundingMode,
        money_scale: u8,
        quantity_scale: u8,
        default_lot_method: LotSelectionMethod,
    ) -> Result<Self, AccountingError> {
        let trimmed = policy_version.trim();
        if trimmed.is_empty() || trimmed.len() > 64 {
            return Err(AccountingError::InvalidField {
                field: "policy_version",
                reason: "must be non-empty and at most 64 bytes",
            });
        }
        if money_scale > maxfolio_domain::MAX_SCALE {
            return Err(AccountingError::InvalidField {
                field: "money_scale",
                reason: "exceeds MAX_SCALE",
            });
        }
        if quantity_scale > maxfolio_domain::MAX_SCALE {
            return Err(AccountingError::InvalidField {
                field: "quantity_scale",
                reason: "exceeds MAX_SCALE",
            });
        }
        Ok(Self {
            policy_version: trimmed.to_owned(),
            rounding_mode,
            money_scale,
            quantity_scale,
            default_lot_method,
        })
    }
}

/// Lot payload carried by a basis-preserving [`PositionEventPayload::TransferIn`].
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TransferredLot {
    pub lot_id: String,
    pub transferred_from_lot_id: Option<String>,
    pub acquired_at: Timestamp,
    pub quantity: Quantity,
    pub cost_basis: Money,
    pub hold_flag: LotHoldFlag,
}

/// Typed event payload for the append-only position replay stream (`Q193`, `Q194`).
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum PositionEventPayload {
    BuyFill {
        lot_id: String,
        quantity: Quantity,
        total_cost_basis: Option<Money>,
        fees: Money,
        tax_term_origin: Option<Timestamp>,
        hold_flag: LotHoldFlag,
    },
    SellFill {
        quantity: Quantity,
        proceeds: Money,
        fees: Money,
        method: LotSelectionMethod,
        specific_lot_ids: Vec<(String, Quantity)>,
    },
    Split {
        numerator: u64,
        denominator: u64,
        cash_in_lieu: Money,
        fractional_share_policy: RoundingMode,
    },
    Distribution {
        kind: DistributionKind,
        gross_amount: Money,
        withholding: Money,
        reinvested_lot_id: Option<String>,
        reinvested_quantity: Option<Quantity>,
    },
    TransferOut {
        transfer_id: String,
        to_account_id: LedgerAccountId,
        quantity: Quantity,
        method: LotSelectionMethod,
        specific_lot_ids: Vec<(String, Quantity)>,
    },
    TransferIn {
        transfer_id: String,
        from_account_id: LedgerAccountId,
        transferred_lots: Vec<TransferredLot>,
    },
    SetLotHold {
        lot_id: String,
        hold_flag: LotHoldFlag,
    },
}

impl PositionEventPayload {
    pub const fn kind_str(&self) -> &'static str {
        match self {
            Self::BuyFill { .. } => "buy_fill",
            Self::SellFill { .. } => "sell_fill",
            Self::Split { .. } => "split",
            Self::Distribution { .. } => "distribution",
            Self::TransferOut { .. } => "transfer_out",
            Self::TransferIn { .. } => "transfer_in",
            Self::SetLotHold { .. } => "set_lot_hold",
        }
    }
}

/// Append-only position/corporate-action event envelope.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PositionEvent {
    pub event_id: String,
    pub environment: LedgerEnvironment,
    pub sequence_no: u64,
    pub effective_at: Timestamp,
    pub settlement_at: Option<Timestamp>,
    pub recorded_at: Timestamp,
    pub linked_journal_entry_id: Option<JournalEntryId>,
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    pub payload: PositionEventPayload,
}

/// Rebuilt position projection for a single `(account_id, instrument_id)`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PositionProjection {
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    pub quantity: Quantity,
    pub total_cost_basis: Money,
    pub has_unknown_basis: bool,
    pub has_discrepancy_hold: bool,
    pub open_lot_count: u64,
    pub closed_lot_count: u64,
}

/// Rebuilt tax lot preserving closed history and adjustment provenance (`Q82`, `Q196`).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TaxLot {
    pub lot_id: String,
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    pub source_event_id: String,
    pub acquired_at: Timestamp,
    pub quantity_open: Quantity,
    pub quantity_closed: Quantity,
    pub cost_basis_remaining: Money,
    pub cost_basis_closed: Money,
    pub status: LotStatus,
    pub hold_flag: LotHoldFlag,
    pub transferred_from_lot_id: Option<String>,
    pub adjustment_chain: Vec<String>,
}

/// Residual cash balance bucket per `(account_id, currency)` (`Q188`).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ResidualCashBalance {
    pub account_id: LedgerAccountId,
    pub currency: CurrencyCode,
    pub balance: Money,
}

/// Audit record of realized gain/loss from a disposal or ROC excess.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RealizedEventRecord {
    pub event_id: String,
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    pub lot_id: String,
    pub quantity_disposed: Quantity,
    pub basis_disposed: Money,
    pub proceeds: Money,
    pub realized_gain_loss: Money,
}

/// Complete deterministic projection replay output with canonical SHA-256 hash (`Q200`).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ReplayResult {
    pub environment: LedgerEnvironment,
    pub policy_version: String,
    pub positions: Vec<PositionProjection>,
    pub lots: Vec<TaxLot>,
    pub residual_cash: Vec<ResidualCashBalance>,
    pub realized_events: Vec<RealizedEventRecord>,
    pub event_count: u64,
    pub content_hash: ContentHash,
}

/// Canonical JSON-serializable view of a [`TransferredLot`].
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalTransferredLot {
    pub lot_id: String,
    pub transferred_from_lot_id: Option<String>,
    pub acquired_at: Timestamp,
    pub quantity: String,
    pub quantity_scale: u8,
    pub cost_basis: String,
    pub money_scale: u8,
    pub currency: CurrencyCode,
    pub hold_flag: LotHoldFlag,
}

/// Canonical JSON-serializable view of [`PositionEventPayload`].
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum CanonicalPositionEventPayload {
    BuyFill {
        lot_id: String,
        quantity: String,
        quantity_scale: u8,
        total_cost_basis: Option<String>,
        money_scale: u8,
        currency: CurrencyCode,
        fees: String,
        tax_term_origin: Option<Timestamp>,
        hold_flag: LotHoldFlag,
    },
    SellFill {
        quantity: String,
        quantity_scale: u8,
        proceeds: String,
        fees: String,
        money_scale: u8,
        currency: CurrencyCode,
        method: LotSelectionMethod,
        specific_lot_ids: Vec<(String, String)>,
    },
    Split {
        numerator: u64,
        denominator: u64,
        cash_in_lieu: String,
        money_scale: u8,
        currency: CurrencyCode,
        fractional_share_policy: RoundingMode,
    },
    Distribution {
        distribution_kind: DistributionKind,
        gross_amount: String,
        withholding: String,
        money_scale: u8,
        currency: CurrencyCode,
        reinvested_lot_id: Option<String>,
        reinvested_quantity: Option<String>,
        reinvested_quantity_scale: Option<u8>,
    },
    TransferOut {
        transfer_id: String,
        to_account_id: LedgerAccountId,
        quantity: String,
        quantity_scale: u8,
        method: LotSelectionMethod,
        specific_lot_ids: Vec<(String, String)>,
    },
    TransferIn {
        transfer_id: String,
        from_account_id: LedgerAccountId,
        transferred_lots: Vec<CanonicalTransferredLot>,
    },
    SetLotHold {
        lot_id: String,
        hold_flag: LotHoldFlag,
    },
}

/// Canonical JSON-serializable view of [`PositionEvent`] for hashing and FFI.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalPositionEvent {
    pub event_id: String,
    pub environment: LedgerEnvironment,
    pub sequence_no: u64,
    pub effective_at: Timestamp,
    pub settlement_at: Option<Timestamp>,
    pub recorded_at: Timestamp,
    pub linked_journal_entry_id: Option<JournalEntryId>,
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    pub payload: CanonicalPositionEventPayload,
}

/// Canonical JSON-serializable view of [`ReplayResult`] for hashing and FFI.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalReplayResult {
    pub environment: LedgerEnvironment,
    pub policy_version: String,
    pub positions: Vec<CanonicalPositionProjection>,
    pub lots: Vec<CanonicalTaxLot>,
    pub residual_cash: Vec<CanonicalResidualCashBalance>,
    pub realized_events: Vec<CanonicalRealizedEventRecord>,
    pub event_count: u64,
    pub content_hash: ContentHash,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalPositionProjection {
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    pub quantity: String,
    pub quantity_scale: u8,
    pub total_cost_basis: String,
    pub money_scale: u8,
    pub has_unknown_basis: bool,
    pub has_discrepancy_hold: bool,
    pub open_lot_count: u64,
    pub closed_lot_count: u64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalTaxLot {
    pub lot_id: String,
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    pub source_event_id: String,
    pub acquired_at: Timestamp,
    pub quantity_open: String,
    pub quantity_closed: String,
    pub quantity_scale: u8,
    pub cost_basis_remaining: String,
    pub cost_basis_closed: String,
    pub money_scale: u8,
    pub status: LotStatus,
    pub hold_flag: LotHoldFlag,
    pub transferred_from_lot_id: Option<String>,
    pub adjustment_chain: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalResidualCashBalance {
    pub account_id: LedgerAccountId,
    pub currency: CurrencyCode,
    pub balance: String,
    pub money_scale: u8,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalRealizedEventRecord {
    pub event_id: String,
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    pub lot_id: String,
    pub quantity_disposed: String,
    pub quantity_scale: u8,
    pub basis_disposed: String,
    pub proceeds: String,
    pub realized_gain_loss: String,
    pub money_scale: u8,
}

fn validate_id(raw: &str, field: &'static str) -> Result<(), AccountingError> {
    let trimmed = raw.trim();
    if trimmed.is_empty() || trimmed.len() > MAX_KEY_LEN {
        return Err(AccountingError::InvalidField {
            field,
            reason: "must be non-empty and within length limit",
        });
    }
    Ok(())
}

fn ensure_currency(actual: CurrencyCode, expected: CurrencyCode) -> Result<(), AccountingError> {
    if actual != expected {
        return Err(AccountingError::CurrencyMismatch { expected, actual });
    }
    Ok(())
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

fn fixed_to_decimal(v: &FixedDecimal) -> Result<Decimal, AccountingError> {
    Decimal::from_str_exact(&v.to_decimal_string()).map_err(|_| AccountingError::Overflow)
}

fn decimal_to_fixed(
    d: Decimal,
    scale: u8,
    mode: RoundingMode,
) -> Result<FixedDecimal, AccountingError> {
    let rounded = d.round_dp_with_strategy(u32::from(scale), to_rounding_strategy(mode));
    let normalized = if rounded.is_zero() {
        Decimal::ZERO
    } else {
        rounded
    };
    let formatted = format!("{normalized:.prec$}", prec = usize::from(scale));
    Ok(FixedDecimal::parse(&formatted, scale)?)
}

fn money_zero(currency: CurrencyCode, scale: u8) -> Result<Money, AccountingError> {
    Ok(Money::from_parts(FixedDecimal::zero(scale)?, currency))
}

fn quantity_zero(scale: u8) -> Result<Quantity, AccountingError> {
    Ok(Quantity::from_decimal(FixedDecimal::zero(scale)?))
}

fn add_residual_cash(
    map: &mut BTreeMap<(LedgerAccountId, String), (LedgerAccountId, CurrencyCode, Money)>,
    account_id: &LedgerAccountId,
    currency: CurrencyCode,
    delta: &Money,
    money_scale: u8,
) -> Result<(), AccountingError> {
    let key = (account_id.clone(), currency.as_str().to_owned());
    let entry = match map.get_mut(&key) {
        Some(existing) => existing,
        None => {
            let zero = money_zero(currency, money_scale)?;
            map.insert(key.clone(), (account_id.clone(), currency, zero));
            match map.get_mut(&key) {
                Some(inserted) => inserted,
                None => return Err(AccountingError::Overflow),
            }
        }
    };
    let delta_rescaled = Money::from_parts(delta.amount().rescale(money_scale)?, currency);
    entry.2 = entry.2.checked_add(&delta_rescaled)?;
    Ok(())
}

fn sub_residual_cash(
    map: &mut BTreeMap<(LedgerAccountId, String), (LedgerAccountId, CurrencyCode, Money)>,
    account_id: &LedgerAccountId,
    currency: CurrencyCode,
    delta: &Money,
    money_scale: u8,
) -> Result<(), AccountingError> {
    let key = (account_id.clone(), currency.as_str().to_owned());
    let entry = match map.get_mut(&key) {
        Some(existing) => existing,
        None => {
            let zero = money_zero(currency, money_scale)?;
            map.insert(key.clone(), (account_id.clone(), currency, zero));
            match map.get_mut(&key) {
                Some(inserted) => inserted,
                None => return Err(AccountingError::Overflow),
            }
        }
    };
    let delta_rescaled = Money::from_parts(delta.amount().rescale(money_scale)?, currency);
    entry.2 = entry.2.checked_sub(&delta_rescaled)?;
    Ok(())
}

fn proportional_share_money(
    total: &Money,
    part_qty: &Quantity,
    whole_qty: &Quantity,
    mode: RoundingMode,
) -> Result<Money, AccountingError> {
    if part_qty.value() == whole_qty.value() {
        return Ok(*total);
    }
    if part_qty.value().is_zero() || total.amount().is_zero() {
        return money_zero(total.currency(), total.scale());
    }
    let total_dec = fixed_to_decimal(total.amount())?;
    let part_dec = fixed_to_decimal(part_qty.value())?;
    let whole_dec = fixed_to_decimal(whole_qty.value())?;
    let numer = total_dec
        .checked_mul(part_dec)
        .ok_or(AccountingError::Overflow)?;
    let raw = numer
        .checked_div(whole_dec)
        .ok_or(AccountingError::Overflow)?;
    let rounded = decimal_to_fixed(raw, total.scale(), mode)?;
    if rounded.is_negative() {
        return Err(AccountingError::NegativeBasis);
    }
    // Cap at total so rounding never allocates more than remains in the lot.
    if rounded.checked_cmp(total.amount())? == Ordering::Greater {
        Ok(*total)
    } else {
        Ok(Money::from_parts(rounded, total.currency()))
    }
}

/// Allocates `total` across `weights` deterministically so `sum(result) == total` exactly.
///
/// The last weight receives any rounding remainder (preserving strict conservation).
pub fn allocate_pro_rata_basis(
    total: &Money,
    weights: &[Quantity],
    mode: RoundingMode,
) -> Result<Vec<Money>, AccountingError> {
    if weights.is_empty() {
        return Ok(Vec::new());
    }
    let scale = total.scale();
    let currency = total.currency();
    let qty_scale = weights[0].scale();
    let mut weight_sum = FixedDecimal::zero(qty_scale)?;
    for w in weights {
        weight_sum = weight_sum.checked_add(w.value())?;
    }
    if weight_sum.is_zero() {
        return Ok(vec![money_zero(currency, scale)?; weights.len()]);
    }

    let total_dec = fixed_to_decimal(total.amount())?;
    let sum_dec = fixed_to_decimal(&weight_sum)?;
    let mut allocated = Vec::with_capacity(weights.len());
    let mut running = money_zero(currency, scale)?;
    let last_idx = weights.len() - 1;

    for (idx, w) in weights.iter().enumerate() {
        if idx == last_idx {
            let remainder = total.checked_sub(&running)?;
            if remainder.amount().is_negative() {
                return Err(AccountingError::NegativeBasis);
            }
            allocated.push(remainder);
        } else {
            let w_dec = fixed_to_decimal(w.value())?;
            let raw = total_dec
                .checked_mul(w_dec)
                .ok_or(AccountingError::Overflow)?
                .checked_div(sum_dec)
                .ok_or(AccountingError::Overflow)?;
            let mut share = Money::from_parts(decimal_to_fixed(raw, scale, mode)?, currency);
            let max_allowed = total.checked_sub(&running)?;
            if share.amount().checked_cmp(max_allowed.amount())? == Ordering::Greater {
                share = max_allowed;
            }
            if share.amount().is_negative() {
                share = money_zero(currency, scale)?;
            }
            running = running.checked_add(&share)?;
            allocated.push(share);
        }
    }
    Ok(allocated)
}

fn per_unit_basis(lot: &TaxLot) -> Result<Decimal, AccountingError> {
    if lot.quantity_open.value().is_zero() {
        return Err(AccountingError::InvalidField {
            field: "quantity_open",
            reason: "cannot compute per-unit basis for zero-quantity lot",
        });
    }
    let basis = fixed_to_decimal(lot.cost_basis_remaining.amount())?;
    let qty = fixed_to_decimal(lot.quantity_open.value())?;
    basis.checked_div(qty).ok_or(AccountingError::Overflow)
}

fn select_lots_for_removal(
    lots: &BTreeMap<String, TaxLot>,
    account_id: &LedgerAccountId,
    instrument_id: &InstrumentId,
    requested_qty: &Quantity,
    method: LotSelectionMethod,
    specific_lot_ids: &[(String, Quantity)],
    reject_held: bool,
) -> Result<Vec<(String, Quantity)>, AccountingError> {
    if requested_qty.value().is_zero() || requested_qty.value().is_negative() {
        return Err(AccountingError::NonPositiveAmount);
    }

    let mut open_lots: Vec<&TaxLot> = lots
        .values()
        .filter(|l| {
            l.status == LotStatus::Open
                && &l.account_id == account_id
                && &l.instrument_id == instrument_id
                && !l.quantity_open.value().is_zero()
        })
        .collect();

    if method == LotSelectionMethod::SpecificId {
        if specific_lot_ids.is_empty() {
            return Err(AccountingError::InvalidField {
                field: "specific_lot_ids",
                reason: "must be non-empty when method is specific_id",
            });
        }
        let mut selected = Vec::with_capacity(specific_lot_ids.len());
        let mut total_selected = quantity_zero(requested_qty.scale())?;
        let mut seen = BTreeSet::new();
        for (lot_id, slice_qty) in specific_lot_ids {
            if !seen.insert(lot_id.clone()) {
                return Err(AccountingError::DuplicateLotId(lot_id.clone()));
            }
            if slice_qty.value().is_zero() || slice_qty.value().is_negative() {
                return Err(AccountingError::NonPositiveAmount);
            }
            let lot = lots
                .get(lot_id)
                .ok_or_else(|| AccountingError::LotNotFound(lot_id.clone()))?;
            if &lot.account_id != account_id || &lot.instrument_id != instrument_id {
                return Err(AccountingError::LotNotFound(lot_id.clone()));
            }
            if reject_held && lot.hold_flag.is_held() {
                return Err(AccountingError::LotHeld {
                    lot_id: lot.lot_id.clone(),
                    reason: lot.hold_flag.as_str(),
                });
            }
            if slice_qty.value().checked_cmp(lot.quantity_open.value())? == Ordering::Greater {
                return Err(AccountingError::InsufficientPosition {
                    account_id: account_id.as_str().to_owned(),
                    instrument_id: instrument_id.as_str().to_owned(),
                    available: lot.quantity_open.to_decimal_string(),
                    requested: slice_qty.to_decimal_string(),
                });
            }
            total_selected = total_selected.checked_add(slice_qty)?;
            selected.push((lot_id.clone(), *slice_qty));
        }
        if total_selected.value() != requested_qty.value() {
            return Err(AccountingError::InvalidField {
                field: "specific_lot_ids",
                reason: "sum of specific lot quantities must equal requested quantity",
            });
        }
        return Ok(selected);
    }

    match method {
        LotSelectionMethod::Fifo => {
            open_lots.sort_by(|a, b| {
                a.acquired_at
                    .cmp(&b.acquired_at)
                    .then_with(|| a.lot_id.cmp(&b.lot_id))
            });
        }
        LotSelectionMethod::Lifo => {
            open_lots.sort_by(|a, b| {
                b.acquired_at
                    .cmp(&a.acquired_at)
                    .then_with(|| b.lot_id.cmp(&a.lot_id))
            });
        }
        LotSelectionMethod::Hifo => {
            let mut keyed: Vec<(Decimal, &TaxLot)> = Vec::with_capacity(open_lots.len());
            for lot in open_lots {
                keyed.push((per_unit_basis(lot)?, lot));
            }
            keyed.sort_by(|(ba, a), (bb, b)| {
                bb.cmp(ba)
                    .then_with(|| a.acquired_at.cmp(&b.acquired_at))
                    .then_with(|| a.lot_id.cmp(&b.lot_id))
            });
            open_lots = keyed.into_iter().map(|(_, lot)| lot).collect();
        }
        LotSelectionMethod::SpecificId => {}
    }

    let mut remaining = *requested_qty;
    let mut selected = Vec::new();
    for lot in open_lots {
        if remaining.value().is_zero() {
            break;
        }
        if reject_held && lot.hold_flag.is_held() {
            return Err(AccountingError::LotHeld {
                lot_id: lot.lot_id.clone(),
                reason: lot.hold_flag.as_str(),
            });
        }
        let take = if lot.quantity_open.value().checked_cmp(remaining.value())? == Ordering::Greater
        {
            remaining
        } else {
            lot.quantity_open
        };
        selected.push((lot.lot_id.clone(), take));
        remaining = remaining.checked_sub(&take)?;
    }

    if !remaining.value().is_zero() {
        let mut available = quantity_zero(requested_qty.scale())?;
        for lot in lots.values().filter(|l| {
            l.status == LotStatus::Open
                && &l.account_id == account_id
                && &l.instrument_id == instrument_id
        }) {
            available = available.checked_add(&lot.quantity_open)?;
        }
        return Err(AccountingError::InsufficientPosition {
            account_id: account_id.as_str().to_owned(),
            instrument_id: instrument_id.as_str().to_owned(),
            available: available.to_decimal_string(),
            requested: requested_qty.to_decimal_string(),
        });
    }

    Ok(selected)
}

/// Converts a [`PositionEvent`] into its canonical JSON-serializable form.
pub fn to_canonical_event(event: &PositionEvent) -> CanonicalPositionEvent {
    let payload = match &event.payload {
        PositionEventPayload::BuyFill {
            lot_id,
            quantity,
            total_cost_basis,
            fees,
            tax_term_origin,
            hold_flag,
        } => CanonicalPositionEventPayload::BuyFill {
            lot_id: lot_id.clone(),
            quantity: quantity.to_decimal_string(),
            quantity_scale: quantity.scale(),
            total_cost_basis: total_cost_basis.map(|m| m.to_decimal_string()),
            money_scale: fees.scale(),
            currency: fees.currency(),
            fees: fees.to_decimal_string(),
            tax_term_origin: *tax_term_origin,
            hold_flag: *hold_flag,
        },
        PositionEventPayload::SellFill {
            quantity,
            proceeds,
            fees,
            method,
            specific_lot_ids,
        } => CanonicalPositionEventPayload::SellFill {
            quantity: quantity.to_decimal_string(),
            quantity_scale: quantity.scale(),
            proceeds: proceeds.to_decimal_string(),
            fees: fees.to_decimal_string(),
            money_scale: proceeds.scale(),
            currency: proceeds.currency(),
            method: *method,
            specific_lot_ids: specific_lot_ids
                .iter()
                .map(|(id, q)| (id.clone(), q.to_decimal_string()))
                .collect(),
        },
        PositionEventPayload::Split {
            numerator,
            denominator,
            cash_in_lieu,
            fractional_share_policy,
        } => CanonicalPositionEventPayload::Split {
            numerator: *numerator,
            denominator: *denominator,
            cash_in_lieu: cash_in_lieu.to_decimal_string(),
            money_scale: cash_in_lieu.scale(),
            currency: cash_in_lieu.currency(),
            fractional_share_policy: *fractional_share_policy,
        },
        PositionEventPayload::Distribution {
            kind,
            gross_amount,
            withholding,
            reinvested_lot_id,
            reinvested_quantity,
        } => CanonicalPositionEventPayload::Distribution {
            distribution_kind: *kind,
            gross_amount: gross_amount.to_decimal_string(),
            withholding: withholding.to_decimal_string(),
            money_scale: gross_amount.scale(),
            currency: gross_amount.currency(),
            reinvested_lot_id: reinvested_lot_id.clone(),
            reinvested_quantity: reinvested_quantity.map(|q| q.to_decimal_string()),
            reinvested_quantity_scale: reinvested_quantity.map(|q| q.scale()),
        },
        PositionEventPayload::TransferOut {
            transfer_id,
            to_account_id,
            quantity,
            method,
            specific_lot_ids,
        } => CanonicalPositionEventPayload::TransferOut {
            transfer_id: transfer_id.clone(),
            to_account_id: to_account_id.clone(),
            quantity: quantity.to_decimal_string(),
            quantity_scale: quantity.scale(),
            method: *method,
            specific_lot_ids: specific_lot_ids
                .iter()
                .map(|(id, q)| (id.clone(), q.to_decimal_string()))
                .collect(),
        },
        PositionEventPayload::TransferIn {
            transfer_id,
            from_account_id,
            transferred_lots,
        } => CanonicalPositionEventPayload::TransferIn {
            transfer_id: transfer_id.clone(),
            from_account_id: from_account_id.clone(),
            transferred_lots: transferred_lots
                .iter()
                .map(|tl| CanonicalTransferredLot {
                    lot_id: tl.lot_id.clone(),
                    transferred_from_lot_id: tl.transferred_from_lot_id.clone(),
                    acquired_at: tl.acquired_at,
                    quantity: tl.quantity.to_decimal_string(),
                    quantity_scale: tl.quantity.scale(),
                    cost_basis: tl.cost_basis.to_decimal_string(),
                    money_scale: tl.cost_basis.scale(),
                    currency: tl.cost_basis.currency(),
                    hold_flag: tl.hold_flag,
                })
                .collect(),
        },
        PositionEventPayload::SetLotHold { lot_id, hold_flag } => {
            CanonicalPositionEventPayload::SetLotHold {
                lot_id: lot_id.clone(),
                hold_flag: *hold_flag,
            }
        }
    };

    CanonicalPositionEvent {
        event_id: event.event_id.clone(),
        environment: event.environment,
        sequence_no: event.sequence_no,
        effective_at: event.effective_at,
        settlement_at: event.settlement_at,
        recorded_at: event.recorded_at,
        linked_journal_entry_id: event.linked_journal_entry_id.clone(),
        account_id: event.account_id.clone(),
        instrument_id: event.instrument_id.clone(),
        currency: event.currency,
        payload,
    }
}

/// Computes the deterministic SHA-256 content hash of a [`PositionEvent`].
pub fn hash_position_event(event: &PositionEvent) -> Result<ContentHash, AccountingError> {
    validate_id(&event.event_id, "event_id")?;
    let canonical = to_canonical_event(event);
    let bytes = serde_json::to_vec(&canonical).map_err(|_| AccountingError::InvalidField {
        field: "position_event",
        reason: "canonical JSON serialization failed",
    })?;
    Ok(sha256_hex(&bytes))
}

/// Converts a [`ReplayResult`] into its canonical JSON-serializable view.
pub fn to_canonical_replay_result(result: &ReplayResult) -> CanonicalReplayResult {
    CanonicalReplayResult {
        environment: result.environment,
        policy_version: result.policy_version.clone(),
        positions: result
            .positions
            .iter()
            .map(|p| CanonicalPositionProjection {
                account_id: p.account_id.clone(),
                instrument_id: p.instrument_id.clone(),
                currency: p.currency,
                quantity: p.quantity.to_decimal_string(),
                quantity_scale: p.quantity.scale(),
                total_cost_basis: p.total_cost_basis.to_decimal_string(),
                money_scale: p.total_cost_basis.scale(),
                has_unknown_basis: p.has_unknown_basis,
                has_discrepancy_hold: p.has_discrepancy_hold,
                open_lot_count: p.open_lot_count,
                closed_lot_count: p.closed_lot_count,
            })
            .collect(),
        lots: result
            .lots
            .iter()
            .map(|l| CanonicalTaxLot {
                lot_id: l.lot_id.clone(),
                account_id: l.account_id.clone(),
                instrument_id: l.instrument_id.clone(),
                currency: l.currency,
                source_event_id: l.source_event_id.clone(),
                acquired_at: l.acquired_at,
                quantity_open: l.quantity_open.to_decimal_string(),
                quantity_closed: l.quantity_closed.to_decimal_string(),
                quantity_scale: l.quantity_open.scale(),
                cost_basis_remaining: l.cost_basis_remaining.to_decimal_string(),
                cost_basis_closed: l.cost_basis_closed.to_decimal_string(),
                money_scale: l.cost_basis_remaining.scale(),
                status: l.status,
                hold_flag: l.hold_flag,
                transferred_from_lot_id: l.transferred_from_lot_id.clone(),
                adjustment_chain: l.adjustment_chain.clone(),
            })
            .collect(),
        residual_cash: result
            .residual_cash
            .iter()
            .map(|r| CanonicalResidualCashBalance {
                account_id: r.account_id.clone(),
                currency: r.currency,
                balance: r.balance.to_decimal_string(),
                money_scale: r.balance.scale(),
            })
            .collect(),
        realized_events: result
            .realized_events
            .iter()
            .map(|r| CanonicalRealizedEventRecord {
                event_id: r.event_id.clone(),
                account_id: r.account_id.clone(),
                instrument_id: r.instrument_id.clone(),
                currency: r.currency,
                lot_id: r.lot_id.clone(),
                quantity_disposed: r.quantity_disposed.to_decimal_string(),
                quantity_scale: r.quantity_disposed.scale(),
                basis_disposed: r.basis_disposed.to_decimal_string(),
                proceeds: r.proceeds.to_decimal_string(),
                realized_gain_loss: r.realized_gain_loss.to_decimal_string(),
                money_scale: r.realized_gain_loss.scale(),
            })
            .collect(),
        event_count: result.event_count,
        content_hash: result.content_hash.clone(),
    }
}

#[derive(Serialize)]
struct ReplayHashPayload<'a> {
    environment: LedgerEnvironment,
    policy_version: &'a str,
    positions: &'a [CanonicalPositionProjection],
    lots: &'a [CanonicalTaxLot],
    residual_cash: &'a [CanonicalResidualCashBalance],
    realized_events: &'a [CanonicalRealizedEventRecord],
    event_count: u64,
}

#[derive(Debug, Clone)]
struct InFlightTransfer {
    out_event_id: String,
    from_account_id: LedgerAccountId,
    to_account_id: LedgerAccountId,
    instrument_id: InstrumentId,
    total_qty: Quantity,
    total_basis: Money,
    selected_lots: BTreeMap<String, (Quantity, Money)>,
}

/// Deterministically replays an append-only slice of [`PositionEvent`] records into
/// rebuilt positions, tax lots (open + closed), residual cash, and realized events.
pub fn replay_positions(
    events: &[PositionEvent],
    policy: &ReplayPolicy,
) -> Result<ReplayResult, AccountingError> {
    let environment = events
        .first()
        .map(|e| e.environment)
        .unwrap_or(LedgerEnvironment::Research);

    let mut seen_event_ids = BTreeSet::new();
    for event in events {
        validate_id(&event.event_id, "event_id")?;
        if event.environment != environment {
            return Err(AccountingError::EnvironmentMismatch {
                expected: environment,
                actual: event.environment,
            });
        }
        if !seen_event_ids.insert(event.event_id.as_str()) {
            return Err(AccountingError::DuplicateEventId(event.event_id.clone()));
        }
    }

    let mut ordered: Vec<&PositionEvent> = events.iter().collect();
    ordered.sort_by(|a, b| {
        a.effective_at
            .cmp(&b.effective_at)
            .then_with(|| a.recorded_at.cmp(&b.recorded_at))
            .then_with(|| a.sequence_no.cmp(&b.sequence_no))
            .then_with(|| a.event_id.cmp(&b.event_id))
    });

    let mut lots: BTreeMap<String, TaxLot> = BTreeMap::new();
    let mut residual_cash: BTreeMap<
        (LedgerAccountId, String),
        (LedgerAccountId, CurrencyCode, Money),
    > = BTreeMap::new();
    let mut realized_events: Vec<RealizedEventRecord> = Vec::new();
    let mut in_flight: BTreeMap<String, InFlightTransfer> = BTreeMap::new();

    for event in ordered {
        match &event.payload {
            PositionEventPayload::BuyFill {
                lot_id,
                quantity,
                total_cost_basis,
                fees,
                tax_term_origin,
                hold_flag,
            } => {
                validate_id(lot_id, "lot_id")?;
                if lots.contains_key(lot_id) {
                    return Err(AccountingError::DuplicateLotId(lot_id.clone()));
                }
                if quantity.value().is_zero() || quantity.value().is_negative() {
                    return Err(AccountingError::NonPositiveAmount);
                }
                if fees.amount().is_negative() {
                    return Err(AccountingError::NonPositiveAmount);
                }
                ensure_currency(fees.currency(), event.currency)?;
                let (cost_basis, effective_hold) = match total_cost_basis {
                    Some(basis) => {
                        if basis.amount().is_negative() {
                            return Err(AccountingError::NegativeBasis);
                        }
                        ensure_currency(basis.currency(), event.currency)?;
                        (
                            Money::from_parts(
                                basis.amount().rescale(policy.money_scale)?,
                                event.currency,
                            ),
                            *hold_flag,
                        )
                    }
                    None => (
                        money_zero(event.currency, policy.money_scale)?,
                        LotHoldFlag::UnknownBasis,
                    ),
                };

                if !fees.amount().is_zero() {
                    sub_residual_cash(
                        &mut residual_cash,
                        &event.account_id,
                        event.currency,
                        fees,
                        policy.money_scale,
                    )?;
                }

                let qty_norm =
                    Quantity::from_decimal(quantity.value().rescale(policy.quantity_scale)?);
                lots.insert(
                    lot_id.clone(),
                    TaxLot {
                        lot_id: lot_id.clone(),
                        account_id: event.account_id.clone(),
                        instrument_id: event.instrument_id.clone(),
                        currency: event.currency,
                        source_event_id: event.event_id.clone(),
                        acquired_at: tax_term_origin.unwrap_or(event.effective_at),
                        quantity_open: qty_norm,
                        quantity_closed: quantity_zero(policy.quantity_scale)?,
                        cost_basis_remaining: cost_basis,
                        cost_basis_closed: money_zero(event.currency, policy.money_scale)?,
                        status: LotStatus::Open,
                        hold_flag: effective_hold,
                        transferred_from_lot_id: None,
                        adjustment_chain: Vec::new(),
                    },
                );
            }

            PositionEventPayload::SellFill {
                quantity,
                proceeds,
                fees,
                method,
                specific_lot_ids,
            } => {
                if proceeds.amount().is_negative() || fees.amount().is_negative() {
                    return Err(AccountingError::NonPositiveAmount);
                }
                ensure_currency(proceeds.currency(), event.currency)?;
                ensure_currency(fees.currency(), event.currency)?;
                let qty_norm =
                    Quantity::from_decimal(quantity.value().rescale(policy.quantity_scale)?);
                let spec_norm: Vec<(String, Quantity)> = specific_lot_ids
                    .iter()
                    .map(|(id, q)| {
                        Ok((
                            id.clone(),
                            Quantity::from_decimal(q.value().rescale(policy.quantity_scale)?),
                        ))
                    })
                    .collect::<Result<Vec<_>, AccountingError>>()?;

                let selected = select_lots_for_removal(
                    &lots,
                    &event.account_id,
                    &event.instrument_id,
                    &qty_norm,
                    *method,
                    &spec_norm,
                    true,
                )?;

                let net_proceeds = Money::from_parts(
                    proceeds.amount().rescale(policy.money_scale)?,
                    event.currency,
                )
                .checked_sub(&Money::from_parts(
                    fees.amount().rescale(policy.money_scale)?,
                    event.currency,
                ))?;
                add_residual_cash(
                    &mut residual_cash,
                    &event.account_id,
                    event.currency,
                    &net_proceeds,
                    policy.money_scale,
                )?;

                let weights: Vec<Quantity> = selected.iter().map(|(_, q)| *q).collect();
                let proceeds_rescaled = Money::from_parts(
                    proceeds.amount().rescale(policy.money_scale)?,
                    event.currency,
                );
                let alloc_proceeds =
                    allocate_pro_rata_basis(&proceeds_rescaled, &weights, policy.rounding_mode)?;

                for ((lot_id, take_qty), lot_proceeds) in selected.into_iter().zip(alloc_proceeds) {
                    let lot = lots
                        .get_mut(&lot_id)
                        .ok_or_else(|| AccountingError::LotNotFound(lot_id.clone()))?;
                    let basis_removed = proportional_share_money(
                        &lot.cost_basis_remaining,
                        &take_qty,
                        &lot.quantity_open,
                        policy.rounding_mode,
                    )?;
                    lot.quantity_open = lot.quantity_open.checked_sub(&take_qty)?;
                    lot.quantity_closed = lot.quantity_closed.checked_add(&take_qty)?;
                    lot.cost_basis_remaining =
                        lot.cost_basis_remaining.checked_sub(&basis_removed)?;
                    lot.cost_basis_closed = lot.cost_basis_closed.checked_add(&basis_removed)?;
                    if lot.quantity_open.value().is_zero() {
                        lot.status = LotStatus::Closed;
                    }
                    let gain_loss = lot_proceeds.checked_sub(&basis_removed)?;
                    realized_events.push(RealizedEventRecord {
                        event_id: event.event_id.clone(),
                        account_id: event.account_id.clone(),
                        instrument_id: event.instrument_id.clone(),
                        currency: event.currency,
                        lot_id,
                        quantity_disposed: take_qty,
                        basis_disposed: basis_removed,
                        proceeds: lot_proceeds,
                        realized_gain_loss: gain_loss,
                    });
                }
            }

            PositionEventPayload::Split {
                numerator,
                denominator,
                cash_in_lieu,
                fractional_share_policy,
            } => {
                if *numerator == 0 || *denominator == 0 {
                    return Err(AccountingError::InvalidSplitRatio);
                }
                if cash_in_lieu.amount().is_negative() {
                    return Err(AccountingError::NonPositiveAmount);
                }
                ensure_currency(cash_in_lieu.currency(), event.currency)?;
                let num = Decimal::from(*numerator);
                let den = Decimal::from(*denominator);
                for lot in lots.values_mut().filter(|l| {
                    l.status == LotStatus::Open
                        && l.account_id == event.account_id
                        && l.instrument_id == event.instrument_id
                }) {
                    let old_qty = fixed_to_decimal(lot.quantity_open.value())?;
                    let new_qty_raw = old_qty
                        .checked_mul(num)
                        .ok_or(AccountingError::Overflow)?
                        .checked_div(den)
                        .ok_or(AccountingError::Overflow)?;
                    let new_qty = decimal_to_fixed(
                        new_qty_raw,
                        policy.quantity_scale,
                        *fractional_share_policy,
                    )?;
                    if new_qty.is_zero() {
                        lot.quantity_closed =
                            lot.quantity_closed.checked_add(&lot.quantity_open)?;
                        lot.quantity_open = Quantity::from_decimal(new_qty);
                        lot.cost_basis_closed = lot
                            .cost_basis_closed
                            .checked_add(&lot.cost_basis_remaining)?;
                        lot.cost_basis_remaining = money_zero(lot.currency, policy.money_scale)?;
                        lot.status = LotStatus::Closed;
                    } else {
                        lot.quantity_open = Quantity::from_decimal(new_qty);
                    }
                    lot.adjustment_chain.push(event.event_id.clone());
                }
                if !cash_in_lieu.amount().is_zero() {
                    add_residual_cash(
                        &mut residual_cash,
                        &event.account_id,
                        event.currency,
                        cash_in_lieu,
                        policy.money_scale,
                    )?;
                }
            }

            PositionEventPayload::Distribution {
                kind,
                gross_amount,
                withholding,
                reinvested_lot_id,
                reinvested_quantity,
            } => {
                if gross_amount.amount().is_negative() || withholding.amount().is_negative() {
                    return Err(AccountingError::NonPositiveAmount);
                }
                ensure_currency(gross_amount.currency(), event.currency)?;
                ensure_currency(withholding.currency(), event.currency)?;
                let net_amount = Money::from_parts(
                    gross_amount.amount().rescale(policy.money_scale)?,
                    event.currency,
                )
                .checked_sub(&Money::from_parts(
                    withholding.amount().rescale(policy.money_scale)?,
                    event.currency,
                ))?;
                if net_amount.amount().is_negative() {
                    return Err(AccountingError::NonPositiveAmount);
                }

                match kind {
                    DistributionKind::CashDividend => {
                        add_residual_cash(
                            &mut residual_cash,
                            &event.account_id,
                            event.currency,
                            &net_amount,
                            policy.money_scale,
                        )?;
                    }
                    DistributionKind::ReturnOfCapital => {
                        add_residual_cash(
                            &mut residual_cash,
                            &event.account_id,
                            event.currency,
                            &net_amount,
                            policy.money_scale,
                        )?;
                        let open_ids: Vec<String> = lots
                            .values()
                            .filter(|l| {
                                l.status == LotStatus::Open
                                    && l.account_id == event.account_id
                                    && l.instrument_id == event.instrument_id
                            })
                            .map(|l| l.lot_id.clone())
                            .collect();
                        if !open_ids.is_empty() && !net_amount.amount().is_zero() {
                            let weights: Vec<Quantity> = open_ids
                                .iter()
                                .filter_map(|id| lots.get(id).map(|l| l.quantity_open))
                                .collect();
                            let alloc = allocate_pro_rata_basis(
                                &net_amount,
                                &weights,
                                policy.rounding_mode,
                            )?;
                            for (lot_id, roc_slice) in open_ids.into_iter().zip(alloc) {
                                let lot = lots
                                    .get_mut(&lot_id)
                                    .ok_or_else(|| AccountingError::LotNotFound(lot_id.clone()))?;
                                let reduction = if roc_slice
                                    .amount()
                                    .checked_cmp(lot.cost_basis_remaining.amount())?
                                    == Ordering::Greater
                                {
                                    lot.cost_basis_remaining
                                } else {
                                    roc_slice
                                };
                                let excess = roc_slice.checked_sub(&reduction)?;
                                lot.cost_basis_remaining =
                                    lot.cost_basis_remaining.checked_sub(&reduction)?;
                                lot.adjustment_chain.push(event.event_id.clone());
                                if !excess.amount().is_zero() {
                                    realized_events.push(RealizedEventRecord {
                                        event_id: event.event_id.clone(),
                                        account_id: event.account_id.clone(),
                                        instrument_id: event.instrument_id.clone(),
                                        currency: event.currency,
                                        lot_id,
                                        quantity_disposed: quantity_zero(policy.quantity_scale)?,
                                        basis_disposed: money_zero(
                                            event.currency,
                                            policy.money_scale,
                                        )?,
                                        proceeds: excess,
                                        realized_gain_loss: excess,
                                    });
                                }
                            }
                        }
                    }
                    DistributionKind::ReinvestedDistribution => {
                        let lot_id =
                            reinvested_lot_id
                                .as_deref()
                                .ok_or(AccountingError::InvalidField {
                                    field: "reinvested_lot_id",
                                    reason: "required for reinvested_distribution",
                                })?;
                        let req_qty = reinvested_quantity.ok_or(AccountingError::InvalidField {
                            field: "reinvested_quantity",
                            reason: "required for reinvested_distribution",
                        })?;
                        validate_id(lot_id, "reinvested_lot_id")?;
                        if lots.contains_key(lot_id) {
                            return Err(AccountingError::DuplicateLotId(lot_id.to_owned()));
                        }
                        if req_qty.value().is_zero() || req_qty.value().is_negative() {
                            return Err(AccountingError::NonPositiveAmount);
                        }
                        let qty_norm =
                            Quantity::from_decimal(req_qty.value().rescale(policy.quantity_scale)?);
                        lots.insert(
                            lot_id.to_owned(),
                            TaxLot {
                                lot_id: lot_id.to_owned(),
                                account_id: event.account_id.clone(),
                                instrument_id: event.instrument_id.clone(),
                                currency: event.currency,
                                source_event_id: event.event_id.clone(),
                                acquired_at: event.effective_at,
                                quantity_open: qty_norm,
                                quantity_closed: quantity_zero(policy.quantity_scale)?,
                                cost_basis_remaining: net_amount,
                                cost_basis_closed: money_zero(event.currency, policy.money_scale)?,
                                status: LotStatus::Open,
                                hold_flag: LotHoldFlag::None,
                                transferred_from_lot_id: None,
                                adjustment_chain: Vec::new(),
                            },
                        );
                    }
                }
            }

            PositionEventPayload::TransferOut {
                transfer_id,
                to_account_id,
                quantity,
                method,
                specific_lot_ids,
            } => {
                validate_id(transfer_id, "transfer_id")?;
                let qty_norm =
                    Quantity::from_decimal(quantity.value().rescale(policy.quantity_scale)?);
                let spec_norm: Vec<(String, Quantity)> = specific_lot_ids
                    .iter()
                    .map(|(id, q)| {
                        Ok((
                            id.clone(),
                            Quantity::from_decimal(q.value().rescale(policy.quantity_scale)?),
                        ))
                    })
                    .collect::<Result<Vec<_>, AccountingError>>()?;

                // Transfers preserve hold flags rather than blocking (only sales are blocked).
                let selected = select_lots_for_removal(
                    &lots,
                    &event.account_id,
                    &event.instrument_id,
                    &qty_norm,
                    *method,
                    &spec_norm,
                    false,
                )?;

                let mut moved_qty = quantity_zero(policy.quantity_scale)?;
                let mut moved_basis = money_zero(event.currency, policy.money_scale)?;
                let mut selected_lots: BTreeMap<String, (Quantity, Money)> = BTreeMap::new();
                for (lot_id, take_qty) in selected {
                    let lot = lots
                        .get_mut(&lot_id)
                        .ok_or_else(|| AccountingError::LotNotFound(lot_id.clone()))?;
                    let basis_removed = proportional_share_money(
                        &lot.cost_basis_remaining,
                        &take_qty,
                        &lot.quantity_open,
                        policy.rounding_mode,
                    )?;
                    lot.quantity_open = lot.quantity_open.checked_sub(&take_qty)?;
                    lot.quantity_closed = lot.quantity_closed.checked_add(&take_qty)?;
                    lot.cost_basis_remaining =
                        lot.cost_basis_remaining.checked_sub(&basis_removed)?;
                    lot.cost_basis_closed = lot.cost_basis_closed.checked_add(&basis_removed)?;
                    lot.adjustment_chain.push(event.event_id.clone());
                    if lot.quantity_open.value().is_zero() {
                        lot.status = LotStatus::Closed;
                    }
                    selected_lots.insert(lot_id, (take_qty, basis_removed));
                    moved_qty = moved_qty.checked_add(&take_qty)?;
                    moved_basis = moved_basis.checked_add(&basis_removed)?;
                }

                if in_flight.contains_key(transfer_id) {
                    return Err(AccountingError::TransferMismatch {
                        transfer_id: transfer_id.clone(),
                        reason: "duplicate unmatched transfer_out id",
                    });
                }

                in_flight.insert(
                    transfer_id.clone(),
                    InFlightTransfer {
                        out_event_id: event.event_id.clone(),
                        from_account_id: event.account_id.clone(),
                        to_account_id: to_account_id.clone(),
                        instrument_id: event.instrument_id.clone(),
                        total_qty: moved_qty,
                        total_basis: moved_basis,
                        selected_lots,
                    },
                );
            }

            PositionEventPayload::TransferIn {
                transfer_id,
                from_account_id,
                transferred_lots,
            } => {
                validate_id(transfer_id, "transfer_id")?;
                let mut total_in_qty = quantity_zero(policy.quantity_scale)?;
                let mut total_in_basis = money_zero(event.currency, policy.money_scale)?;

                for tl in transferred_lots {
                    validate_id(&tl.lot_id, "lot_id")?;
                    if lots.contains_key(&tl.lot_id) {
                        return Err(AccountingError::DuplicateLotId(tl.lot_id.clone()));
                    }
                    if tl.quantity.value().is_zero() || tl.quantity.value().is_negative() {
                        return Err(AccountingError::NonPositiveAmount);
                    }
                    if tl.cost_basis.amount().is_negative() {
                        return Err(AccountingError::NegativeBasis);
                    }
                    ensure_currency(tl.cost_basis.currency(), event.currency)?;
                    let q_norm =
                        Quantity::from_decimal(tl.quantity.value().rescale(policy.quantity_scale)?);
                    let b_norm = Money::from_parts(
                        tl.cost_basis.amount().rescale(policy.money_scale)?,
                        event.currency,
                    );
                    total_in_qty = total_in_qty.checked_add(&q_norm)?;
                    total_in_basis = total_in_basis.checked_add(&b_norm)?;
                }

                // Standalone external inbound transfers without a prior local TransferOut are permitted;
                // paired internal transfers must match account, instrument, quantity, basis, and per-lot provenance.
                let mut adjustment_prefix: Vec<String> = Vec::new();
                if let Some(expected) = in_flight.remove(transfer_id) {
                    if expected.from_account_id != *from_account_id
                        || expected.to_account_id != event.account_id
                        || expected.instrument_id != event.instrument_id
                    {
                        return Err(AccountingError::TransferMismatch {
                            transfer_id: transfer_id.clone(),
                            reason: "account or instrument does not match transfer_out",
                        });
                    }
                    if expected.total_qty.value() != total_in_qty.value()
                        || expected.total_basis != total_in_basis
                    {
                        return Err(AccountingError::TransferMismatch {
                            transfer_id: transfer_id.clone(),
                            reason: "quantity or cost basis does not match transfer_out",
                        });
                    }
                    let mut incoming_by_src: BTreeMap<String, (Quantity, Money)> = BTreeMap::new();
                    for tl in transferred_lots {
                        let Some(src_lot_id) = tl.transferred_from_lot_id.as_deref() else {
                            return Err(AccountingError::TransferMismatch {
                                transfer_id: transfer_id.clone(),
                                reason: "transferred_from_lot_id required for paired transfer_in",
                            });
                        };
                        if !expected.selected_lots.contains_key(src_lot_id) {
                            return Err(AccountingError::TransferMismatch {
                                transfer_id: transfer_id.clone(),
                                reason: "transferred_from_lot_id not selected by transfer_out",
                            });
                        }
                        let q_norm = Quantity::from_decimal(
                            tl.quantity.value().rescale(policy.quantity_scale)?,
                        );
                        let b_norm = Money::from_parts(
                            tl.cost_basis.amount().rescale(policy.money_scale)?,
                            event.currency,
                        );
                        let entry = incoming_by_src.entry(src_lot_id.to_owned()).or_insert((
                            quantity_zero(policy.quantity_scale)?,
                            money_zero(event.currency, policy.money_scale)?,
                        ));
                        entry.0 = entry.0.checked_add(&q_norm)?;
                        entry.1 = entry.1.checked_add(&b_norm)?;
                    }
                    for (src_id, (exp_q, exp_b)) in &expected.selected_lots {
                        let Some((got_q, got_b)) = incoming_by_src.get(src_id) else {
                            return Err(AccountingError::TransferMismatch {
                                transfer_id: transfer_id.clone(),
                                reason: "selected transfer_out lot missing from transfer_in",
                            });
                        };
                        if got_q.value() != exp_q.value() || got_b != exp_b {
                            return Err(AccountingError::TransferMismatch {
                                transfer_id: transfer_id.clone(),
                                reason: "per-lot quantity or basis does not match transfer_out",
                            });
                        }
                    }
                    adjustment_prefix.push(expected.out_event_id);
                }

                for tl in transferred_lots {
                    let q_norm =
                        Quantity::from_decimal(tl.quantity.value().rescale(policy.quantity_scale)?);
                    let b_norm = Money::from_parts(
                        tl.cost_basis.amount().rescale(policy.money_scale)?,
                        event.currency,
                    );
                    let mut chain = adjustment_prefix.clone();
                    chain.push(event.event_id.clone());
                    lots.insert(
                        tl.lot_id.clone(),
                        TaxLot {
                            lot_id: tl.lot_id.clone(),
                            account_id: event.account_id.clone(),
                            instrument_id: event.instrument_id.clone(),
                            currency: event.currency,
                            source_event_id: event.event_id.clone(),
                            acquired_at: tl.acquired_at,
                            quantity_open: q_norm,
                            quantity_closed: quantity_zero(policy.quantity_scale)?,
                            cost_basis_remaining: b_norm,
                            cost_basis_closed: money_zero(event.currency, policy.money_scale)?,
                            status: LotStatus::Open,
                            hold_flag: tl.hold_flag,
                            transferred_from_lot_id: tl.transferred_from_lot_id.clone(),
                            adjustment_chain: chain,
                        },
                    );
                }
            }

            PositionEventPayload::SetLotHold { lot_id, hold_flag } => {
                let lot = lots
                    .get_mut(lot_id)
                    .ok_or_else(|| AccountingError::LotNotFound(lot_id.clone()))?;
                if lot.account_id != event.account_id || lot.instrument_id != event.instrument_id {
                    return Err(AccountingError::LotNotFound(lot_id.clone()));
                }
                lot.hold_flag = *hold_flag;
                lot.adjustment_chain.push(event.event_id.clone());
            }
        }
    }

    // Aggregate position projections from lots.
    let mut pos_map: BTreeMap<(LedgerAccountId, InstrumentId), PositionProjection> =
        BTreeMap::new();
    for lot in lots.values() {
        let key = (lot.account_id.clone(), lot.instrument_id.clone());
        let pos = match pos_map.get_mut(&key) {
            Some(existing) => existing,
            None => {
                pos_map.insert(
                    key.clone(),
                    PositionProjection {
                        account_id: lot.account_id.clone(),
                        instrument_id: lot.instrument_id.clone(),
                        currency: lot.currency,
                        quantity: quantity_zero(policy.quantity_scale)?,
                        total_cost_basis: money_zero(lot.currency, policy.money_scale)?,
                        has_unknown_basis: false,
                        has_discrepancy_hold: false,
                        open_lot_count: 0,
                        closed_lot_count: 0,
                    },
                );
                match pos_map.get_mut(&key) {
                    Some(inserted) => inserted,
                    None => return Err(AccountingError::Overflow),
                }
            }
        };
        if lot.status == LotStatus::Open {
            pos.quantity = pos.quantity.checked_add(&lot.quantity_open)?;
            pos.total_cost_basis = pos
                .total_cost_basis
                .checked_add(&lot.cost_basis_remaining)?;
            pos.open_lot_count += 1;
            if lot.hold_flag == LotHoldFlag::UnknownBasis {
                pos.has_unknown_basis = true;
            }
            if lot.hold_flag == LotHoldFlag::DiscrepancyHold {
                pos.has_discrepancy_hold = true;
            }
        } else {
            pos.closed_lot_count += 1;
        }
    }

    let positions: Vec<PositionProjection> = pos_map.into_values().collect();
    let mut lots_vec: Vec<TaxLot> = lots.into_values().collect();
    lots_vec.sort_by(|a, b| {
        a.account_id
            .cmp(&b.account_id)
            .then_with(|| a.instrument_id.cmp(&b.instrument_id))
            .then_with(|| a.acquired_at.cmp(&b.acquired_at))
            .then_with(|| a.lot_id.cmp(&b.lot_id))
    });

    let residual_cash_vec: Vec<ResidualCashBalance> = residual_cash
        .into_values()
        .map(|(account_id, currency, balance)| ResidualCashBalance {
            account_id,
            currency,
            balance,
        })
        .collect();

    let placeholder = ReplayResult {
        environment,
        policy_version: policy.policy_version.clone(),
        positions,
        lots: lots_vec,
        residual_cash: residual_cash_vec,
        realized_events,
        event_count: events.len() as u64,
        content_hash: sha256_hex(b""),
    };
    let canonical = to_canonical_replay_result(&placeholder);
    let payload = ReplayHashPayload {
        environment: canonical.environment,
        policy_version: &canonical.policy_version,
        positions: &canonical.positions,
        lots: &canonical.lots,
        residual_cash: &canonical.residual_cash,
        realized_events: &canonical.realized_events,
        event_count: canonical.event_count,
    };
    let bytes = serde_json::to_vec(&payload).map_err(|_| AccountingError::InvalidField {
        field: "replay_result",
        reason: "canonical JSON serialization failed",
    })?;
    let content_hash = sha256_hex(&bytes);

    Ok(ReplayResult {
        content_hash,
        ..placeholder
    })
}

/// Independently verifies that open tax lots sum strictly to position projections
/// with no negative quantities or negative cost basis (`Q200`).
pub fn verify_replay_conservation(result: &ReplayResult) -> Result<(), AccountingError> {
    let mut sum_by_pos: BTreeMap<(LedgerAccountId, InstrumentId), (Quantity, Money)> =
        BTreeMap::new();

    for lot in &result.lots {
        if lot.quantity_open.value().is_negative() || lot.quantity_closed.value().is_negative() {
            return Err(AccountingError::NonPositiveAmount);
        }
        if lot.cost_basis_remaining.amount().is_negative()
            || lot.cost_basis_closed.amount().is_negative()
        {
            return Err(AccountingError::NegativeBasis);
        }
        if lot.status == LotStatus::Open {
            let key = (lot.account_id.clone(), lot.instrument_id.clone());
            let entry = match sum_by_pos.get_mut(&key) {
                Some(existing) => existing,
                None => {
                    let q0 = quantity_zero(lot.quantity_open.scale())?;
                    let b0 = money_zero(lot.currency, lot.cost_basis_remaining.scale())?;
                    sum_by_pos.insert(key.clone(), (q0, b0));
                    match sum_by_pos.get_mut(&key) {
                        Some(inserted) => inserted,
                        None => return Err(AccountingError::Overflow),
                    }
                }
            };
            entry.0 = entry.0.checked_add(&lot.quantity_open)?;
            entry.1 = entry.1.checked_add(&lot.cost_basis_remaining)?;
        } else if !lot.quantity_open.value().is_zero()
            || !lot.cost_basis_remaining.amount().is_zero()
        {
            return Err(AccountingError::InvalidField {
                field: "tax_lot",
                reason: "closed lot must have zero open quantity and zero remaining basis",
            });
        }
    }

    for pos in &result.positions {
        let key = (pos.account_id.clone(), pos.instrument_id.clone());
        let (expected_q, expected_b) = match sum_by_pos.remove(&key) {
            Some(vals) => vals,
            None => {
                if !pos.quantity.value().is_zero() || !pos.total_cost_basis.amount().is_zero() {
                    return Err(AccountingError::InvalidField {
                        field: "position_projection",
                        reason: "non-zero position without open lots",
                    });
                }
                continue;
            }
        };
        if expected_q.value() != pos.quantity.value() {
            return Err(AccountingError::InvalidField {
                field: "position_projection",
                reason: "open lot quantity sum does not match position quantity",
            });
        }
        if expected_b != pos.total_cost_basis {
            return Err(AccountingError::InvalidField {
                field: "position_projection",
                reason: "open lot basis sum does not match position total_cost_basis",
            });
        }
    }

    if !sum_by_pos.is_empty() {
        return Err(AccountingError::InvalidField {
            field: "position_projection",
            reason: "open lots exist without a matching position projection",
        });
    }

    Ok(())
}

/// Checks exact structural and hash equality between two [`ReplayResult`] values (`Q200`).
pub fn compare_replay_results(expected: &ReplayResult, actual: &ReplayResult) -> bool {
    expected.content_hash == actual.content_hash && expected == actual
}
