//! Pure deterministic external reconciliation, discrepancy classification,
//! verification-gated resolution, protected/unmanaged positions, manual-trade
//! plan invalidation, freshness evaluation, and continuous invariants (`M03d`).
//!
//! Zero floating-point arithmetic, zero `unsafe`, zero panics. All monetary and
//! quantity comparisons use exact `rust_decimal::Decimal` derived from
//! [`maxfolio_domain::FixedDecimal`] with explicit versioned
//! [`ReconciliationPolicy`].

use std::collections::{BTreeMap, BTreeSet};

use maxfolio_domain::{
    ContentHash, CurrencyCode, DecisionId, FixedDecimal, InstrumentId, LedgerAccountId, SleeveId,
    Timestamp, sha256_hex,
};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

use crate::kernels::is_fresh_i64;
use crate::types::{AccountingError, LedgerEnvironment, MAX_KEY_LEN};

mod fd_serde {
    use maxfolio_domain::{FixedDecimal, MAX_SCALE};
    use serde::{Deserialize, Deserializer, Serializer, de};

    pub(crate) fn parse_fd(raw: &str) -> Result<FixedDecimal, String> {
        let trimmed = raw.trim();
        let scale = match trimmed.split_once('.') {
            Some((_, frac)) => frac.len().min(MAX_SCALE as usize) as u8,
            None => 0,
        };
        FixedDecimal::parse(trimmed, scale).map_err(|e| e.to_string())
    }

    pub fn serialize<S: Serializer>(val: &FixedDecimal, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(&val.to_decimal_string())
    }

    pub fn deserialize<'de, D: Deserializer<'de>>(
        deserializer: D,
    ) -> Result<FixedDecimal, D::Error> {
        let raw = String::deserialize(deserializer)?;
        parse_fd(&raw).map_err(de::Error::custom)
    }
}

mod opt_fd_serde {
    use maxfolio_domain::FixedDecimal;
    use serde::{Deserialize, Deserializer, Serializer, de};

    pub fn serialize<S: Serializer>(
        val: &Option<FixedDecimal>,
        serializer: S,
    ) -> Result<S::Ok, S::Error> {
        match val {
            Some(fd) => serializer.serialize_some(&fd.to_decimal_string()),
            None => serializer.serialize_none(),
        }
    }

    pub fn deserialize<'de, D: Deserializer<'de>>(
        deserializer: D,
    ) -> Result<Option<FixedDecimal>, D::Error> {
        let opt = Option::<String>::deserialize(deserializer)?;
        match opt {
            Some(raw) => super::fd_serde::parse_fd(&raw)
                .map(Some)
                .map_err(de::Error::custom),
            None => Ok(None),
        }
    }
}

fn fd_to_decimal(fd: &FixedDecimal) -> Result<Decimal, AccountingError> {
    fd.to_decimal_string()
        .parse::<Decimal>()
        .map_err(|_| AccountingError::InvalidField {
            field: "decimal",
            reason: "failed to convert FixedDecimal to Decimal",
        })
}

/// Reconciliation trigger mode (`Q198`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ReconciliationMode {
    Incremental,
    Daily,
    Startup,
    Pretrade,
}

impl ReconciliationMode {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Incremental => "incremental",
            Self::Daily => "daily",
            Self::Startup => "startup",
            Self::Pretrade => "pretrade",
        }
    }

    pub fn parse(raw: &str) -> Result<Self, AccountingError> {
        match raw {
            "incremental" => Ok(Self::Incremental),
            "daily" => Ok(Self::Daily),
            "startup" => Ok(Self::Startup),
            "pretrade" => Ok(Self::Pretrade),
            _ => Err(AccountingError::InvalidField {
                field: "mode",
                reason: "expected incremental, daily, startup, or pretrade",
            }),
        }
    }
}

/// History completeness marker on external snapshots and runs (`Q119`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum HistoryCompletenessFlag {
    Complete,
    Partial,
    MissingGap,
    Unverified,
}

impl HistoryCompletenessFlag {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Complete => "complete",
            Self::Partial => "partial",
            Self::MissingGap => "missing_gap",
            Self::Unverified => "unverified",
        }
    }

    pub const fn marks_analytics_stale(self) -> bool {
        !matches!(self, Self::Complete)
    }
}

/// 4-tier discrepancy severity (`Q197`, ordered ascending).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DiscrepancySeverity {
    Info,
    Warning,
    High,
    Critical,
}

impl DiscrepancySeverity {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Info => "info",
            Self::Warning => "warning",
            Self::High => "high",
            Self::Critical => "critical",
        }
    }
}

/// Granular operational impact scope (`Q197`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ImpactScope {
    Position,
    Cash,
    Lot,
    Sleeve,
    Account,
    Environment,
}

impl ImpactScope {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Position => "position",
            Self::Cash => "cash",
            Self::Lot => "lot",
            Self::Sleeve => "sleeve",
            Self::Account => "account",
            Self::Environment => "environment",
        }
    }
}

/// Closed classification of reconciliation discrepancies (`Q197`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DiscrepancyKind {
    RoundingResidualWithinTol,
    UnmanagedPositionDrift,
    IncompleteHistoryPartial,
    StaleSourceData,
    ManualTradeDetected,
    ProtectedPositionChanged,
    CashMismatch,
    PositionMismatch,
    LotMismatch,
    UnknownBasis,
    VirtualPhysicalMismatch,
    MissingHistoryGap,
    InvariantViolation,
}

