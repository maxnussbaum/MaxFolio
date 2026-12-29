//! Manual/direct account permissions, canonical import deduplication, and
//! read-only reporting aggregation (`M08a`, `Q5`, `Q36`, `Q115`, `Q117`, `Q119`).

use std::collections::{BTreeMap, BTreeSet};

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{ExecutionMode, InstrumentDayContext};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

use crate::provider::{EligibilityCheckResult, ProviderTemplate, check_order_eligibility};
use crate::types::OrderRequest;

/// Explicit permission posture for an account (`Q36`, `Q115`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum AccountPermission {
    ReadOnly,
    ObservationOnly,
    PaperSimulation,
}

impl AccountPermission {
    /// Returns `true` when this permission level forbids order generation.
    pub fn forbids_orders(self) -> bool {
        !matches!(self, Self::PaperSimulation)
    }
}

/// History completeness classification (`Q119`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum HistoryCompletenessFlag {
    Complete,
    Partial,
    MissingGap,
    Unverified,
}

/// Minimal account metadata passed to Rust eligibility and aggregation guards.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct AccountRecordLite {
    pub account_id: String,
    pub group_id: Option<String>,
    pub provider_id: String,
    pub permission: AccountPermission,
    pub environment: LedgerEnvironment,
    pub read_only: bool,
    pub tax_type_id: String,
    pub completeness_flag: HistoryCompletenessFlag,
}

impl AccountRecordLite {
    /// Fail-closed check: any read-only flag or non-execution permission forbids orders.
    pub fn is_order_excluded(&self) -> bool {
        self.read_only || self.permission.forbids_orders()
    }
}

/// Deduplication outcome for a single candidate import row (`Q117`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DedupClassification {
    New,
    DuplicateInBatch,
    DuplicateExisting,
    Invalid,
}

/// Normalized transaction row from CSV, XLSX, JSON, or OFX import parsers.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ImportCandidateRow {
    pub row_index: usize,
    pub account_id: String,
    pub tx_kind: String,
    pub symbol: Option<String>,
    #[serde(with = "rust_decimal::serde::str")]
    pub quantity: Decimal,
    #[serde(default, with = "rust_decimal::serde::str_option")]
    pub price: Option<Decimal>,
    #[serde(with = "rust_decimal::serde::str")]
    pub amount: Decimal,
    pub currency: String,
    pub trade_date: String,
    pub external_tx_id: Option<String>,
    pub raw_error: Option<String>,
}

/// Classified row returned in an import preview.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ClassifiedImportRow {
    pub row_index: usize,
    pub fingerprint: String,
    pub classification: DedupClassification,
    pub reason: Option<String>,
    pub candidate: ImportCandidateRow,
}

/// Summary counts and row classifications for an import preview (`Q117`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ImportPreviewSummary {
    pub total: usize,
    pub new_count: usize,
    pub duplicate_in_batch_count: usize,
    pub duplicate_existing_count: usize,
    pub invalid_count: usize,
    pub rows: Vec<ClassifiedImportRow>,
}

fn normalize_decimal(d: Decimal) -> String {
    let normalized = d.normalize();
    if normalized.is_zero() {
        "0".to_string()
    } else {
        normalized.to_string()
    }
}

fn format_hex_lower(bytes: &[u8]) -> String {
    let mut out = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        use std::fmt::Write;
        let _ = write!(&mut out, "{b:02x}");
    }
    out
}

/// Computes a canonical SHA-256 fingerprint independent of file format (CSV/XLSX/JSON/OFX).
pub fn compute_import_row_fingerprint(row: &ImportCandidateRow) -> String {
    let symbol = row
        .symbol
        .as_deref()
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .map(str::to_ascii_uppercase)
        .unwrap_or_default();
    let ext_id = row
        .external_tx_id
        .as_deref()
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .map(str::to_ascii_uppercase)
        .unwrap_or_default();
    let price = row.price.map(normalize_decimal).unwrap_or_default();

    let canonical = format!(
        "v1|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        row.account_id.trim(),
        row.tx_kind.trim().to_ascii_lowercase(),
        symbol,
        normalize_decimal(row.quantity),
        price,
        normalize_decimal(row.amount),
        row.currency.trim().to_ascii_uppercase(),
        row.trade_date.trim(),
        ext_id,
    );
    let digest = Sha256::digest(canonical.as_bytes());
    format_hex_lower(&digest)
}

