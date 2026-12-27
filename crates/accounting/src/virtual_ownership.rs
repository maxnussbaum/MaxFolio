//! Pure deterministic virtual sleeve ownership allocation and reconciliation (`M03c`).
//!
//! Tracks virtual sleeve cash, positions, capital transfers, basis-preserving
//! internal position transfers, netted fill allocation (with partial fills),
//! fees, distributions, interest/margin attribution, corporate actions, and
//! shared physical cash reservations without fabricating spendable cash,
//! duplicate positions, fictitious tax lots, or synthetic taxable events.
//!
//! All allocation arithmetic reuses zero-allocation integer-mantissa kernels
//! from [`crate::kernels`]. Zero floating-point math, zero `unsafe`, zero panics.

use std::collections::{BTreeMap, BTreeSet};

use maxfolio_domain::{
    ContentHash, CurrencyCode, FixedDecimal, InstrumentId, JournalEntryId, LedgerAccountId, Money,
    RoundingMode, SleeveId, Timestamp, sha256_hex,
};
use serde::{Deserialize, Serialize};

use crate::kernels::{
    allocate_hamilton_i128, allocate_pro_rata_i128, allocate_with_residual_bucket_i128,
    check_borrowing_guard_i128, check_reservation_guard_i128,
};
use crate::projections::{DistributionKind, LotSelectionMethod};
use crate::types::{AccountingError, LedgerEnvironment, MAX_KEY_LEN};

/// Deterministic residual-distribution strategy for pro-rata virtual allocations (`Q620`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ResidualDistributionMode {
    /// Largest-remainder (Hamilton) method with deterministic `SleeveId` tie-break (default).
    LargestRemainder,
    /// Last sleeve (in canonical `SleeveId` order) absorbs the rounding remainder (matches M03b).
    LastSleeve,
    /// Rounding dust is held in a dedicated virtual rounding-residual bucket per `(account, currency)`.
    ResidualBucket,
}

impl ResidualDistributionMode {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::LargestRemainder => "largest_remainder",
            Self::LastSleeve => "last_sleeve",
            Self::ResidualBucket => "residual_bucket",
        }
    }

    pub fn parse(raw: &str) -> Result<Self, AccountingError> {
        match raw {
            "largest_remainder" => Ok(Self::LargestRemainder),
            "last_sleeve" => Ok(Self::LastSleeve),
            "residual_bucket" => Ok(Self::ResidualBucket),
            _ => Err(AccountingError::InvalidField {
                field: "residual_mode",
                reason: "expected largest_remainder, last_sleeve, or residual_bucket",
            }),
        }
    }
}

/// Versioned policy governing deterministic virtual ownership allocation and replay.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VirtualAllocationPolicy {
    pub policy_version: String,
    pub rounding_mode: RoundingMode,
    pub money_scale: u8,
    pub quantity_scale: u8,
    pub residual_mode: ResidualDistributionMode,
    pub default_lot_method: LotSelectionMethod,
}

impl VirtualAllocationPolicy {
    pub fn new(
        policy_version: &str,
        rounding_mode: RoundingMode,
        money_scale: u8,
        quantity_scale: u8,
        residual_mode: ResidualDistributionMode,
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
            residual_mode,
            default_lot_method,
        })
    }

    pub fn default_v1() -> Result<Self, AccountingError> {
        Self::new(
            "1",
            RoundingMode::HalfEven,
            2,
            6,
            ResidualDistributionMode::LargestRemainder,
            LotSelectionMethod::Fifo,
        )
    }
}

/// Explicit central approval authorizing bounded negative virtual cash for a sleeve (`Q48`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BorrowingApproval {
    pub approval_id: String,
    pub sleeve_id: SleeveId,
    pub approved_by: String,
    pub currency: CurrencyCode,
    pub max_borrowing: String,
    pub money_scale: u8,
    pub expires_at: Option<Timestamp>,
}

/// Allocation weight entry for a single sleeve (sorted deterministically by `sleeve_id`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SleeveAllocationWeight {
    pub sleeve_id: SleeveId,
    pub weight: String,
    pub weight_scale: u8,
}

/// Per-sleeve fill intention attached to a netted physical brokerage fill (`Q620`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SleeveFillIntent {
    pub sleeve_id: SleeveId,
    pub requested_qty: String,
    pub quantity_scale: u8,
    pub priority: u32,
}

/// Typed event payload for the append-only virtual ownership stream (`Q617`, `Q618`, `Q619`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum VirtualEventPayload {
    ExternalCashFlow {
        sleeve_id: SleeveId,
        amount: String,
        money_scale: u8,
        is_deposit: bool,
        borrowing_approval: Option<BorrowingApproval>,
    },
    CapitalTransfer {
        transfer_id: String,
        from_sleeve_id: SleeveId,
        to_sleeve_id: SleeveId,
        amount: String,
        money_scale: u8,
        borrowing_approval: Option<BorrowingApproval>,
    },
    PositionTransfer {
        transfer_id: String,
        from_sleeve_id: SleeveId,
        to_sleeve_id: SleeveId,
        instrument_id: InstrumentId,
        quantity: String,
        quantity_scale: u8,
        basis_transferred: String,
        money_scale: u8,
    },
    NettedFillAllocation {
        physical_fill_id: String,
        instrument_id: InstrumentId,
        is_buy: bool,
        filled_qty: String,
        quantity_scale: u8,
        total_notional: String,
        total_fees: String,
        money_scale: u8,
        intents: Vec<SleeveFillIntent>,
        internally_netted_qty: String,
        borrowing_approvals: Vec<BorrowingApproval>,
    },
    FeeAllocation {
        fee_id: String,
        total_amount: String,
        money_scale: u8,
        weights: Vec<SleeveAllocationWeight>,
        borrowing_approvals: Vec<BorrowingApproval>,
    },
    DistributionAttribution {
        distribution_id: String,
        instrument_id: InstrumentId,
        distribution_kind: DistributionKind,
        gross_amount: String,
        withholding: String,
        money_scale: u8,
        weights: Vec<SleeveAllocationWeight>,
    },
    InterestMarginAttribution {
        entry_id: String,
        is_expense: bool,
        total_amount: String,
        money_scale: u8,
        weights: Vec<SleeveAllocationWeight>,
        borrowing_approvals: Vec<BorrowingApproval>,
    },
    CorporateActionAttribution {
        action_id: String,
        instrument_id: InstrumentId,
        numerator: u64,
        denominator: u64,
        cash_in_lieu: String,
        money_scale: u8,
        weights: Vec<SleeveAllocationWeight>,
    },
    ReserveFunds {
        reservation_id: String,
        sleeve_id: SleeveId,
        amount: String,
        money_scale: u8,
        physical_cash_ceiling: String,
    },
    ReleaseReservation {
        reservation_id: String,
        sleeve_id: SleeveId,
        amount: String,
        money_scale: u8,
    },
}

impl VirtualEventPayload {
    pub const fn kind_str(&self) -> &'static str {
        match self {
            Self::ExternalCashFlow { .. } => "external_cash_flow",
            Self::CapitalTransfer { .. } => "capital_transfer",
            Self::PositionTransfer { .. } => "position_transfer",
            Self::NettedFillAllocation { .. } => "netted_fill_allocation",
            Self::FeeAllocation { .. } => "fee_allocation",
            Self::DistributionAttribution { .. } => "distribution_attribution",
            Self::InterestMarginAttribution { .. } => "interest_margin_attribution",
            Self::CorporateActionAttribution { .. } => "corporate_action_attribution",
            Self::ReserveFunds { .. } => "reserve_funds",
            Self::ReleaseReservation { .. } => "release_reservation",
        }
    }
}