impl DiscrepancyKind {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::RoundingResidualWithinTol => "rounding_residual_within_tol",
            Self::UnmanagedPositionDrift => "unmanaged_position_drift",
            Self::IncompleteHistoryPartial => "incomplete_history_partial",
            Self::StaleSourceData => "stale_source_data",
            Self::ManualTradeDetected => "manual_trade_detected",
            Self::ProtectedPositionChanged => "protected_position_changed",
            Self::CashMismatch => "cash_mismatch",
            Self::PositionMismatch => "position_mismatch",
            Self::LotMismatch => "lot_mismatch",
            Self::UnknownBasis => "unknown_basis",
            Self::VirtualPhysicalMismatch => "virtual_physical_mismatch",
            Self::MissingHistoryGap => "missing_history_gap",
            Self::InvariantViolation => "invariant_violation",
        }
    }

    /// Deterministic severity and fail-closed blocking matrix (`Q197`).
    pub const fn classification(self) -> (DiscrepancySeverity, bool) {
        match self {
            Self::RoundingResidualWithinTol => (DiscrepancySeverity::Info, false),
            Self::UnmanagedPositionDrift => (DiscrepancySeverity::Warning, false),
            Self::IncompleteHistoryPartial => (DiscrepancySeverity::Warning, true),
            Self::StaleSourceData => (DiscrepancySeverity::High, true),
            Self::ManualTradeDetected => (DiscrepancySeverity::High, true),
            Self::ProtectedPositionChanged => (DiscrepancySeverity::Critical, true),
            Self::CashMismatch => (DiscrepancySeverity::High, true),
            Self::PositionMismatch => (DiscrepancySeverity::High, true),
            Self::LotMismatch => (DiscrepancySeverity::High, true),
            Self::UnknownBasis => (DiscrepancySeverity::High, true),
            Self::VirtualPhysicalMismatch => (DiscrepancySeverity::Critical, true),
            Self::MissingHistoryGap => (DiscrepancySeverity::Critical, true),
            Self::InvariantViolation => (DiscrepancySeverity::Critical, true),
        }
    }
}

/// Lifecycle state of a discrepancy. Only `VerifiedResolved` unblocks operations.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DiscrepancyStatus {
    Open,
    EvidenceRecorded,
    Acknowledged,
    VerifiedResolved,
}

impl DiscrepancyStatus {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Open => "open",
            Self::EvidenceRecorded => "evidence_recorded",
            Self::Acknowledged => "acknowledged",
            Self::VerifiedResolved => "verified_resolved",
        }
    }

    pub const fn is_unresolved(self) -> bool {
        !matches!(self, Self::VerifiedResolved)
    }
}

/// Account/instrument/lot management designation (`Q125`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PositionDesignationKind {
    Managed,
    Protected,
    Unmanaged,
}

impl PositionDesignationKind {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Managed => "managed",
            Self::Protected => "protected",
            Self::Unmanaged => "unmanaged",
        }
    }
}

/// Decision type used for per-decision freshness checks (`Q123`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DecisionType {
    OrderExecution,
    Rebalance,
    RiskReport,
    Analytics,
    Research,
}

impl DecisionType {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::OrderExecution => "order_execution",
            Self::Rebalance => "rebalance",
            Self::RiskReport => "risk_report",
            Self::Analytics => "analytics",
            Self::Research => "research",
        }
    }
}

/// Versioned reconciliation tolerances and freshness policy.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ReconciliationPolicy {
    pub policy_version: String,
    #[serde(with = "fd_serde")]
    pub cash_tolerance: FixedDecimal,
    #[serde(with = "fd_serde")]
    pub quantity_tolerance: FixedDecimal,
    pub freshness_limits: BTreeMap<DecisionType, i64>,
}