/// Deterministically classifies candidate rows into `new`, `duplicate_in_batch`,
/// `duplicate_existing`, or `invalid` (`Q117`).
pub fn classify_import_batch(
    candidates: &[ImportCandidateRow],
    existing_fingerprints: &BTreeSet<String>,
) -> ImportPreviewSummary {
    let mut seen_in_batch = BTreeSet::new();
    let mut new_count = 0usize;
    let mut duplicate_in_batch_count = 0usize;
    let mut duplicate_existing_count = 0usize;
    let mut invalid_count = 0usize;
    let mut rows = Vec::with_capacity(candidates.len());

    for candidate in candidates {
        let fingerprint = compute_import_row_fingerprint(candidate);
        let (classification, reason) = if let Some(err) = candidate.raw_error.as_ref() {
            invalid_count += 1;
            (DedupClassification::Invalid, Some(err.clone()))
        } else if candidate.account_id.trim().is_empty()
            || candidate.trade_date.trim().is_empty()
            || candidate.currency.trim().is_empty()
        {
            invalid_count += 1;
            (
                DedupClassification::Invalid,
                Some("account_id, trade_date, and currency are required".to_string()),
            )
        } else if existing_fingerprints.contains(&fingerprint) {
            duplicate_existing_count += 1;
            (
                DedupClassification::DuplicateExisting,
                Some("matches an already committed transaction".to_string()),
            )
        } else if !seen_in_batch.insert(fingerprint.clone()) {
            duplicate_in_batch_count += 1;
            (
                DedupClassification::DuplicateInBatch,
                Some("duplicate row within the same import batch".to_string()),
            )
        } else {
            new_count += 1;
            (DedupClassification::New, None)
        };

        rows.push(ClassifiedImportRow {
            row_index: candidate.row_index,
            fingerprint,
            classification,
            reason,
            candidate: candidate.clone(),
        });
    }

    ImportPreviewSummary {
        total: candidates.len(),
        new_count,
        duplicate_in_batch_count,
        duplicate_existing_count,
        invalid_count,
        rows,
    }
}

/// Inputs for fail-closed account + provider order eligibility verification.
pub struct AccountOrderEligibilityInput<'a> {
    pub account: &'a AccountRecordLite,
    pub order: &'a OrderRequest,
    pub template: &'a ProviderTemplate,
    pub mode: ExecutionMode,
    pub day_context: Option<&'a InstrumentDayContext>,
}

/// Fail-closed wrapper around `check_order_eligibility` that unconditionally
/// forbids executable orders on read-only or observation-only accounts (`Q5`, `Q36`, `Q115`).
pub fn evaluate_account_order_eligibility(
    input: AccountOrderEligibilityInput<'_>,
) -> EligibilityCheckResult {
    let mut base =
        check_order_eligibility(input.order, input.template, input.mode, input.day_context);

    if input.account.read_only {
        base.reasons.push(format!(
            "account {} is read-only and cannot generate executable orders",
            input.account.account_id
        ));
    }
    if input.account.permission.forbids_orders() {
        base.reasons.push(format!(
            "account {} permission {:?} forbids order generation",
            input.account.account_id, input.account.permission
        ));
    }
    if input.account.environment != input.order.environment {
        base.reasons.push(format!(
            "account {} environment {:?} does not match order environment {:?}",
            input.account.account_id, input.account.environment, input.order.environment
        ));
    }
    if input.account.account_id != input.order.account_id.as_str() {
        base.reasons.push(format!(
            "account {} does not match order account_id {}",
            input.account.account_id,
            input.order.account_id.as_str()
        ));
    }

    let eligible = base.reasons.is_empty();
    let manual_fallback_guidance = if eligible {
        None
    } else {
        base.manual_fallback_guidance.or_else(|| {
            Some(
                "Unsafe order execution rejected fail-closed (Q110). Track this account read-only or execute manually outside Maxfolio."
                    .to_string(),
            )
        })
    };

    EligibilityCheckResult {
        eligible,
        provider_id: base.provider_id,
        template_version: base.template_version,
        reasons: base.reasons,
        manual_fallback_guidance,
    }
}

/// Position valuation input for cross-account reporting aggregation.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct AggregationPositionInput {
    pub account_id: String,
    pub symbol: String,
    #[serde(with = "rust_decimal::serde::str")]
    pub quantity: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub market_value: Decimal,
    pub currency: String,
}

/// Cash balance input for cross-account reporting aggregation.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct AggregationCashInput {
    pub account_id: String,
    #[serde(with = "rust_decimal::serde::str")]
    pub amount: Decimal,
    pub currency: String,
}

/// Aggregated holding for a single symbol across included accounts.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct AggregatedSymbolHolding {
    pub symbol: String,
    #[serde(with = "rust_decimal::serde::str")]
    pub total_quantity: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub total_market_value: Decimal,
    pub account_ids: Vec<String>,
}