/// Append-only virtual ownership event envelope.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VirtualOwnershipEvent {
    pub event_id: String,
    pub environment: LedgerEnvironment,
    pub sequence_no: u64,
    pub effective_at: Timestamp,
    pub recorded_at: Timestamp,
    pub linked_journal_entry_id: Option<JournalEntryId>,
    pub account_id: LedgerAccountId,
    pub currency: CurrencyCode,
    pub payload: VirtualEventPayload,
}

/// Rebuilt virtual cash projection for a single `(account_id, sleeve_id, currency)`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VirtualSleeveCash {
    pub account_id: LedgerAccountId,
    pub sleeve_id: SleeveId,
    pub currency: CurrencyCode,
    pub balance: String,
    pub reserved: String,
    pub borrowed: String,
    pub money_scale: u8,
}

/// Rebuilt virtual position projection for a single `(account_id, sleeve_id, instrument_id)`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VirtualSleevePosition {
    pub account_id: LedgerAccountId,
    pub sleeve_id: SleeveId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    pub quantity: String,
    pub quantity_scale: u8,
    pub cost_basis: String,
    pub money_scale: u8,
}

/// Active or released shared physical cash reservation attributed to a sleeve.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VirtualReservation {
    pub reservation_id: String,
    pub account_id: LedgerAccountId,
    pub sleeve_id: SleeveId,
    pub currency: CurrencyCode,
    pub amount: String,
    pub money_scale: u8,
    pub is_active: bool,
}

/// Unallocated rounding residual bucket per `(account_id, currency)`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VirtualRoundingResidual {
    pub account_id: LedgerAccountId,
    pub currency: CurrencyCode,
    pub amount: String,
    pub money_scale: u8,
}

/// Explicit audit classification separating internal transfers from economic/taxable events (`Q618`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VirtualAuditEntry {
    pub event_id: String,
    pub event_kind: String,
    pub account_id: LedgerAccountId,
    pub currency: CurrencyCode,
    pub is_internal_transfer: bool,
    pub is_external_flow: bool,
    pub is_economic_pnl: bool,
    pub is_taxable_event: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub internally_netted_qty: Option<String>,
}

/// Complete deterministic virtual ownership replay output with canonical SHA-256 hash.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VirtualOwnershipReplayResult {
    pub environment: LedgerEnvironment,
    pub policy_version: String,
    pub residual_mode: ResidualDistributionMode,
    pub sleeve_cash: Vec<VirtualSleeveCash>,
    pub sleeve_positions: Vec<VirtualSleevePosition>,
    pub reservations: Vec<VirtualReservation>,
    pub rounding_residuals: Vec<VirtualRoundingResidual>,
    pub audit_trail: Vec<VirtualAuditEntry>,
    pub event_count: u64,
    pub content_hash: ContentHash,
}

/// Authoritative physical cash balance snapshot for reconciliation (`Q191`, `Q623`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PhysicalCashBalance {
    pub account_id: LedgerAccountId,
    pub currency: CurrencyCode,
    pub balance: String,
    pub money_scale: u8,
}

/// Authoritative physical position snapshot for reconciliation (`Q191`, `Q623`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PhysicalPositionBalance {
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    pub quantity: String,
    pub quantity_scale: u8,
    pub cost_basis: String,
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

fn fixed_to_scaled_i128(value: &FixedDecimal, target_scale: u8) -> Result<i128, AccountingError> {
    let rescaled = value.rescale(target_scale)?;
    let dec = rust_decimal::Decimal::from_str_exact(&rescaled.to_decimal_string())
        .map_err(|_| AccountingError::Overflow)?;
    let scale_diff = u32::from(target_scale)
        .checked_sub(dec.scale())
        .ok_or(AccountingError::Overflow)?;
    let factor = 10i128
        .checked_pow(scale_diff)
        .ok_or(AccountingError::Overflow)?;
    dec.mantissa()
        .checked_mul(factor)
        .ok_or(AccountingError::Overflow)
}

fn parse_scaled_i128(raw: &str, scale: u8, target_scale: u8) -> Result<i128, AccountingError> {
    let parsed = FixedDecimal::parse(raw, scale)?;
    fixed_to_scaled_i128(&parsed, target_scale)
}

fn format_scaled_i128(mantissa: i128, scale: u8) -> Result<String, AccountingError> {
    Ok(FixedDecimal::from_i128_with_scale(mantissa, scale)?.to_decimal_string())
}

/// Allocates non-negative `total` across `weights` sorted deterministically by `sleeve_id`.
///
/// Returns `(allocated_per_sorted_sleeve, residual_bucket_amount)` such that
/// `sum(allocated) + residual == total` exactly.
pub fn allocate_across_sleeves(
    total: &Money,
    weights: &[SleeveAllocationWeight],
    policy: &VirtualAllocationPolicy,
) -> Result<(Vec<(SleeveId, Money)>, Money), AccountingError> {
    if weights.is_empty() {
        return Err(AccountingError::InvalidAllocationWeights {
            reason: "weights must be non-empty",
        });
    }
    let scale = policy.money_scale;
    let currency = total.currency();
    let total_mantissa = fixed_to_scaled_i128(total.amount(), scale)?;
    if total_mantissa < 0 {
        return Err(AccountingError::NegativeBasis);
    }

    let common_scale = weights.iter().map(|w| w.weight_scale).max().unwrap_or(0);
    let mut sorted: Vec<(&SleeveId, i128)> = Vec::with_capacity(weights.len());
    let mut seen = BTreeSet::new();
    for entry in weights {
        if !seen.insert(entry.sleeve_id.as_str().to_owned()) {
            return Err(AccountingError::InvalidAllocationWeights {
                reason: "duplicate sleeve_id in allocation weights",
            });
        }
        let w_val = parse_scaled_i128(&entry.weight, entry.weight_scale, common_scale)?;
        if w_val < 0 {
            return Err(AccountingError::InvalidAllocationWeights {
                reason: "allocation weight must be non-negative",
            });
        }
        sorted.push((&entry.sleeve_id, w_val));
    }
    sorted.sort_by(|a, b| a.0.as_str().cmp(b.0.as_str()));

    let raw_weights: Vec<i128> = sorted.iter().map(|(_, w)| *w).collect();
    let mut out = vec![0i128; raw_weights.len()];

    let residual_mantissa = match policy.residual_mode {
        ResidualDistributionMode::LargestRemainder => {
            allocate_hamilton_i128(total_mantissa, &raw_weights, &mut out)?
        }
        ResidualDistributionMode::LastSleeve => {
            let weight_sum: i128 = raw_weights.iter().copied().sum();
            if weight_sum == 0 {
                total_mantissa
            } else {
                allocate_pro_rata_i128(
                    total_mantissa,
                    &raw_weights,
                    &mut out,
                    policy.rounding_mode,
                )?;
                0
            }
        }
        ResidualDistributionMode::ResidualBucket => {
            allocate_with_residual_bucket_i128(total_mantissa, &raw_weights, &mut out)?
        }
    };

    let allocated = sorted
        .into_iter()
        .zip(out)
        .map(|((sleeve_id, _), share)| {
            let amount = FixedDecimal::from_i128_with_scale(share, scale)?;
            Ok((sleeve_id.clone(), Money::from_parts(amount, currency)))
        })
        .collect::<Result<Vec<_>, AccountingError>>()?;

    let residual = Money::from_parts(
        FixedDecimal::from_i128_with_scale(residual_mantissa, scale)?,
        currency,
    );
    Ok((allocated, residual))
}