impl ReconciliationPolicy {
    pub fn new(
        policy_version: &str,
        cash_tolerance: FixedDecimal,
        quantity_tolerance: FixedDecimal,
        freshness_limits: BTreeMap<DecisionType, i64>,
    ) -> Result<Self, AccountingError> {
        let trimmed = policy_version.trim();
        if trimmed.is_empty() || trimmed.len() > 64 {
            return Err(AccountingError::InvalidField {
                field: "policy_version",
                reason: "must be non-empty and at most 64 bytes",
            });
        }
        if fd_to_decimal(&cash_tolerance)? < Decimal::ZERO {
            return Err(AccountingError::InvalidField {
                field: "cash_tolerance",
                reason: "must be non-negative",
            });
        }
        if fd_to_decimal(&quantity_tolerance)? < Decimal::ZERO {
            return Err(AccountingError::InvalidField {
                field: "quantity_tolerance",
                reason: "must be non-negative",
            });
        }
        for max_age in freshness_limits.values() {
            if *max_age <= 0 {
                return Err(AccountingError::InvalidField {
                    field: "freshness_limits",
                    reason: "max_age_seconds must be strictly positive",
                });
            }
        }
        Ok(Self {
            policy_version: trimmed.to_owned(),
            cash_tolerance,
            quantity_tolerance,
            freshness_limits,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExternalCashSnapshot {
    pub ledger_account_id: LedgerAccountId,
    pub currency: CurrencyCode,
    #[serde(with = "fd_serde")]
    pub balance: FixedDecimal,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExternalPositionSnapshot {
    pub ledger_account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    #[serde(with = "fd_serde")]
    pub quantity: FixedDecimal,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExternalLotSnapshot {
    pub ledger_account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub lot_id: String,
    #[serde(with = "fd_serde")]
    pub quantity: FixedDecimal,
    pub has_unknown_basis: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExternalTradeRecord {
    pub external_trade_id: String,
    pub ledger_account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    #[serde(with = "fd_serde")]
    pub quantity_delta: FixedDecimal,
    pub executed_at: Timestamp,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExternalBrokerSnapshot {
    pub source_id: String,
    pub environment: LedgerEnvironment,
    pub as_of_at: Timestamp,
    pub completeness_flag: HistoryCompletenessFlag,
    pub cash: Vec<ExternalCashSnapshot>,
    pub positions: Vec<ExternalPositionSnapshot>,
    pub lots: Vec<ExternalLotSnapshot>,
    pub trades: Vec<ExternalTradeRecord>,
    #[serde(default)]
    pub covered_scopes: BTreeSet<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct InternalCashState {
    pub ledger_account_id: LedgerAccountId,
    pub currency: CurrencyCode,
    #[serde(with = "fd_serde")]
    pub balance: FixedDecimal,
    #[serde(with = "fd_serde")]
    pub reserved: FixedDecimal,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct InternalPositionState {
    pub ledger_account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    #[serde(with = "fd_serde")]
    pub quantity: FixedDecimal,
    pub has_unknown_basis: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct InternalLotState {
    pub ledger_account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub lot_id: String,
    #[serde(with = "fd_serde")]
    pub quantity: FixedDecimal,
    pub is_open: bool,
    pub has_unknown_basis: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct InternalVirtualCashState {
    pub ledger_account_id: LedgerAccountId,
    pub sleeve_id: SleeveId,
    pub currency: CurrencyCode,
    #[serde(with = "fd_serde")]
    pub balance: FixedDecimal,
    #[serde(with = "fd_serde")]
    pub reserved: FixedDecimal,
    #[serde(with = "fd_serde")]
    pub approved_borrowing_limit: FixedDecimal,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct InternalVirtualPositionState {
    pub ledger_account_id: LedgerAccountId,
    pub sleeve_id: SleeveId,
    pub instrument_id: InstrumentId,
    #[serde(with = "fd_serde")]
    pub quantity: FixedDecimal,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PositionDesignation {
    pub environment: LedgerEnvironment,
    pub ledger_account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub lot_id: Option<String>,
    pub kind: PositionDesignationKind,
    #[serde(default, with = "opt_fd_serde")]
    pub protected_quantity: Option<FixedDecimal>,
    pub reason: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PendingPlanRef {
    pub decision_id: DecisionId,
    pub ledger_account_id: LedgerAccountId,
    pub instrument_ids: BTreeSet<InstrumentId>,
    pub created_at: Timestamp,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct DiscrepancyRecord {
    pub discrepancy_id: String,
    pub scope_key: String,
    pub kind: DiscrepancyKind,
    pub severity: DiscrepancySeverity,
    pub impact_scope: ImpactScope,
    pub status: DiscrepancyStatus,
    pub blocks_operations: bool,
    pub expected_value: String,
    pub actual_value: String,
    pub delta_value: String,
    pub ledger_account_id: Option<LedgerAccountId>,
    pub instrument_id: Option<InstrumentId>,
    pub lot_id: Option<String>,
    pub sleeve_id: Option<SleeveId>,
    pub currency: Option<CurrencyCode>,
    pub detected_at: Timestamp,
    pub verified_run_id: Option<String>,
    pub content_hash: ContentHash,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PlanInvalidationRecord {
    pub invalidation_id: String,
    pub decision_id: DecisionId,
    pub triggering_discrepancy_id: String,
    pub external_trade_id: Option<String>,
    pub reason: String,
    pub invalidated_at: Timestamp,
    pub content_hash: ContentHash,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct InvariantCheckResult {
    pub invariant_name: String,
    pub passed: bool,
    pub scope: ImpactScope,
    pub key: String,
    pub detail: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BlockDecision {
    pub blocked: bool,
    pub blocking_discrepancy_ids: Vec<String>,
    pub max_severity: Option<DiscrepancySeverity>,
    pub reason: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct FreshnessCheckResult {
    pub decision_type: DecisionType,
    pub is_fresh: bool,
    pub age_seconds: i64,
    pub max_age_seconds: i64,
    pub reason: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ReconciliationRequest {
    pub run_id: String,
    pub environment: LedgerEnvironment,
    pub mode: ReconciliationMode,
    pub now: Timestamp,
    pub policy: ReconciliationPolicy,
    pub snapshot: ExternalBrokerSnapshot,
    pub internal_cash: Vec<InternalCashState>,
    pub internal_positions: Vec<InternalPositionState>,
    pub internal_lots: Vec<InternalLotState>,
    pub virtual_cash: Vec<InternalVirtualCashState>,
    pub virtual_positions: Vec<InternalVirtualPositionState>,
    pub designations: Vec<PositionDesignation>,
    pub known_external_trade_ids: BTreeSet<String>,
    pub pending_plans: Vec<PendingPlanRef>,
    pub existing_discrepancies: Vec<DiscrepancyRecord>,
    pub ledger_balanced: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ReconciliationResult {
    pub run_id: String,
    pub environment: LedgerEnvironment,
    pub mode: ReconciliationMode,
    pub completeness_flag: HistoryCompletenessFlag,
    pub analytics_stale: bool,
    pub blocks_all_execution: bool,
    pub new_discrepancies: Vec<DiscrepancyRecord>,
    pub resolved_discrepancy_ids: Vec<String>,
    pub still_open_discrepancy_ids: Vec<String>,
    pub plan_invalidations: Vec<PlanInvalidationRecord>,
    pub invariant_results: Vec<InvariantCheckResult>,
    pub snapshot_hash: ContentHash,
    pub run_hash: ContentHash,
}

fn validate_nonempty_key(raw: &str, field: &'static str) -> Result<(), AccountingError> {
    let trimmed = raw.trim();
    if trimmed.is_empty() || trimmed.len() > MAX_KEY_LEN {
        return Err(AccountingError::InvalidField {
            field,
            reason: "must be non-empty and at most 128 bytes",
        });
    }
    Ok(())
}

fn make_hash(label: &str, parts: &[&str]) -> ContentHash {
    let mut joined = String::from(label);
    for p in parts {
        joined.push('\0');
        joined.push_str(p);
    }
    sha256_hex(joined.as_bytes())
}

#[allow(clippy::too_many_arguments)]
fn build_discrepancy(
    run_id: &str,
    scope_key: String,
    kind: DiscrepancyKind,
    impact_scope: ImpactScope,
    expected_value: String,
    actual_value: String,
    delta_value: String,
    ledger_account_id: Option<LedgerAccountId>,
    instrument_id: Option<InstrumentId>,
    lot_id: Option<String>,
    sleeve_id: Option<SleeveId>,
    currency: Option<CurrencyCode>,
    detected_at: Timestamp,
) -> DiscrepancyRecord {
    let (severity, blocks_operations) = kind.classification();
    let content_hash = make_hash(
        "disc",
        &[
            run_id,
            &scope_key,
            kind.as_str(),
            severity.as_str(),
            impact_scope.as_str(),
            &expected_value,
            &actual_value,
            &delta_value,
            &detected_at.to_rfc3339(),
        ],
    );
    let discrepancy_id = format!("disc-{}", &content_hash.as_str()[..16]);
    DiscrepancyRecord {
        discrepancy_id,
        scope_key,
        kind,
        severity,
        impact_scope,
        status: DiscrepancyStatus::Open,
        blocks_operations,
        expected_value,
        actual_value,
        delta_value,
        ledger_account_id,
        instrument_id,
        lot_id,
        sleeve_id,
        currency,
        detected_at,
        verified_run_id: None,
        content_hash,
    }
}

fn find_designation<'a>(
    designations: &'a [PositionDesignation],
    account: &LedgerAccountId,
    instrument: &InstrumentId,
    lot_id: Option<&str>,
) -> Option<&'a PositionDesignation> {
    if let Some(lid) = lot_id
        && let Some(found) = designations.iter().find(|d| {
            d.ledger_account_id == *account
                && d.instrument_id == *instrument
                && d.lot_id.as_deref() == Some(lid)
        })
    {
        return Some(found);
    }
    designations.iter().find(|d| {
        d.ledger_account_id == *account && d.instrument_id == *instrument && d.lot_id.is_none()
    })
}

/// Evaluates whether a snapshot timestamp satisfies the freshness requirement for `decision_type`.
pub fn evaluate_decision_freshness(
    snapshot_as_of: Timestamp,
    now: Timestamp,
    policy: &ReconciliationPolicy,
    decision_type: DecisionType,
) -> FreshnessCheckResult {
    let max_age_seconds = policy
        .freshness_limits
        .get(&decision_type)
        .copied()
        .unwrap_or(-1);
    let as_of_s = snapshot_as_of.as_unix_nanos().div_euclid(1_000_000_000);
    let now_s = now.as_unix_nanos().div_euclid(1_000_000_000);
    let as_of_i64 = i64::try_from(as_of_s).unwrap_or(i64::MIN);
    let now_i64 = i64::try_from(now_s).unwrap_or(i64::MAX);
    let age_seconds = now_i64.saturating_sub(as_of_i64);

    let is_fresh = max_age_seconds > 0 && is_fresh_i64(as_of_i64, now_i64, max_age_seconds);
    let reason = if max_age_seconds <= 0 {
        "no freshness policy configured (fail-closed)".to_owned()
    } else if age_seconds < 0 {
        "snapshot timestamp is in the future (clock skew fail-closed)".to_owned()
    } else if is_fresh {
        "within freshness limit".to_owned()
    } else {
        format!("snapshot age {age_seconds}s exceeds max {max_age_seconds}s")
    };

    FreshnessCheckResult {
        decision_type,
        is_fresh,
        age_seconds,
        max_age_seconds,
        reason,
    }
}

/// Evaluates the fail-closed operation gate for a target scope key.
///
/// Only `DiscrepancyStatus::VerifiedResolved` unblocks operations. Recording
/// evidence or acknowledging a discrepancy never lifts a block.
pub fn evaluate_operation_block(
    discrepancies: &[DiscrepancyRecord],
    target_scope: &str,
) -> BlockDecision {
    let mut blocking_ids = Vec::new();
    let mut max_severity: Option<DiscrepancySeverity> = None;

    for disc in discrepancies {
        if !disc.status.is_unresolved() || !disc.blocks_operations {
            continue;
        }
        let target_segments: Vec<&str> = target_scope.split(':').collect();
        let account_matches = disc
            .ledger_account_id
            .as_ref()
            .is_some_and(|acct| target_segments.iter().any(|seg| *seg == acct.as_str()));
        let matches = disc.impact_scope == ImpactScope::Environment
            || disc.scope_key == target_scope
            || (disc.impact_scope == ImpactScope::Account && account_matches);
        if matches {
            blocking_ids.push(disc.discrepancy_id.clone());
            max_severity = Some(match max_severity {
                Some(prev) => prev.max(disc.severity),
                None => disc.severity,
            });
        }
    }

    if blocking_ids.is_empty() {
        BlockDecision {
            blocked: false,
            blocking_discrepancy_ids: vec![],
            max_severity: None,
            reason: "no active blocking discrepancies".to_owned(),
        }
    } else {
        BlockDecision {
            blocked: true,
            reason: format!("blocked by {} unresolved discrepancies", blocking_ids.len()),
            blocking_discrepancy_ids: blocking_ids,
            max_severity,
        }
    }
}

/// Verifies the 6 continuous financial invariants (`Q199`).
pub fn check_financial_invariants(req: &ReconciliationRequest) -> Vec<InvariantCheckResult> {
    let mut out = Vec::with_capacity(6);
    let mut decimal_ok = true;
    let mut parse_dec = |fd: &FixedDecimal| -> Decimal {
        match fd_to_decimal(fd) {
            Ok(v) => v,
            Err(_) => {
                decimal_ok = false;
                Decimal::ZERO
            }
        }
    };

    // 1. Double-entry journal balance
    out.push(InvariantCheckResult {
        invariant_name: "journal_double_entry_balanced".to_owned(),
        passed: req.ledger_balanced,
        scope: ImpactScope::Environment,
        key: req.environment.as_str().to_owned(),
        detail: if req.ledger_balanced {
            "all posted journals balanced per currency".to_owned()
        } else {
            "unbalanced journal detected".to_owned()
        },
    });

    // 2. Position quantity equals sum of open lots (when lots are present for that instrument)
    let mut open_lot_sums: BTreeMap<(String, String), Decimal> = BTreeMap::new();
    let mut non_neg_lots_ok = true;
    let mut non_neg_lot_detail = "all open lots non-negative and closed lots zero".to_owned();
    for lot in &req.internal_lots {
        let q = parse_dec(&lot.quantity);
        if q < Decimal::ZERO {
            non_neg_lots_ok = false;
            non_neg_lot_detail = format!("negative quantity on lot {}", lot.lot_id);
        } else if !lot.is_open && q != Decimal::ZERO {
            non_neg_lots_ok = false;
            non_neg_lot_detail = format!("closed lot {} has non-zero quantity", lot.lot_id);
        }
        if lot.is_open {
            *open_lot_sums
                .entry((
                    lot.ledger_account_id.as_str().to_owned(),
                    lot.instrument_id.as_str().to_owned(),
                ))
                .or_insert(Decimal::ZERO) += q;
        }
    }
    let mut lot_pos_ok = true;
    let mut lot_pos_detail = "position quantities match open lot sums".to_owned();
    for pos in &req.internal_positions {
        let key = (
            pos.ledger_account_id.as_str().to_owned(),
            pos.instrument_id.as_str().to_owned(),
        );
        if let Some(lot_sum) = open_lot_sums.get(&key)
            && (*lot_sum - parse_dec(&pos.quantity)).abs()
                > parse_dec(&req.policy.quantity_tolerance)
        {
            lot_pos_ok = false;
            lot_pos_detail = format!(
                "position {}/{} qty {} != open lots {}",
                key.0,
                key.1,
                parse_dec(&pos.quantity),
                lot_sum
            );
        }
    }
    out.push(InvariantCheckResult {
        invariant_name: "position_open_lot_conservation".to_owned(),
        passed: lot_pos_ok,
        scope: ImpactScope::Account,
        key: "lots".to_owned(),
        detail: lot_pos_detail,
    });
    out.push(InvariantCheckResult {
        invariant_name: "lot_quantity_and_closed_integrity".to_owned(),
        passed: non_neg_lots_ok,
        scope: ImpactScope::Lot,
        key: "lots".to_owned(),
        detail: non_neg_lot_detail,
    });

    // 3. Virtual-to-physical cash parity
    let mut phys_cash: BTreeMap<(String, String), Decimal> = BTreeMap::new();
    let mut phys_reserved: BTreeMap<(String, String), Decimal> = BTreeMap::new();
    for c in &req.internal_cash {
        let k = (
            c.ledger_account_id.as_str().to_owned(),
            c.currency.as_str().to_owned(),
        );
        phys_cash.insert(k.clone(), parse_dec(&c.balance));
        phys_reserved.insert(k, parse_dec(&c.reserved));
    }
    let mut virt_cash: BTreeMap<(String, String), Decimal> = BTreeMap::new();
    let mut virt_reserved: BTreeMap<(String, String), Decimal> = BTreeMap::new();
    let mut borrowing_ok = true;
    let mut borrowing_detail = "no unapproved virtual cash deficits".to_owned();
    for vc in &req.virtual_cash {
        let k = (
            vc.ledger_account_id.as_str().to_owned(),
            vc.currency.as_str().to_owned(),
        );
        let bal = parse_dec(&vc.balance);
        *virt_cash.entry(k.clone()).or_insert(Decimal::ZERO) += bal;
        *virt_reserved.entry(k).or_insert(Decimal::ZERO) += parse_dec(&vc.reserved);
        if bal < Decimal::ZERO && (-bal) > parse_dec(&vc.approved_borrowing_limit) {
            borrowing_ok = false;
            borrowing_detail = format!(
                "sleeve {} cash {} exceeds approved borrowing limit {}",
                vc.sleeve_id.as_str(),
                bal,
                parse_dec(&vc.approved_borrowing_limit)
            );
        }
    }
    let mut cash_parity_ok = true;
    let mut cash_parity_detail = "virtual cash sums match physical cash".to_owned();
    let mut reservation_ok = true;
    let mut reservation_detail = "virtual reservations within physical cash".to_owned();
    let cash_tol = parse_dec(&req.policy.cash_tolerance);
    for (k, &pb) in &phys_cash {
        if let Some(&vb) = virt_cash.get(k)
            && (pb - vb).abs() > cash_tol
        {
            cash_parity_ok = false;
            cash_parity_detail = format!("{}/{} physical={pb} virtual={vb}", k.0, k.1);
        }
        let vr = virt_reserved.get(k).copied().unwrap_or(Decimal::ZERO);
        if vr > pb + cash_tol {
            reservation_ok = false;
            reservation_detail = format!("{}/{} reserved={vr} > physical={pb}", k.0, k.1);
        }
    }
    out.push(InvariantCheckResult {
        invariant_name: "virtual_physical_cash_parity".to_owned(),
        passed: cash_parity_ok,
        scope: ImpactScope::Sleeve,
        key: "virtual_cash".to_owned(),
        detail: cash_parity_detail,
    });
    out.push(InvariantCheckResult {
        invariant_name: "reservation_within_physical_cash".to_owned(),
        passed: reservation_ok,
        scope: ImpactScope::Cash,
        key: "reservations".to_owned(),
        detail: reservation_detail,
    });
    out.push(InvariantCheckResult {
        invariant_name: "virtual_cash_no_unapproved_borrowing".to_owned(),
        passed: borrowing_ok,
        scope: ImpactScope::Sleeve,
        key: "borrowing".to_owned(),
        detail: borrowing_detail,
    });

    if !decimal_ok {
        out.push(InvariantCheckResult {
            invariant_name: "decimal_conversion_valid".to_owned(),
            passed: false,
            scope: ImpactScope::Environment,
            key: req.environment.as_str().to_owned(),
            detail: "one or more FixedDecimal values failed exact Decimal conversion".to_owned(),
        });
    }
    out
}

/// Reconciles an external broker snapshot against internal ledger, projection,
/// and virtual ownership state, applying designations, detecting manual trades
/// with plan invalidations, verifying continuous invariants, and resolving only
/// discrepancies whose exact scope is verified clean on this run.
pub fn reconcile_external_snapshot(
    req: &ReconciliationRequest,
) -> Result<ReconciliationResult, AccountingError> {
    validate_nonempty_key(&req.run_id, "run_id")?;
    validate_nonempty_key(&req.snapshot.source_id, "source_id")?;

    if req.snapshot.environment != req.environment {
        return Err(AccountingError::EnvironmentMismatch {
            expected: req.environment,
            actual: req.snapshot.environment,
        });
    }

    let cash_tol = fd_to_decimal(&req.policy.cash_tolerance)?;
    let qty_tol = fd_to_decimal(&req.policy.quantity_tolerance)?;
    let mut new_discrepancies: Vec<DiscrepancyRecord> = Vec::new();
    let mut plan_invalidations: Vec<PlanInvalidationRecord> = Vec::new();
    let mut covered_scopes: BTreeSet<String> = req.snapshot.covered_scopes.clone();
    let mut dirty_scopes: BTreeSet<String> = BTreeSet::new();

    // 1. Completeness flags (`Q119`)
    let analytics_stale = req.snapshot.completeness_flag.marks_analytics_stale();
    match req.snapshot.completeness_flag {
        HistoryCompletenessFlag::Complete => {}
        HistoryCompletenessFlag::Partial | HistoryCompletenessFlag::Unverified => {
            let scope_key = format!(
                "history:{}:{}",
                req.environment.as_str(),
                req.snapshot.source_id
            );
            dirty_scopes.insert(scope_key.clone());
            new_discrepancies.push(build_discrepancy(
                &req.run_id,
                scope_key,
                DiscrepancyKind::IncompleteHistoryPartial,
                ImpactScope::Account,
                "complete".to_owned(),
                req.snapshot.completeness_flag.as_str().to_owned(),
                "incomplete".to_owned(),
                None,
                None,
                None,
                None,
                None,
                req.now,
            ));
        }
        HistoryCompletenessFlag::MissingGap => {
            let scope_key = format!(
                "history:{}:{}",
                req.environment.as_str(),
                req.snapshot.source_id
            );
            dirty_scopes.insert(scope_key.clone());
            new_discrepancies.push(build_discrepancy(
                &req.run_id,
                scope_key,
                DiscrepancyKind::MissingHistoryGap,
                ImpactScope::Account,
                "complete".to_owned(),
                "missing_gap".to_owned(),
                "gap".to_owned(),
                None,
                None,
                None,
                None,
                None,
                req.now,
            ));
        }
    }

    // 2. Cash reconciliation
    let internal_cash_map: BTreeMap<(String, String), &InternalCashState> = req
        .internal_cash
        .iter()
        .map(|c| {
            (
                (
                    c.ledger_account_id.as_str().to_owned(),
                    c.currency.as_str().to_owned(),
                ),
                c,
            )
        })
        .collect();

    for ext in &req.snapshot.cash {
        let scope_key = format!(
            "cash:{}:{}",
            ext.ledger_account_id.as_str(),
            ext.currency.as_str()
        );
        covered_scopes.insert(scope_key.clone());
        let expected = internal_cash_map
            .get(&(
                ext.ledger_account_id.as_str().to_owned(),
                ext.currency.as_str().to_owned(),
            ))
            .map(|c| fd_to_decimal(&c.balance))
            .transpose()?
            .unwrap_or(Decimal::ZERO);
        let actual = fd_to_decimal(&ext.balance)?;
        let delta = actual - expected;
        if delta.abs() > cash_tol {
            dirty_scopes.insert(scope_key.clone());
            new_discrepancies.push(build_discrepancy(
                &req.run_id,
                scope_key,
                DiscrepancyKind::CashMismatch,
                ImpactScope::Cash,
                expected.to_string(),
                actual.to_string(),
                delta.to_string(),
                Some(ext.ledger_account_id.clone()),
                None,
                None,
                None,
                Some(ext.currency),
                req.now,
            ));
        }
    }

    // 3. Position reconciliation (respecting Protected & Unmanaged designations, `Q125`)
    let internal_pos_map: BTreeMap<(String, String), &InternalPositionState> = req
        .internal_positions
        .iter()
        .map(|p| {
            (
                (
                    p.ledger_account_id.as_str().to_owned(),
                    p.instrument_id.as_str().to_owned(),
                ),
                p,
            )
        })
        .collect();

    for ext in &req.snapshot.positions {
        let scope_key = format!(
            "position:{}:{}",
            ext.ledger_account_id.as_str(),
            ext.instrument_id.as_str()
        );
        covered_scopes.insert(scope_key.clone());
        let expected = internal_pos_map
            .get(&(
                ext.ledger_account_id.as_str().to_owned(),
                ext.instrument_id.as_str().to_owned(),
            ))
            .map(|p| fd_to_decimal(&p.quantity))
            .transpose()?
            .unwrap_or(Decimal::ZERO);
        let actual = fd_to_decimal(&ext.quantity)?;
        let delta = actual - expected;
        let designation = find_designation(
            &req.designations,
            &ext.ledger_account_id,
            &ext.instrument_id,
            None,
        );

        let violates_protected = match designation {
            Some(d) if d.kind == PositionDesignationKind::Protected => {
                if let Some(prot_qty) = d.protected_quantity {
                    actual < fd_to_decimal(&prot_qty)? || delta.abs() > qty_tol
                } else {
                    delta.abs() > qty_tol
                }
            }
            _ => false,
        };

        if violates_protected {
            dirty_scopes.insert(scope_key.clone());
            new_discrepancies.push(build_discrepancy(
                &req.run_id,
                scope_key,
                DiscrepancyKind::ProtectedPositionChanged,
                ImpactScope::Position,
                expected.to_string(),
                actual.to_string(),
                delta.to_string(),
                Some(ext.ledger_account_id.clone()),
                Some(ext.instrument_id.clone()),
                None,
                None,
                None,
                req.now,
            ));
        } else if delta.abs() > qty_tol {
            let kind = match designation {
                Some(d) if d.kind == PositionDesignationKind::Unmanaged => {
                    DiscrepancyKind::UnmanagedPositionDrift
                }
                _ => DiscrepancyKind::PositionMismatch,
            };
            dirty_scopes.insert(scope_key.clone());
            new_discrepancies.push(build_discrepancy(
                &req.run_id,
                scope_key,
                kind,
                ImpactScope::Position,
                expected.to_string(),
                actual.to_string(),
                delta.to_string(),
                Some(ext.ledger_account_id.clone()),
                Some(ext.instrument_id.clone()),
                None,
                None,
                None,
                req.now,
            ));
        }
    }

    // 4. Lot-level reconciliation & unknown basis checks
    let internal_lot_map: BTreeMap<(String, String, String), &InternalLotState> = req
        .internal_lots
        .iter()
        .map(|l| {
            (
                (
                    l.ledger_account_id.as_str().to_owned(),
                    l.instrument_id.as_str().to_owned(),
                    l.lot_id.clone(),
                ),
                l,
            )
        })
        .collect();

    for ext in &req.snapshot.lots {
        let scope_key = format!(
            "lot:{}:{}:{}",
            ext.ledger_account_id.as_str(),
            ext.instrument_id.as_str(),
            ext.lot_id
        );
        covered_scopes.insert(scope_key.clone());
        let expected_lot = internal_lot_map.get(&(
            ext.ledger_account_id.as_str().to_owned(),
            ext.instrument_id.as_str().to_owned(),
            ext.lot_id.clone(),
        ));
        let expected_qty = expected_lot
            .map(|l| fd_to_decimal(&l.quantity))
            .transpose()?
            .unwrap_or(Decimal::ZERO);
        let actual_qty = fd_to_decimal(&ext.quantity)?;
        let delta = actual_qty - expected_qty;

        if ext.has_unknown_basis {
            dirty_scopes.insert(scope_key.clone());
            new_discrepancies.push(build_discrepancy(
                &req.run_id,
                scope_key.clone(),
                DiscrepancyKind::UnknownBasis,
                ImpactScope::Lot,
                "known_basis".to_owned(),
                "unknown_basis".to_owned(),
                "unknown".to_owned(),
                Some(ext.ledger_account_id.clone()),
                Some(ext.instrument_id.clone()),
                Some(ext.lot_id.clone()),
                None,
                None,
                req.now,
            ));
        } else if delta.abs() > qty_tol {
            let designation = find_designation(
                &req.designations,
                &ext.ledger_account_id,
                &ext.instrument_id,
                Some(&ext.lot_id),
            );
            let kind = if matches!(
                designation,
                Some(d) if d.kind == PositionDesignationKind::Protected
            ) {
                DiscrepancyKind::ProtectedPositionChanged
            } else {
                DiscrepancyKind::LotMismatch
            };
            dirty_scopes.insert(scope_key.clone());
            new_discrepancies.push(build_discrepancy(
                &req.run_id,
                scope_key,
                kind,
                ImpactScope::Lot,
                expected_qty.to_string(),
                actual_qty.to_string(),
                delta.to_string(),
                Some(ext.ledger_account_id.clone()),
                Some(ext.instrument_id.clone()),
                Some(ext.lot_id.clone()),
                None,
                None,
                req.now,
            ));
        }
    }

    // 5. External/manual trades & pending-plan invalidation (`Q124`)
    for trade in &req.snapshot.trades {
        if req
            .known_external_trade_ids
            .contains(&trade.external_trade_id)
        {
            continue;
        }
        let scope_key = format!(
            "position:{}:{}",
            trade.ledger_account_id.as_str(),
            trade.instrument_id.as_str()
        );
        dirty_scopes.insert(scope_key.clone());
        let disc = build_discrepancy(
            &req.run_id,
            scope_key,
            DiscrepancyKind::ManualTradeDetected,
            ImpactScope::Position,
            "0".to_owned(),
            fd_to_decimal(&trade.quantity_delta)?.to_string(),
            fd_to_decimal(&trade.quantity_delta)?.to_string(),
            Some(trade.ledger_account_id.clone()),
            Some(trade.instrument_id.clone()),
            None,
            None,
            None,
            req.now,
        );
        for plan in &req.pending_plans {
            if plan.ledger_account_id == trade.ledger_account_id
                && plan.instrument_ids.contains(&trade.instrument_id)
            {
                let inv_hash = make_hash(
                    "inv",
                    &[
                        &req.run_id,
                        plan.decision_id.as_str(),
                        &disc.discrepancy_id,
                        &trade.external_trade_id,
                        &req.now.to_rfc3339(),
                    ],
                );
                plan_invalidations.push(PlanInvalidationRecord {
                    invalidation_id: format!("inv-{}", &inv_hash.as_str()[..16]),
                    decision_id: plan.decision_id.clone(),
                    triggering_discrepancy_id: disc.discrepancy_id.clone(),
                    external_trade_id: Some(trade.external_trade_id.clone()),
                    reason: format!(
                        "external manual trade {} changed {}/{}",
                        trade.external_trade_id,
                        trade.ledger_account_id.as_str(),
                        trade.instrument_id.as_str()
                    ),
                    invalidated_at: req.now,
                    content_hash: inv_hash,
                });
            }
        }
        new_discrepancies.push(disc);
    }

    // 6. Continuous financial invariants (`Q199`)
    let invariant_results = check_financial_invariants(req);
    for inv in &invariant_results {
        if !inv.passed {
            let scope_key = format!("invariant:{}:{}", inv.invariant_name, inv.key);
            dirty_scopes.insert(scope_key.clone());
            let kind = if inv.invariant_name == "virtual_physical_cash_parity" {
                DiscrepancyKind::VirtualPhysicalMismatch
            } else {
                DiscrepancyKind::InvariantViolation
            };
            new_discrepancies.push(build_discrepancy(
                &req.run_id,
                scope_key,
                kind,
                inv.scope,
                "invariant_pass".to_owned(),
                "invariant_fail".to_owned(),
                inv.detail.clone(),
                None,
                None,
                None,
                None,
                None,
                req.now,
            ));
        }
    }

    // 7. Strictly verification-gated resolution (never resolve uncovered or dirty scopes)
    let mut resolved_discrepancy_ids = Vec::new();
    let mut still_open_discrepancy_ids = Vec::new();
    for existing in &req.existing_discrepancies {
        if !existing.status.is_unresolved() {
            continue;
        }
        let history_ok = !matches!(
            existing.kind,
            DiscrepancyKind::IncompleteHistoryPartial | DiscrepancyKind::MissingHistoryGap
        ) || req.snapshot.completeness_flag == HistoryCompletenessFlag::Complete;

        let is_covered = covered_scopes.contains(&existing.scope_key);
        let is_dirty = dirty_scopes.contains(&existing.scope_key);
        if is_covered && !is_dirty && history_ok {
            resolved_discrepancy_ids.push(existing.discrepancy_id.clone());
        } else {
            still_open_discrepancy_ids.push(existing.discrepancy_id.clone());
        }
    }

    let blocks_all_execution = new_discrepancies.iter().any(|d| {
        d.blocks_operations
            && (d.severity == DiscrepancySeverity::Critical
                || d.impact_scope == ImpactScope::Environment
                || d.kind == DiscrepancyKind::MissingHistoryGap)
    }) || req.existing_discrepancies.iter().any(|d| {
        still_open_discrepancy_ids.contains(&d.discrepancy_id)
            && d.blocks_operations
            && d.severity == DiscrepancySeverity::Critical
    });

    let snapshot_canonical =
        serde_json::to_string(&req.snapshot).map_err(|_| AccountingError::InvalidField {
            field: "snapshot",
            reason: "failed to serialize snapshot for hashing",
        })?;
    let snapshot_hash = make_hash("snap", &[req.environment.as_str(), &snapshot_canonical]);
    let discs_canonical =
        serde_json::to_string(&new_discrepancies).map_err(|_| AccountingError::InvalidField {
            field: "new_discrepancies",
            reason: "failed to serialize discrepancies for hashing",
        })?;
    let invs_canonical =
        serde_json::to_string(&plan_invalidations).map_err(|_| AccountingError::InvalidField {
            field: "plan_invalidations",
            reason: "failed to serialize invalidations for hashing",
        })?;
    let checks_canonical =
        serde_json::to_string(&invariant_results).map_err(|_| AccountingError::InvalidField {
            field: "invariant_results",
            reason: "failed to serialize invariant results for hashing",
        })?;
    let run_hash = make_hash(
        "run",
        &[
            &req.run_id,
            req.environment.as_str(),
            req.mode.as_str(),
            snapshot_hash.as_str(),
            &req.policy.policy_version,
            &discs_canonical,
            &resolved_discrepancy_ids.join(","),
            &still_open_discrepancy_ids.join(","),
            &invs_canonical,
            &checks_canonical,
        ],
    );

    Ok(ReconciliationResult {
        run_id: req.run_id.clone(),
        environment: req.environment,
        mode: req.mode,
        completeness_flag: req.snapshot.completeness_flag,
        analytics_stale,
        blocks_all_execution,
        new_discrepancies,
        resolved_discrepancy_ids,
        still_open_discrepancy_ids,
        plan_invalidations,
        invariant_results,
        snapshot_hash,
        run_hash,
    })
}
