//! Pure double-entry journal posting, reversal chaining, and balance verification.

use std::collections::BTreeMap;

use maxfolio_domain::{
    CurrencyCode, FixedDecimal, JournalEntryId, LedgerAccountId, Money, Quantity, Timestamp,
    sha256_hex,
};
use serde::Serialize;

use crate::types::{
    AccountingError, CanonicalJournalEntry, CanonicalJournalLine, CanonicalQuantityMovement,
    EntrySide, JournalEntry, JournalEntryDraft, JournalLine, MAX_KEY_LEN, QuantityMovement,
};

fn validate_nonempty_bounded(
    raw: &str,
    field: &'static str,
    max_len: usize,
) -> Result<String, AccountingError> {
    let trimmed = raw.trim();
    if trimmed.is_empty() || trimmed.len() > max_len {
        return Err(AccountingError::InvalidField {
            field,
            reason: "must be non-empty and within length limit",
        });
    }
    Ok(trimmed.to_owned())
}

fn checked_negate_quantity(qty: &Quantity) -> Result<Quantity, AccountingError> {
    let zero = FixedDecimal::zero(qty.scale())?;
    let negated = zero.checked_sub(qty.value())?;
    Ok(Quantity::from_decimal(negated))
}

fn validate_lines_balanced(lines: &[JournalLine]) -> Result<(), AccountingError> {
    if lines.is_empty() {
        return Err(AccountingError::EmptyJournal);
    }
    if lines.len() < 2 {
        return Err(AccountingError::InsufficientLines);
    }

    let mut totals: BTreeMap<String, (CurrencyCode, u8, Money, Money)> = BTreeMap::new();

    for line in lines {
        if let Some(memo) = line.memo.as_deref()
            && memo.len() > 256
        {
            return Err(AccountingError::InvalidField {
                field: "memo",
                reason: "must be at most 256 bytes",
            });
        }
        if line.amount.amount().is_zero() || line.amount.amount().is_negative() {
            return Err(AccountingError::NonPositiveAmount);
        }
        let currency = line.amount.currency();
        let scale = line.amount.scale();
        let key = currency.as_str().to_owned();

        let entry = match totals.get_mut(&key) {
            Some(existing) => existing,
            None => {
                let zero = Money::from_parts(FixedDecimal::zero(scale)?, currency);
                totals.insert(key.clone(), (currency, scale, zero, zero));
                match totals.get_mut(&key) {
                    Some(inserted) => inserted,
                    None => return Err(AccountingError::Overflow),
                }
            }
        };

        if entry.1 != scale {
            return Err(AccountingError::Domain(
                maxfolio_domain::DomainError::ScaleMismatch {
                    left: entry.1,
                    right: scale,
                },
            ));
        }

        match line.side {
            EntrySide::Debit => {
                entry.2 = entry.2.checked_add(&line.amount)?;
            }
            EntrySide::Credit => {
                entry.3 = entry.3.checked_add(&line.amount)?;
            }
        }
    }

    for (currency, _scale, debits, credits) in totals.values() {
        if debits != credits {
            return Err(AccountingError::UnbalancedCurrency {
                currency: *currency,
                debits: debits.to_decimal_string(),
                credits: credits.to_decimal_string(),
            });
        }
    }

    Ok(())
}

fn validate_quantities(quantities: &[QuantityMovement]) -> Result<(), AccountingError> {
    for mov in quantities {
        if mov.quantity.value().is_zero() {
            return Err(AccountingError::NonPositiveAmount);
        }
    }
    Ok(())
}

#[derive(Serialize)]
struct HashPayload<'a> {
    entry_id: &'a JournalEntryId,
    environment: &'a str,
    idempotency_key: &'a str,
    external_event_id: Option<&'a str>,
    effective_at: &'a Timestamp,
    recorded_at: &'a Timestamp,
    reverses_entry_id: Option<&'a JournalEntryId>,
    description: &'a str,
    lines: Vec<CanonicalJournalLine>,
    quantities: Vec<CanonicalQuantityMovement>,
}