fn allocate_qty_i128(
    total: i128,
    weights: &[i128],
    policy: &VirtualAllocationPolicy,
) -> Result<(Vec<i128>, i128), AccountingError> {
    let mut out = vec![0i128; weights.len()];
    let residual = match policy.residual_mode {
        ResidualDistributionMode::LargestRemainder => {
            allocate_hamilton_i128(total, weights, &mut out)?
        }
        ResidualDistributionMode::LastSleeve => {
            let weight_sum: i128 = weights.iter().copied().sum();
            if weight_sum == 0 {
                total
            } else {
                allocate_pro_rata_i128(total, weights, &mut out, policy.rounding_mode)?;
                0
            }
        }
        ResidualDistributionMode::ResidualBucket => {
            allocate_with_residual_bucket_i128(total, weights, &mut out)?
        }
    };
    Ok((out, residual))
}

fn resolve_borrowing_limit(
    sleeve_id: &SleeveId,
    currency: CurrencyCode,
    effective_at: Timestamp,
    money_scale: u8,
    approvals: &[BorrowingApproval],
) -> Result<i128, AccountingError> {
    let mut limit: i128 = 0;
    for approval in approvals {
        if approval.sleeve_id != *sleeve_id {
            continue;
        }
        validate_id(&approval.approval_id, "approval_id")?;
        validate_id(&approval.approved_by, "approved_by")?;
        if approval.currency != currency {
            return Err(AccountingError::CurrencyMismatch {
                expected: currency,
                actual: approval.currency,
            });
        }
        if let Some(expires_at) = approval.expires_at
            && expires_at.as_unix_nanos() < effective_at.as_unix_nanos()
        {
            return Err(AccountingError::InvalidField {
                field: "borrowing_approval.expires_at",
                reason: "borrowing approval has expired before event effective_at",
            });
        }
        let parsed = parse_scaled_i128(&approval.max_borrowing, approval.money_scale, money_scale)?;
        if parsed < 0 {
            return Err(AccountingError::InvalidField {
                field: "borrowing_approval.max_borrowing",
                reason: "must be non-negative",
            });
        }
        limit = limit.checked_add(parsed).ok_or(AccountingError::Overflow)?;
    }
    Ok(limit)
}

type CashKey = (String, String, String);
type CashEntry = (LedgerAccountId, SleeveId, CurrencyCode, i128);
type CashMap = BTreeMap<CashKey, CashEntry>;
type PosEntry = (
    LedgerAccountId,
    SleeveId,
    InstrumentId,
    CurrencyCode,
    i128,
    i128,
);
type PosMap = BTreeMap<CashKey, PosEntry>;

fn apply_cash_delta(
    cash_map: &mut CashMap,
    account_id: &LedgerAccountId,
    sleeve_id: &SleeveId,
    currency: CurrencyCode,
    delta: i128,
    approved_limit: i128,
    money_scale: u8,
) -> Result<(), AccountingError> {
    let key = (
        account_id.as_str().to_owned(),
        sleeve_id.as_str().to_owned(),
        currency.as_str().to_owned(),
    );
    let current = cash_map.get(&key).map_or(0, |v| v.3);
    let next = match check_borrowing_guard_i128(current, delta, approved_limit) {
        Ok(v) => v,
        Err(AccountingError::BorrowingNotApproved { .. }) => {
            let projected = current
                .checked_add(delta)
                .ok_or(AccountingError::Overflow)?;
            let deficit = projected.checked_neg().ok_or(AccountingError::Overflow)?;
            return Err(AccountingError::BorrowingNotApproved {
                sleeve_id: sleeve_id.as_str().to_owned(),
                deficit: format_scaled_i128(deficit, money_scale)?,
                approved_limit: format_scaled_i128(approved_limit, money_scale)?,
            });
        }
        Err(other) => return Err(other),
    };
    cash_map.insert(key, (account_id.clone(), sleeve_id.clone(), currency, next));
    Ok(())
}

fn add_residual_bucket(
    residuals: &mut BTreeMap<(String, String), (LedgerAccountId, CurrencyCode, i128)>,
    account_id: &LedgerAccountId,
    currency: CurrencyCode,
    delta: i128,
) -> Result<(), AccountingError> {
    if delta == 0 {
        return Ok(());
    }
    let key = (account_id.as_str().to_owned(), currency.as_str().to_owned());
    let current = residuals.get(&key).map_or(0, |v| v.2);
    let next = current
        .checked_add(delta)
        .ok_or(AccountingError::Overflow)?;
    residuals.insert(key, (account_id.clone(), currency, next));
    Ok(())
}

fn sort_weights(
    weights: &[SleeveAllocationWeight],
    target_scale: u8,
) -> Result<Vec<(SleeveId, i128)>, AccountingError> {
    if weights.is_empty() {
        return Err(AccountingError::InvalidAllocationWeights {
            reason: "weights must be non-empty",
        });
    }
    let common_scale = weights
        .iter()
        .map(|w| w.weight_scale)
        .max()
        .unwrap_or(0)
        .max(target_scale);
    let mut seen = BTreeSet::new();
    let mut sorted = Vec::with_capacity(weights.len());
    for entry in weights {
        if !seen.insert(entry.sleeve_id.as_str().to_owned()) {
            return Err(AccountingError::InvalidAllocationWeights {
                reason: "duplicate sleeve_id in allocation weights",
            });
        }
        let w = parse_scaled_i128(&entry.weight, entry.weight_scale, common_scale)?;
        if w < 0 {
            return Err(AccountingError::InvalidAllocationWeights {
                reason: "allocation weight must be non-negative",
            });
        }
        sorted.push((entry.sleeve_id.clone(), w));
    }
    sorted.sort_by(|a, b| a.0.as_str().cmp(b.0.as_str()));
    Ok(sorted)
}

/// Computes canonical SHA-256 content hash for a single [`VirtualOwnershipEvent`].
pub fn hash_virtual_event(event: &VirtualOwnershipEvent) -> Result<ContentHash, AccountingError> {
    let encoded = serde_json::to_vec(event).map_err(|_| AccountingError::InvalidField {
        field: "event",
        reason: "failed to serialize virtual ownership event",
    })?;
    Ok(sha256_hex(&encoded))
}