/// Output of reporting aggregation demonstrating read-only inclusion with zero orders.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct AccountAggregationResult {
    pub base_currency: String,
    pub included_account_ids: Vec<String>,
    pub eligible_for_orders: Vec<String>,
    pub excluded_from_orders: Vec<String>,
    #[serde(with = "rust_decimal::serde::str")]
    pub total_positions_value: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub total_cash_value: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub total_value: Decimal,
    pub by_symbol: BTreeMap<String, AggregatedSymbolHolding>,
    pub completeness_warnings: Vec<String>,
    pub proposed_orders_count: usize,
}

/// Aggregates holdings and cash across accounts (including read-only accounts) using
/// exact decimal arithmetic. Refuses mixed currencies without explicit FX quotes.
/// Always emits `proposed_orders_count == 0` for reporting aggregation.
pub fn aggregate_accounts_for_reporting(
    accounts: &[AccountRecordLite],
    positions: &[AggregationPositionInput],
    cash_balances: &[AggregationCashInput],
    base_currency: &str,
) -> Result<AccountAggregationResult, String> {
    let target_ccy = base_currency.trim().to_ascii_uppercase();
    if target_ccy.is_empty() {
        return Err("base_currency must be non-empty".to_string());
    }

    let account_map: BTreeMap<&str, &AccountRecordLite> = accounts
        .iter()
        .map(|a| (a.account_id.as_str(), a))
        .collect();

    let mut included_account_ids = Vec::new();
    let mut eligible_for_orders = Vec::new();
    let mut excluded_from_orders = Vec::new();
    let mut completeness_warnings = Vec::new();

    for acct in account_map.values() {
        included_account_ids.push(acct.account_id.clone());
        if acct.is_order_excluded() {
            excluded_from_orders.push(acct.account_id.clone());
        } else {
            eligible_for_orders.push(acct.account_id.clone());
        }
        if acct.completeness_flag != HistoryCompletenessFlag::Complete {
            completeness_warnings.push(format!(
                "account {} history completeness is {:?}",
                acct.account_id, acct.completeness_flag
            ));
        }
    }

    let mut total_positions_value = Decimal::ZERO;
    let mut by_symbol: BTreeMap<String, AggregatedSymbolHolding> = BTreeMap::new();

    for pos in positions {
        if !account_map.contains_key(pos.account_id.as_str()) {
            continue;
        }
        let pos_ccy = pos.currency.trim().to_ascii_uppercase();
        if pos_ccy != target_ccy {
            return Err(format!(
                "currency mismatch for position {} in {}: expected {}, got {} (FX quotes required)",
                pos.symbol, pos.account_id, target_ccy, pos_ccy
            ));
        }
        total_positions_value = total_positions_value
            .checked_add(pos.market_value)
            .ok_or_else(|| "position valuation overflowed exact decimal arithmetic".to_string())?;

        let sym = pos.symbol.trim().to_ascii_uppercase();
        let entry = by_symbol
            .entry(sym.clone())
            .or_insert_with(|| AggregatedSymbolHolding {
                symbol: sym,
                total_quantity: Decimal::ZERO,
                total_market_value: Decimal::ZERO,
                account_ids: Vec::new(),
            });
        entry.total_quantity = entry
            .total_quantity
            .checked_add(pos.quantity)
            .ok_or_else(|| "symbol quantity overflowed exact decimal arithmetic".to_string())?;
        entry.total_market_value = entry
            .total_market_value
            .checked_add(pos.market_value)
            .ok_or_else(|| "symbol market_value overflowed exact decimal arithmetic".to_string())?;
        if !entry.account_ids.contains(&pos.account_id) {
            entry.account_ids.push(pos.account_id.clone());
        }
    }

    let mut total_cash_value = Decimal::ZERO;
    for cash in cash_balances {
        if !account_map.contains_key(cash.account_id.as_str()) {
            continue;
        }
        let cash_ccy = cash.currency.trim().to_ascii_uppercase();
        if cash_ccy != target_ccy {
            return Err(format!(
                "currency mismatch for cash in {}: expected {}, got {} (FX quotes required)",
                cash.account_id, target_ccy, cash_ccy
            ));
        }
        total_cash_value = total_cash_value
            .checked_add(cash.amount)
            .ok_or_else(|| "cash total overflowed exact decimal arithmetic".to_string())?;
    }

    let total_value = total_positions_value
        .checked_add(total_cash_value)
        .ok_or_else(|| "total portfolio value overflowed exact decimal arithmetic".to_string())?;

    Ok(AccountAggregationResult {
        base_currency: target_ccy,
        included_account_ids,
        eligible_for_orders,
        excluded_from_orders,
        total_positions_value,
        total_cash_value,
        total_value,
        by_symbol,
        completeness_warnings,
        proposed_orders_count: 0,
    })
}