fn canonical_lines(lines: &[JournalLine]) -> Vec<CanonicalJournalLine> {
    lines
        .iter()
        .map(|l| CanonicalJournalLine {
            account_id: l.account_id.clone(),
            account_type: l.account_type,
            side: l.side,
            amount: l.amount.to_decimal_string(),
            currency: l.amount.currency(),
            scale: l.amount.scale(),
            memo: l.memo.clone(),
        })
        .collect()
}

fn canonical_quantities(quantities: &[QuantityMovement]) -> Vec<CanonicalQuantityMovement> {
    quantities
        .iter()
        .map(|q| CanonicalQuantityMovement {
            account_id: q.account_id.clone(),
            instrument_id: q.instrument_id.clone(),
            quantity: q.quantity.to_decimal_string(),
            scale: q.quantity.scale(),
        })
        .collect()
}

/// Validates a draft journal entry and returns an immutable, hash-pinned [`JournalEntry`].
pub fn post_journal(draft: JournalEntryDraft) -> Result<JournalEntry, AccountingError> {
    let idempotency_key =
        validate_nonempty_bounded(&draft.idempotency_key, "idempotency_key", MAX_KEY_LEN)?;
    let external_event_id = match draft.external_event_id.as_deref() {
        Some(raw) => Some(validate_nonempty_bounded(
            raw,
            "external_event_id",
            MAX_KEY_LEN,
        )?),
        None => None,
    };
    let description = validate_nonempty_bounded(&draft.description, "description", 512)?;

    if draft.reverses_entry_id.as_ref() == Some(&draft.entry_id) {
        return Err(AccountingError::SelfReversal);
    }

    validate_lines_balanced(&draft.lines)?;
    validate_quantities(&draft.quantities)?;

    let hash_payload = HashPayload {
        entry_id: &draft.entry_id,
        environment: draft.environment.as_str(),
        idempotency_key: &idempotency_key,
        external_event_id: external_event_id.as_deref(),
        effective_at: &draft.effective_at,
        recorded_at: &draft.recorded_at,
        reverses_entry_id: draft.reverses_entry_id.as_ref(),
        description: &description,
        lines: canonical_lines(&draft.lines),
        quantities: canonical_quantities(&draft.quantities),
    };
    let bytes = serde_json::to_vec(&hash_payload).map_err(|_| AccountingError::InvalidField {
        field: "entry",
        reason: "canonical JSON serialization failed",
    })?;
    let content_hash = sha256_hex(&bytes);

    Ok(JournalEntry {
        entry_id: draft.entry_id,
        environment: draft.environment,
        idempotency_key,
        external_event_id,
        effective_at: draft.effective_at,
        recorded_at: draft.recorded_at,
        reverses_entry_id: draft.reverses_entry_id,
        description,
        lines: draft.lines,
        quantities: draft.quantities,
        content_hash,
    })
}

/// Builds a linked reversal entry flipping every line side and negating every quantity delta.
///
/// Reversing a reversal entry is explicitly permitted to form an append-only audit chain.
/// Self-reversal (`reversal_id == original.entry_id`) is rejected.
pub fn build_reversal(
    original: &JournalEntry,
    reversal_id: JournalEntryId,
    idempotency_key: String,
    effective_at: Timestamp,
    recorded_at: Timestamp,
    description: String,
) -> Result<JournalEntry, AccountingError> {
    if reversal_id == original.entry_id {
        return Err(AccountingError::SelfReversal);
    }

    let reversed_lines = original
        .lines
        .iter()
        .map(|l| JournalLine {
            account_id: l.account_id.clone(),
            account_type: l.account_type,
            side: l.side.opposite(),
            amount: l.amount,
            memo: l.memo.clone(),
        })
        .collect();

    let mut reversed_quantities = Vec::with_capacity(original.quantities.len());
    for q in &original.quantities {
        reversed_quantities.push(QuantityMovement {
            account_id: q.account_id.clone(),
            instrument_id: q.instrument_id.clone(),
            quantity: checked_negate_quantity(&q.quantity)?,
        });
    }

    post_journal(JournalEntryDraft {
        entry_id: reversal_id,
        environment: original.environment,
        idempotency_key,
        external_event_id: None,
        effective_at,
        recorded_at,
        reverses_entry_id: Some(original.entry_id.clone()),
        description,
        lines: reversed_lines,
        quantities: reversed_quantities,
    })
}