/// Deterministically replays append-only virtual ownership events into rebuilt
/// sleeve cash, sleeve positions, shared reservations, rounding residuals, and
/// explicit economic/taxable audit classifications.
///
/// Empty slices return `Err(AccountingError::InvalidField)` because the event
/// envelope carries the `environment` tag; callers must handle empty streams
/// beforehand (as `backend/maxfolio/virtual_ownership.py` does).
pub fn replay_virtual_ownership(
    events: &[VirtualOwnershipEvent],
    policy: &VirtualAllocationPolicy,
) -> Result<VirtualOwnershipReplayResult, AccountingError> {
    let environment = match events.first() {
        Some(first) => first.environment,
        None => {
            return Err(AccountingError::InvalidField {
                field: "events",
                reason: "cannot replay empty virtual ownership event stream without environment",
            });
        }
    };

    let mut seen_ids = BTreeSet::new();
    let mut ordered: Vec<&VirtualOwnershipEvent> = Vec::with_capacity(events.len());
    for event in events {
        validate_id(&event.event_id, "event_id")?;
        if event.environment != environment {
            return Err(AccountingError::EnvironmentMismatch {
                expected: environment,
                actual: event.environment,
            });
        }
        if !seen_ids.insert(event.event_id.clone()) {
            return Err(AccountingError::DuplicateEventId(event.event_id.clone()));
        }
        ordered.push(event);
    }

    ordered.sort_by(|a, b| {
        a.effective_at
            .as_unix_nanos()
            .cmp(&b.effective_at.as_unix_nanos())
            .then_with(|| {
                a.recorded_at
                    .as_unix_nanos()
                    .cmp(&b.recorded_at.as_unix_nanos())
            })
            .then_with(|| a.sequence_no.cmp(&b.sequence_no))
            .then_with(|| a.event_id.cmp(&b.event_id))
    });

    let money_scale = policy.money_scale;
    let qty_scale = policy.quantity_scale;

    let mut cash_map: CashMap = BTreeMap::new();
    let mut pos_map: PosMap = BTreeMap::new();
    let mut reservations_map: BTreeMap<
        String,
        (LedgerAccountId, SleeveId, CurrencyCode, i128, bool),
    > = BTreeMap::new();
    let mut residuals_map: BTreeMap<(String, String), (LedgerAccountId, CurrencyCode, i128)> =
        BTreeMap::new();
    let mut audit_trail: Vec<VirtualAuditEntry> = Vec::with_capacity(ordered.len());

    for event in &ordered {
        match &event.payload {
            VirtualEventPayload::ExternalCashFlow {
                sleeve_id,
                amount,
                money_scale: src_scale,
                is_deposit,
                borrowing_approval,
            } => {
                let raw = parse_scaled_i128(amount, *src_scale, money_scale)?;
                if raw <= 0 {
                    return Err(AccountingError::NonPositiveAmount);
                }
                let delta = if *is_deposit {
                    raw
                } else {
                    raw.checked_neg().ok_or(AccountingError::Overflow)?
                };
                let approvals: &[BorrowingApproval] = borrowing_approval.as_slice();
                let limit = resolve_borrowing_limit(
                    sleeve_id,
                    event.currency,
                    event.effective_at,
                    money_scale,
                    approvals,
                )?;
                apply_cash_delta(
                    &mut cash_map,
                    &event.account_id,
                    sleeve_id,
                    event.currency,
                    delta,
                    limit,
                    money_scale,
                )?;
                audit_trail.push(VirtualAuditEntry {
                    event_id: event.event_id.clone(),
                    event_kind: event.payload.kind_str().to_owned(),
                    account_id: event.account_id.clone(),
                    currency: event.currency,
                    is_internal_transfer: false,
                    is_external_flow: true,
                    is_economic_pnl: false,
                    is_taxable_event: false,
                    internally_netted_qty: None,
                });
            }
            VirtualEventPayload::CapitalTransfer {
                transfer_id,
                from_sleeve_id,
                to_sleeve_id,
                amount,
                money_scale: src_scale,
                borrowing_approval,
            } => {
                validate_id(transfer_id, "transfer_id")?;
                if from_sleeve_id == to_sleeve_id {
                    return Err(AccountingError::TransferMismatch {
                        transfer_id: transfer_id.clone(),
                        reason: "from_sleeve_id and to_sleeve_id must differ",
                    });
                }
                let raw = parse_scaled_i128(amount, *src_scale, money_scale)?;
                if raw <= 0 {
                    return Err(AccountingError::NonPositiveAmount);
                }
                let approvals: &[BorrowingApproval] = borrowing_approval.as_slice();
                let limit = resolve_borrowing_limit(
                    from_sleeve_id,
                    event.currency,
                    event.effective_at,
                    money_scale,
                    approvals,
                )?;
                let neg = raw.checked_neg().ok_or(AccountingError::Overflow)?;
                apply_cash_delta(
                    &mut cash_map,
                    &event.account_id,
                    from_sleeve_id,
                    event.currency,
                    neg,
                    limit,
                    money_scale,
                )?;
                apply_cash_delta(
                    &mut cash_map,
                    &event.account_id,
                    to_sleeve_id,
                    event.currency,
                    raw,
                    0,
                    money_scale,
                )?;
                // Internal capital transfers are strictly non-economic, non-external, non-taxable.
                audit_trail.push(VirtualAuditEntry {
                    event_id: event.event_id.clone(),
                    event_kind: event.payload.kind_str().to_owned(),
                    account_id: event.account_id.clone(),
                    currency: event.currency,
                    is_internal_transfer: true,
                    is_external_flow: false,
                    is_economic_pnl: false,
                    is_taxable_event: false,
                    internally_netted_qty: None,
                });
            }
            VirtualEventPayload::PositionTransfer {
                transfer_id,
                from_sleeve_id,
                to_sleeve_id,
                instrument_id,
                quantity,
                quantity_scale: src_qty_scale,
                basis_transferred,
                money_scale: src_money_scale,
            } => {
                validate_id(transfer_id, "transfer_id")?;
                if from_sleeve_id == to_sleeve_id {
                    return Err(AccountingError::TransferMismatch {
                        transfer_id: transfer_id.clone(),
                        reason: "from_sleeve_id and to_sleeve_id must differ",
                    });
                }
                let qty = parse_scaled_i128(quantity, *src_qty_scale, qty_scale)?;
                let basis = parse_scaled_i128(basis_transferred, *src_money_scale, money_scale)?;
                if qty <= 0 {
                    return Err(AccountingError::NonPositiveAmount);
                }
                if basis < 0 {
                    return Err(AccountingError::NegativeBasis);
                }
                let src_key = (
                    event.account_id.as_str().to_owned(),
                    from_sleeve_id.as_str().to_owned(),
                    instrument_id.as_str().to_owned(),
                );
                let (src_qty, src_basis) = match pos_map.get(&src_key) {
                    Some(existing) => (existing.4, existing.5),
                    None => (0, 0),
                };
                if qty > src_qty {
                    return Err(AccountingError::InsufficientPosition {
                        account_id: format!(
                            "{}/{}",
                            event.account_id.as_str(),
                            from_sleeve_id.as_str()
                        ),
                        instrument_id: instrument_id.as_str().to_owned(),
                        available: format_scaled_i128(src_qty, qty_scale)?,
                        requested: format_scaled_i128(qty, qty_scale)?,
                    });
                }
                if basis > src_basis {
                    return Err(AccountingError::NegativeBasis);
                }
                let new_src_qty = src_qty.checked_sub(qty).ok_or(AccountingError::Overflow)?;
                let new_src_basis = src_basis
                    .checked_sub(basis)
                    .ok_or(AccountingError::Overflow)?;
                pos_map.insert(
                    src_key,
                    (
                        event.account_id.clone(),
                        from_sleeve_id.clone(),
                        instrument_id.clone(),
                        event.currency,
                        new_src_qty,
                        new_src_basis,
                    ),
                );
                let dst_key = (
                    event.account_id.as_str().to_owned(),
                    to_sleeve_id.as_str().to_owned(),
                    instrument_id.as_str().to_owned(),
                );
                let (dst_qty, dst_basis) = match pos_map.get(&dst_key) {
                    Some(existing) => (existing.4, existing.5),
                    None => (0, 0),
                };
                let new_dst_qty = dst_qty.checked_add(qty).ok_or(AccountingError::Overflow)?;
                let new_dst_basis = dst_basis
                    .checked_add(basis)
                    .ok_or(AccountingError::Overflow)?;
                pos_map.insert(
                    dst_key,
                    (
                        event.account_id.clone(),
                        to_sleeve_id.clone(),
                        instrument_id.clone(),
                        event.currency,
                        new_dst_qty,
                        new_dst_basis,
                    ),
                );
                // Basis-preserving internal position transfer: never creates a synthetic taxable trade.
                audit_trail.push(VirtualAuditEntry {
                    event_id: event.event_id.clone(),
                    event_kind: event.payload.kind_str().to_owned(),
                    account_id: event.account_id.clone(),
                    currency: event.currency,
                    is_internal_transfer: true,
                    is_external_flow: false,
                    is_economic_pnl: false,
                    is_taxable_event: false,
                    internally_netted_qty: None,
                });
            }
            VirtualEventPayload::NettedFillAllocation {
                physical_fill_id,
                instrument_id,
                is_buy,
                filled_qty,
                quantity_scale: src_qty_scale,
                total_notional,
                total_fees,
                money_scale: src_money_scale,
                intents,
                internally_netted_qty,
                borrowing_approvals,
            } => {
                validate_id(physical_fill_id, "physical_fill_id")?;
                let qty_total = parse_scaled_i128(filled_qty, *src_qty_scale, qty_scale)?;
                let notional_total =
                    parse_scaled_i128(total_notional, *src_money_scale, money_scale)?;
                let fees_total = parse_scaled_i128(total_fees, *src_money_scale, money_scale)?;
                let netted_qty =
                    parse_scaled_i128(internally_netted_qty, *src_qty_scale, qty_scale)?;
                if qty_total <= 0 || notional_total < 0 || fees_total < 0 || netted_qty < 0 {
                    return Err(AccountingError::NonPositiveAmount);
                }
                if intents.is_empty() {
                    return Err(AccountingError::InvalidAllocationWeights {
                        reason: "netted fill intents must be non-empty",
                    });
                }

                // Canonical deterministic ordering by (priority, sleeve_id).
                let mut seen = BTreeSet::new();
                let mut sorted_intents: Vec<(u32, SleeveId, i128)> =
                    Vec::with_capacity(intents.len());
                for intent in intents {
                    if !seen.insert(intent.sleeve_id.as_str().to_owned()) {
                        return Err(AccountingError::InvalidAllocationWeights {
                            reason: "duplicate sleeve_id in fill intents",
                        });
                    }
                    let req =
                        parse_scaled_i128(&intent.requested_qty, intent.quantity_scale, qty_scale)?;
                    if req <= 0 {
                        return Err(AccountingError::NonPositiveAmount);
                    }
                    sorted_intents.push((intent.priority, intent.sleeve_id.clone(), req));
                }
                sorted_intents
                    .sort_by(|a, b| a.0.cmp(&b.0).then_with(|| a.1.as_str().cmp(b.1.as_str())));

                let weights: Vec<i128> = sorted_intents.iter().map(|(_, _, q)| *q).collect();
                let (qty_shares, qty_res) = allocate_qty_i128(qty_total, &weights, policy)?;
                if qty_res != 0 {
                    return Err(AccountingError::InvalidAllocationWeights {
                        reason: "netted fill quantity cannot leave unallocated shares",
                    });
                }
                let (notional_shares, notional_res) =
                    allocate_qty_i128(notional_total, &qty_shares, policy)?;
                let (fee_shares, fee_res) = allocate_qty_i128(fees_total, &qty_shares, policy)?;

                let signed_cash_res = if *is_buy {
                    let buy_res = notional_res
                        .checked_add(fee_res)
                        .ok_or(AccountingError::Overflow)?;
                    if buy_res != 0 {
                        return Err(AccountingError::InvalidAllocationWeights {
                            reason: "buy netted fill cost basis cannot leave unallocated residual under residual_bucket mode",
                        });
                    }
                    buy_res.checked_neg().ok_or(AccountingError::Overflow)?
                } else {
                    notional_res
                        .checked_sub(fee_res)
                        .ok_or(AccountingError::Overflow)?
                };

                add_residual_bucket(
                    &mut residuals_map,
                    &event.account_id,
                    event.currency,
                    signed_cash_res,
                )?;

                for (idx, (_, sleeve_id, _)) in sorted_intents.iter().enumerate() {
                    let s_qty = qty_shares[idx];
                    let s_notional = notional_shares[idx];
                    let s_fee = fee_shares[idx];
                    let limit = resolve_borrowing_limit(
                        sleeve_id,
                        event.currency,
                        event.effective_at,
                        money_scale,
                        borrowing_approvals,
                    )?;
                    let pos_key = (
                        event.account_id.as_str().to_owned(),
                        sleeve_id.as_str().to_owned(),
                        instrument_id.as_str().to_owned(),
                    );
                    let (cur_qty, cur_basis) = match pos_map.get(&pos_key) {
                        Some(existing) => (existing.4, existing.5),
                        None => (0, 0),
                    };
                    if *is_buy {
                        let cost = s_notional
                            .checked_add(s_fee)
                            .ok_or(AccountingError::Overflow)?;
                        let cash_delta = cost.checked_neg().ok_or(AccountingError::Overflow)?;
                        apply_cash_delta(
                            &mut cash_map,
                            &event.account_id,
                            sleeve_id,
                            event.currency,
                            cash_delta,
                            limit,
                            money_scale,
                        )?;
                        let new_qty = cur_qty
                            .checked_add(s_qty)
                            .ok_or(AccountingError::Overflow)?;
                        let new_basis = cur_basis
                            .checked_add(cost)
                            .ok_or(AccountingError::Overflow)?;
                        pos_map.insert(
                            pos_key,
                            (
                                event.account_id.clone(),
                                sleeve_id.clone(),
                                instrument_id.clone(),
                                event.currency,
                                new_qty,
                                new_basis,
                            ),
                        );
                    } else {
                        if s_qty > cur_qty {
                            return Err(AccountingError::InsufficientPosition {
                                account_id: format!(
                                    "{}/{}",
                                    event.account_id.as_str(),
                                    sleeve_id.as_str()
                                ),
                                instrument_id: instrument_id.as_str().to_owned(),
                                available: format_scaled_i128(cur_qty, qty_scale)?,
                                requested: format_scaled_i128(s_qty, qty_scale)?,
                            });
                        }
                        let proceeds = s_notional
                            .checked_sub(s_fee)
                            .ok_or(AccountingError::Overflow)?;
                        apply_cash_delta(
                            &mut cash_map,
                            &event.account_id,
                            sleeve_id,
                            event.currency,
                            proceeds,
                            limit,
                            money_scale,
                        )?;
                        let rem_qty = cur_qty
                            .checked_sub(s_qty)
                            .ok_or(AccountingError::Overflow)?;
                        let mut basis_split = [0i128; 2];
                        allocate_pro_rata_i128(
                            cur_basis,
                            &[s_qty, rem_qty],
                            &mut basis_split,
                            policy.rounding_mode,
                        )?;
                        let new_basis = basis_split[1];
                        pos_map.insert(
                            pos_key,
                            (
                                event.account_id.clone(),
                                sleeve_id.clone(),
                                instrument_id.clone(),
                                event.currency,
                                rem_qty,
                                new_basis,
                            ),
                        );
                    }
                }
                audit_trail.push(VirtualAuditEntry {
                    event_id: event.event_id.clone(),
                    event_kind: event.payload.kind_str().to_owned(),
                    account_id: event.account_id.clone(),
                    currency: event.currency,
                    is_internal_transfer: false,
                    is_external_flow: false,
                    is_economic_pnl: !*is_buy,
                    is_taxable_event: !*is_buy,
                    internally_netted_qty: Some(format_scaled_i128(netted_qty, qty_scale)?),
                });
            }
            VirtualEventPayload::FeeAllocation {
                fee_id,
                total_amount,
                money_scale: src_scale,
                weights,
                borrowing_approvals,
            } => {
                validate_id(fee_id, "fee_id")?;
                let total = parse_scaled_i128(total_amount, *src_scale, money_scale)?;
                if total < 0 {
                    return Err(AccountingError::NegativeBasis);
                }
                let sorted = sort_weights(weights, qty_scale)?;
                let raw_w: Vec<i128> = sorted.iter().map(|(_, w)| *w).collect();
                let (shares, res) = allocate_qty_i128(total, &raw_w, policy)?;
                add_residual_bucket(
                    &mut residuals_map,
                    &event.account_id,
                    event.currency,
                    res.checked_neg().ok_or(AccountingError::Overflow)?,
                )?;
                for ((sleeve_id, _), share) in sorted.iter().zip(shares) {
                    let limit = resolve_borrowing_limit(
                        sleeve_id,
                        event.currency,
                        event.effective_at,
                        money_scale,
                        borrowing_approvals,
                    )?;
                    let neg = share.checked_neg().ok_or(AccountingError::Overflow)?;
                    apply_cash_delta(
                        &mut cash_map,
                        &event.account_id,
                        sleeve_id,
                        event.currency,
                        neg,
                        limit,
                        money_scale,
                    )?;
                }
                audit_trail.push(VirtualAuditEntry {
                    event_id: event.event_id.clone(),
                    event_kind: event.payload.kind_str().to_owned(),
                    account_id: event.account_id.clone(),
                    currency: event.currency,
                    is_internal_transfer: false,
                    is_external_flow: false,
                    is_economic_pnl: true,
                    is_taxable_event: false,
                    internally_netted_qty: None,
                });
            }
            VirtualEventPayload::DistributionAttribution {
                distribution_id,
                instrument_id: _,
                distribution_kind,
                gross_amount,
                withholding,
                money_scale: src_scale,
                weights,
            } => {
                validate_id(distribution_id, "distribution_id")?;
                let gross = parse_scaled_i128(gross_amount, *src_scale, money_scale)?;
                let tax = parse_scaled_i128(withholding, *src_scale, money_scale)?;
                if gross < 0 || tax < 0 || tax > gross {
                    return Err(AccountingError::NegativeBasis);
                }
                let net = gross.checked_sub(tax).ok_or(AccountingError::Overflow)?;
                let sorted = sort_weights(weights, qty_scale)?;
                let raw_w: Vec<i128> = sorted.iter().map(|(_, w)| *w).collect();
                let (shares, res) = allocate_qty_i128(net, &raw_w, policy)?;
                add_residual_bucket(&mut residuals_map, &event.account_id, event.currency, res)?;
                for ((sleeve_id, _), share) in sorted.iter().zip(shares) {
                    apply_cash_delta(
                        &mut cash_map,
                        &event.account_id,
                        sleeve_id,
                        event.currency,
                        share,
                        0,
                        money_scale,
                    )?;
                }
                let is_taxable = !matches!(distribution_kind, DistributionKind::ReturnOfCapital);
                audit_trail.push(VirtualAuditEntry {
                    event_id: event.event_id.clone(),
                    event_kind: event.payload.kind_str().to_owned(),
                    account_id: event.account_id.clone(),
                    currency: event.currency,
                    is_internal_transfer: false,
                    is_external_flow: false,
                    is_economic_pnl: true,
                    is_taxable_event: is_taxable,
                    internally_netted_qty: None,
                });
            }
            VirtualEventPayload::InterestMarginAttribution {
                entry_id,
                is_expense,
                total_amount,
                money_scale: src_scale,
                weights,
                borrowing_approvals,
            } => {
                validate_id(entry_id, "entry_id")?;
                let total = parse_scaled_i128(total_amount, *src_scale, money_scale)?;
                if total < 0 {
                    return Err(AccountingError::NegativeBasis);
                }
                let sorted = sort_weights(weights, qty_scale)?;
                let raw_w: Vec<i128> = sorted.iter().map(|(_, w)| *w).collect();
                let (shares, res) = allocate_qty_i128(total, &raw_w, policy)?;
                let signed_res = if *is_expense {
                    res.checked_neg().ok_or(AccountingError::Overflow)?
                } else {
                    res
                };
                add_residual_bucket(
                    &mut residuals_map,
                    &event.account_id,
                    event.currency,
                    signed_res,
                )?;
                for ((sleeve_id, _), share) in sorted.iter().zip(shares) {
                    let delta = if *is_expense {
                        share.checked_neg().ok_or(AccountingError::Overflow)?
                    } else {
                        share
                    };
                    let limit = resolve_borrowing_limit(
                        sleeve_id,
                        event.currency,
                        event.effective_at,
                        money_scale,
                        borrowing_approvals,
                    )?;
                    apply_cash_delta(
                        &mut cash_map,
                        &event.account_id,
                        sleeve_id,
                        event.currency,
                        delta,
                        limit,
                        money_scale,
                    )?;
                }
                audit_trail.push(VirtualAuditEntry {
                    event_id: event.event_id.clone(),
                    event_kind: event.payload.kind_str().to_owned(),
                    account_id: event.account_id.clone(),
                    currency: event.currency,
                    is_internal_transfer: false,
                    is_external_flow: false,
                    is_economic_pnl: true,
                    is_taxable_event: !*is_expense,
                    internally_netted_qty: None,
                });
            }
            VirtualEventPayload::CorporateActionAttribution {
                action_id,
                instrument_id,
                numerator,
                denominator,
                cash_in_lieu,
                money_scale: src_scale,
                weights,
            } => {
                validate_id(action_id, "action_id")?;
                if *numerator == 0 || *denominator == 0 {
                    return Err(AccountingError::InvalidSplitRatio);
                }
                let sorted = sort_weights(weights, qty_scale)?;
                let num_i128 = i128::from(*numerator);
                let den_i128 = i128::from(*denominator);
                let matching_keys: Vec<CashKey> = pos_map
                    .keys()
                    .filter(|(acct, _, inst)| {
                        acct == event.account_id.as_str() && inst == instrument_id.as_str()
                    })
                    .cloned()
                    .collect();
                if !matching_keys.is_empty() {
                    let pre_qtys: Vec<i128> = matching_keys
                        .iter()
                        .filter_map(|k| pos_map.get(k).map(|v| v.4))
                        .collect();
                    let total_pre: i128 = pre_qtys
                        .iter()
                        .copied()
                        .try_fold(0i128, |acc, v| acc.checked_add(v))
                        .ok_or(AccountingError::Overflow)?;
                    if total_pre > 0 {
                        let total_post = total_pre
                            .checked_mul(num_i128)
                            .ok_or(AccountingError::Overflow)?
                            .checked_div(den_i128)
                            .ok_or(AccountingError::Overflow)?;
                        let (post_shares, split_res) =
                            allocate_qty_i128(total_post, &pre_qtys, policy)?;
                        if split_res != 0 {
                            return Err(AccountingError::InvalidSplitRatio);
                        }
                        for (key, new_qty) in matching_keys.into_iter().zip(post_shares) {
                            if let Some(existing) = pos_map.get_mut(&key) {
                                existing.4 = new_qty;
                            }
                        }
                    }
                }
                let cil = parse_scaled_i128(cash_in_lieu, *src_scale, money_scale)?;
                if cil < 0 {
                    return Err(AccountingError::NegativeBasis);
                }
                if cil > 0 {
                    let raw_w: Vec<i128> = sorted.iter().map(|(_, w)| *w).collect();
                    let (shares, res) = allocate_qty_i128(cil, &raw_w, policy)?;
                    add_residual_bucket(
                        &mut residuals_map,
                        &event.account_id,
                        event.currency,
                        res,
                    )?;
                    for ((sleeve_id, _), share) in sorted.iter().zip(shares) {
                        apply_cash_delta(
                            &mut cash_map,
                            &event.account_id,
                            sleeve_id,
                            event.currency,
                            share,
                            0,
                            money_scale,
                        )?;
                    }
                }
                audit_trail.push(VirtualAuditEntry {
                    event_id: event.event_id.clone(),
                    event_kind: event.payload.kind_str().to_owned(),
                    account_id: event.account_id.clone(),
                    currency: event.currency,
                    is_internal_transfer: false,
                    is_external_flow: false,
                    is_economic_pnl: cil > 0,
                    is_taxable_event: cil > 0,
                    internally_netted_qty: None,
                });
            }
            VirtualEventPayload::ReserveFunds {
                reservation_id,
                sleeve_id,
                amount,
                money_scale: src_scale,
                physical_cash_ceiling,
            } => {
                validate_id(reservation_id, "reservation_id")?;
                if reservations_map.contains_key(reservation_id) {
                    return Err(AccountingError::DuplicateEventId(reservation_id.clone()));
                }
                let req = parse_scaled_i128(amount, *src_scale, money_scale)?;
                let ceiling = parse_scaled_i128(physical_cash_ceiling, *src_scale, money_scale)?;
                if req <= 0 {
                    return Err(AccountingError::NonPositiveAmount);
                }
                if ceiling < 0 {
                    return Err(AccountingError::NegativeBasis);
                }
                let existing_reserved: i128 = reservations_map
                    .values()
                    .filter(|(acct, _, ccy, _, active)| {
                        *active && acct == &event.account_id && *ccy == event.currency
                    })
                    .map(|(_, _, _, amt, _)| *amt)
                    .try_fold(0i128, |acc, v| acc.checked_add(v))
                    .ok_or(AccountingError::Overflow)?;
                match check_reservation_guard_i128(ceiling, existing_reserved, req) {
                    Ok(_) => {}
                    Err(AccountingError::InvalidField { .. }) => {
                        let available = ceiling
                            .checked_sub(existing_reserved)
                            .ok_or(AccountingError::Overflow)?;
                        return Err(AccountingError::ReservationExceeded {
                            account_id: event.account_id.as_str().to_owned(),
                            currency: event.currency,
                            available: format_scaled_i128(available, money_scale)?,
                            requested: format_scaled_i128(req, money_scale)?,
                        });
                    }
                    Err(other) => return Err(other),
                }
                reservations_map.insert(
                    reservation_id.clone(),
                    (
                        event.account_id.clone(),
                        sleeve_id.clone(),
                        event.currency,
                        req,
                        true,
                    ),
                );
                audit_trail.push(VirtualAuditEntry {
                    event_id: event.event_id.clone(),
                    event_kind: event.payload.kind_str().to_owned(),
                    account_id: event.account_id.clone(),
                    currency: event.currency,
                    is_internal_transfer: false,
                    is_external_flow: false,
                    is_economic_pnl: false,
                    is_taxable_event: false,
                    internally_netted_qty: None,
                });
            }
            VirtualEventPayload::ReleaseReservation {
                reservation_id,
                sleeve_id,
                amount,
                money_scale: src_scale,
            } => {
                validate_id(reservation_id, "reservation_id")?;
                let rel = parse_scaled_i128(amount, *src_scale, money_scale)?;
                if rel <= 0 {
                    return Err(AccountingError::NonPositiveAmount);
                }
                let entry = reservations_map
                    .get_mut(reservation_id)
                    .ok_or_else(|| AccountingError::ReservationNotFound(reservation_id.clone()))?;
                if entry.0 != event.account_id || entry.1 != *sleeve_id || entry.2 != event.currency
                {
                    return Err(AccountingError::ReservationNotFound(reservation_id.clone()));
                }
                if !entry.4 || rel > entry.3 {
                    return Err(AccountingError::InvalidField {
                        field: "amount",
                        reason: "release exceeds active reservation amount",
                    });
                }
                entry.3 = entry.3.checked_sub(rel).ok_or(AccountingError::Overflow)?;
                if entry.3 == 0 {
                    entry.4 = false;
                }
                audit_trail.push(VirtualAuditEntry {
                    event_id: event.event_id.clone(),
                    event_kind: event.payload.kind_str().to_owned(),
                    account_id: event.account_id.clone(),
                    currency: event.currency,
                    is_internal_transfer: false,
                    is_external_flow: false,
                    is_economic_pnl: false,
                    is_taxable_event: false,
                    internally_netted_qty: None,
                });
            }
        }
    }

    let mut reserved_by_sleeve: BTreeMap<(String, String, String), i128> = BTreeMap::new();
    let mut reserved_meta: BTreeMap<
        (String, String, String),
        (LedgerAccountId, SleeveId, CurrencyCode),
    > = BTreeMap::new();
    let mut reservations = Vec::with_capacity(reservations_map.len());
    for (reservation_id, (account_id, sleeve_id, currency, amt, is_active)) in reservations_map {
        if is_active {
            let key = (
                account_id.as_str().to_owned(),
                sleeve_id.as_str().to_owned(),
                currency.as_str().to_owned(),
            );
            let cur = reserved_by_sleeve.get(&key).copied().unwrap_or(0);
            reserved_by_sleeve.insert(
                key.clone(),
                cur.checked_add(amt).ok_or(AccountingError::Overflow)?,
            );
            reserved_meta
                .entry(key)
                .or_insert_with(|| (account_id.clone(), sleeve_id.clone(), currency));
        }
        reservations.push(VirtualReservation {
            reservation_id,
            account_id,
            sleeve_id,
            currency,
            amount: format_scaled_i128(amt, money_scale)?,
            money_scale,
            is_active,
        });
    }

    for (key, (account_id, sleeve_id, currency)) in reserved_meta {
        cash_map
            .entry(key)
            .or_insert((account_id, sleeve_id, currency, 0));
    }

    let mut sleeve_cash = Vec::with_capacity(cash_map.len());
    for (key, (account_id, sleeve_id, currency, bal)) in cash_map {
        let reserved = reserved_by_sleeve.get(&key).copied().unwrap_or(0);
        let borrowed = if bal < 0 {
            bal.checked_neg().ok_or(AccountingError::Overflow)?
        } else {
            0
        };
        sleeve_cash.push(VirtualSleeveCash {
            account_id,
            sleeve_id,
            currency,
            balance: format_scaled_i128(bal, money_scale)?,
            reserved: format_scaled_i128(reserved, money_scale)?,
            borrowed: format_scaled_i128(borrowed, money_scale)?,
            money_scale,
        });
    }

    let mut sleeve_positions = Vec::with_capacity(pos_map.len());
    for (_, (account_id, sleeve_id, instrument_id, currency, qty, basis)) in pos_map {
        sleeve_positions.push(VirtualSleevePosition {
            account_id,
            sleeve_id,
            instrument_id,
            currency,
            quantity: format_scaled_i128(qty, qty_scale)?,
            quantity_scale: qty_scale,
            cost_basis: format_scaled_i128(basis, money_scale)?,
            money_scale,
        });
    }

    let mut rounding_residuals = Vec::with_capacity(residuals_map.len());
    for (_, (account_id, currency, amt)) in residuals_map {
        rounding_residuals.push(VirtualRoundingResidual {
            account_id,
            currency,
            amount: format_scaled_i128(amt, money_scale)?,
            money_scale,
        });
    }

    let hash_input = serde_json::json!({
        "environment": environment,
        "policy_version": policy.policy_version,
        "residual_mode": policy.residual_mode,
        "sleeve_cash": sleeve_cash,
        "sleeve_positions": sleeve_positions,
        "reservations": reservations,
        "rounding_residuals": rounding_residuals,
        "audit_trail": audit_trail,
        "event_count": ordered.len() as u64,
    });
    let canonical_bytes =
        serde_json::to_vec(&hash_input).map_err(|_| AccountingError::InvalidField {
            field: "replay_result",
            reason: "failed to serialize canonical replay result",
        })?;
    let content_hash = sha256_hex(&canonical_bytes);

    Ok(VirtualOwnershipReplayResult {
        environment,
        policy_version: policy.policy_version.clone(),
        residual_mode: policy.residual_mode,
        sleeve_cash,
        sleeve_positions,
        reservations,
        rounding_residuals,
        audit_trail,
        event_count: ordered.len() as u64,
        content_hash,
    })
}