fn check_uniform_environment(entries: &[JournalEntry]) -> Result<(), AccountingError> {
    let Some(first) = entries.first() else {
        return Ok(());
    };
    let expected = first.environment;
    for entry in &entries[1..] {
        if entry.environment != expected {
            return Err(AccountingError::EnvironmentMismatch {
                expected,
                actual: entry.environment,
            });
        }
    }
    Ok(())
}

/// Computes signed running balances per `(LedgerAccountId, CurrencyCode)`.
///
/// Convention: `Debit` adds `+amount`, `Credit` subtracts `-amount`.
/// Rejects slices mixing entries from different [`crate::LedgerEnvironment`] values.
pub fn compute_account_balances(
    entries: &[JournalEntry],
) -> Result<BTreeMap<(LedgerAccountId, CurrencyCode), Money>, AccountingError> {
    check_uniform_environment(entries)?;
    let mut balances: BTreeMap<(LedgerAccountId, String), (LedgerAccountId, Money)> =
        BTreeMap::new();

    for entry in entries {
        for line in &entry.lines {
            let currency = line.amount.currency();
            let scale = line.amount.scale();
            let key = (line.account_id.clone(), currency.as_str().to_owned());
            let current = match balances.get(&key) {
                Some((_, money)) => *money,
                None => Money::from_parts(FixedDecimal::zero(scale)?, currency),
            };
            let updated = match line.side {
                EntrySide::Debit => current.checked_add(&line.amount)?,
                EntrySide::Credit => current.checked_sub(&line.amount)?,
            };
            balances.insert(key, (line.account_id.clone(), updated));
        }
    }

    let mut out = BTreeMap::new();
    for (_key, (acct_id, money)) in balances {
        out.insert((acct_id, money.currency()), money);
    }
    Ok(out)
}

/// Re-validates every entry and asserts cumulative net balance is zero per currency (`Q199`).
/// Rejects slices mixing entries from different [`crate::LedgerEnvironment`] values.
pub fn verify_ledger_balanced(entries: &[JournalEntry]) -> Result<(), AccountingError> {
    check_uniform_environment(entries)?;
    let mut net_by_currency: BTreeMap<String, (CurrencyCode, Money)> = BTreeMap::new();

    for entry in entries {
        validate_lines_balanced(&entry.lines)?;
        validate_quantities(&entry.quantities)?;

        for line in &entry.lines {
            let currency = line.amount.currency();
            let scale = line.amount.scale();
            let key = currency.as_str().to_owned();
            let current = match net_by_currency.get(&key) {
                Some((_, money)) => *money,
                None => Money::from_parts(FixedDecimal::zero(scale)?, currency),
            };
            let updated = match line.side {
                EntrySide::Debit => current.checked_add(&line.amount)?,
                EntrySide::Credit => current.checked_sub(&line.amount)?,
            };
            net_by_currency.insert(key, (currency, updated));
        }
    }

    for (currency, net) in net_by_currency.values() {
        if !net.amount().is_zero() {
            return Err(AccountingError::UnbalancedCurrency {
                currency: *currency,
                debits: net.to_decimal_string(),
                credits: "0".to_string(),
            });
        }
    }

    Ok(())
}

/// Converts a [`JournalEntry`] to its canonical JSON-serializable representation.
pub fn to_canonical_entry(entry: &JournalEntry) -> CanonicalJournalEntry {
    CanonicalJournalEntry {
        entry_id: entry.entry_id.clone(),
        environment: entry.environment,
        idempotency_key: entry.idempotency_key.clone(),
        external_event_id: entry.external_event_id.clone(),
        effective_at: entry.effective_at,
        recorded_at: entry.recorded_at,
        reverses_entry_id: entry.reverses_entry_id.clone(),
        description: entry.description.clone(),
        lines: canonical_lines(&entry.lines),
        quantities: canonical_quantities(&entry.quantities),
        content_hash: entry.content_hash.clone(),
    }
}