/// Verifies exact conservation between rebuilt virtual ownership and authoritative
/// physical brokerage balances (`Q191`, `Q623`).
pub fn verify_virtual_reconciliation(
    result: &VirtualOwnershipReplayResult,
    physical_cash: &[PhysicalCashBalance],
    physical_positions: &[PhysicalPositionBalance],
    policy: &VirtualAllocationPolicy,
) -> Result<(), AccountingError> {
    let money_scale = policy.money_scale;
    let qty_scale = policy.quantity_scale;

    let mut virtual_cash_totals: BTreeMap<(String, String), i128> = BTreeMap::new();
    for row in &result.sleeve_cash {
        let key = (
            row.account_id.as_str().to_owned(),
            row.currency.as_str().to_owned(),
        );
        let val = parse_scaled_i128(&row.balance, row.money_scale, money_scale)?;
        let cur = virtual_cash_totals.get(&key).copied().unwrap_or(0);
        virtual_cash_totals.insert(key, cur.checked_add(val).ok_or(AccountingError::Overflow)?);
    }
    for row in &result.rounding_residuals {
        let key = (
            row.account_id.as_str().to_owned(),
            row.currency.as_str().to_owned(),
        );
        let val = parse_scaled_i128(&row.amount, row.money_scale, money_scale)?;
        let cur = virtual_cash_totals.get(&key).copied().unwrap_or(0);
        virtual_cash_totals.insert(key, cur.checked_add(val).ok_or(AccountingError::Overflow)?);
    }

    let mut visited_cash: BTreeSet<(String, String)> = BTreeSet::new();
    for phys in physical_cash {
        let key = (
            phys.account_id.as_str().to_owned(),
            phys.currency.as_str().to_owned(),
        );
        visited_cash.insert(key.clone());
        let expected = parse_scaled_i128(&phys.balance, phys.money_scale, money_scale)?;
        let actual = virtual_cash_totals.get(&key).copied().unwrap_or(0);
        if actual != expected {
            return Err(AccountingError::ReconciliationMismatch {
                scope: "cash",
                key: format!("{}/{}", key.0, key.1),
                physical: format_scaled_i128(expected, money_scale)?,
                virtual_sum: format_scaled_i128(actual, money_scale)?,
            });
        }
    }
    for (key, actual) in &virtual_cash_totals {
        if !visited_cash.contains(key) && *actual != 0 {
            return Err(AccountingError::ReconciliationMismatch {
                scope: "cash",
                key: format!("{}/{}", key.0, key.1),
                physical: format_scaled_i128(0, money_scale)?,
                virtual_sum: format_scaled_i128(*actual, money_scale)?,
            });
        }
    }

    let mut virtual_pos_totals: BTreeMap<(String, String), (i128, i128)> = BTreeMap::new();
    for row in &result.sleeve_positions {
        let key = (
            row.account_id.as_str().to_owned(),
            row.instrument_id.as_str().to_owned(),
        );
        let q = parse_scaled_i128(&row.quantity, row.quantity_scale, qty_scale)?;
        let b = parse_scaled_i128(&row.cost_basis, row.money_scale, money_scale)?;
        let (cq, cb) = virtual_pos_totals.get(&key).copied().unwrap_or((0, 0));
        virtual_pos_totals.insert(
            key,
            (
                cq.checked_add(q).ok_or(AccountingError::Overflow)?,
                cb.checked_add(b).ok_or(AccountingError::Overflow)?,
            ),
        );
    }

    let mut visited_pos: BTreeSet<(String, String)> = BTreeSet::new();
    for phys in physical_positions {
        let key = (
            phys.account_id.as_str().to_owned(),
            phys.instrument_id.as_str().to_owned(),
        );
        visited_pos.insert(key.clone());
        let exp_q = parse_scaled_i128(&phys.quantity, phys.quantity_scale, qty_scale)?;
        let exp_b = parse_scaled_i128(&phys.cost_basis, phys.money_scale, money_scale)?;
        let (act_q, act_b) = virtual_pos_totals.get(&key).copied().unwrap_or((0, 0));
        if act_q != exp_q {
            return Err(AccountingError::ReconciliationMismatch {
                scope: "position_quantity",
                key: format!("{}/{}", key.0, key.1),
                physical: format_scaled_i128(exp_q, qty_scale)?,
                virtual_sum: format_scaled_i128(act_q, qty_scale)?,
            });
        }
        if act_b != exp_b {
            return Err(AccountingError::ReconciliationMismatch {
                scope: "position_cost_basis",
                key: format!("{}/{}", key.0, key.1),
                physical: format_scaled_i128(exp_b, money_scale)?,
                virtual_sum: format_scaled_i128(act_b, money_scale)?,
            });
        }
    }
    for (key, (act_q, act_b)) in &virtual_pos_totals {
        if visited_pos.contains(key) {
            continue;
        }
        if *act_q != 0 {
            return Err(AccountingError::ReconciliationMismatch {
                scope: "position_quantity",
                key: format!("{}/{}", key.0, key.1),
                physical: format_scaled_i128(0, qty_scale)?,
                virtual_sum: format_scaled_i128(*act_q, qty_scale)?,
            });
        }
        if *act_b != 0 {
            return Err(AccountingError::ReconciliationMismatch {
                scope: "position_cost_basis",
                key: format!("{}/{}", key.0, key.1),
                physical: format_scaled_i128(0, money_scale)?,
                virtual_sum: format_scaled_i128(*act_b, money_scale)?,
            });
        }
    }

    Ok(())
}
