//! Bounded model checking harnesses for Kani (`Q667`).
//!
//! Only compiled when running under `cargo kani` (`#[cfg(kani)]`).

use maxfolio_domain::{JournalEntryId, LedgerAccountId, Money, Timestamp};

use crate::{
    AccountType, AccountingError, EntrySide, JournalEntryDraft, JournalLine, LedgerEnvironment,
    build_reversal, compute_account_balances, post_journal,
};

fn sample_ts() -> Timestamp {
    let Ok(ts) = Timestamp::parse_rfc3339("2026-01-10T12:00:00Z") else {
        panic!("hardcoded RFC 3339 timestamp must parse");
    };
    ts
}

fn format_cents_exact(cents: i64) -> String {
    let abs = cents.unsigned_abs();
    let sign = if cents < 0 { "-" } else { "" };
    format!("{sign}{}.{:02}", abs / 100, abs % 100)
}

fn exact_usd_from_cents(cents: i64) -> Option<Money> {
    Money::new(&format_cents_exact(cents), "USD", 2).ok()
}

#[kani::proof]
fn prove_balanced_entry_accepted_and_net_zero() {
    let cents: i64 = kani::any();
    kani::assume(cents > 0 && cents <= 1_000_000_000);
    let Some(amount) = exact_usd_from_cents(cents) else {
        return;
    };
    let (Ok(cash_id), Ok(eq_id), Ok(je_id)) = (
        LedgerAccountId::parse("cash_usd"),
        LedgerAccountId::parse("contrib_usd"),
        JournalEntryId::parse("je-kani"),
    ) else {
        return;
    };

    let draft = JournalEntryDraft {
        entry_id: je_id,
        environment: LedgerEnvironment::Research,
        idempotency_key: "kani-bal".to_string(),
        external_event_id: None,
        effective_at: sample_ts(),
        recorded_at: sample_ts(),
        reverses_entry_id: None,
        description: "kani balanced".to_string(),
        lines: vec![
            JournalLine {
                account_id: cash_id,
                account_type: AccountType::Asset,
                side: EntrySide::Debit,
                amount,
                memo: None,
            },
            JournalLine {
                account_id: eq_id,
                account_type: AccountType::Equity,
                side: EntrySide::Credit,
                amount,
                memo: None,
            },
        ],
        quantities: vec![],
    };

    let res = post_journal(draft);
    assert!(res.is_ok());
}

#[kani::proof]
fn prove_unbalanced_entry_rejected() {
    let a: i64 = kani::any();
    let b: i64 = kani::any();
    kani::assume(a > 0 && a <= 1_000_000);
    kani::assume(b > 0 && b <= 1_000_000);
    kani::assume(a != b);

    let (Some(am_a), Some(am_b)) = (exact_usd_from_cents(a), exact_usd_from_cents(b)) else {
        return;
    };
    let (Ok(cash_id), Ok(eq_id), Ok(je_id)) = (
        LedgerAccountId::parse("cash_usd"),
        LedgerAccountId::parse("contrib_usd"),
        JournalEntryId::parse("je-kani-unbal"),
    ) else {
        return;
    };

    let draft = JournalEntryDraft {
        entry_id: je_id,
        environment: LedgerEnvironment::Research,
        idempotency_key: "kani-unbal".to_string(),
        external_event_id: None,
        effective_at: sample_ts(),
        recorded_at: sample_ts(),
        reverses_entry_id: None,
        description: "kani unbalanced".to_string(),
        lines: vec![
            JournalLine {
                account_id: cash_id,
                account_type: AccountType::Asset,
                side: EntrySide::Debit,
                amount: am_a,
                memo: None,
            },
            JournalLine {
                account_id: eq_id,
                account_type: AccountType::Equity,
                side: EntrySide::Credit,
                amount: am_b,
                memo: None,
            },
        ],
        quantities: vec![],
    };

    assert!(matches!(
        post_journal(draft),
        Err(AccountingError::UnbalancedCurrency { .. })
    ));
}

#[kani::proof]
fn prove_reversal_restores_zero_balance() {
    let cents: i64 = kani::any();
    kani::assume(cents > 0 && cents <= 1_000_000_000);
    let Some(amount) = exact_usd_from_cents(cents) else {
        return;
    };
    let (Ok(cash_id), Ok(eq_id), Ok(je_id), Ok(rev_id)) = (
        LedgerAccountId::parse("cash_usd"),
        LedgerAccountId::parse("contrib_usd"),
        JournalEntryId::parse("je-orig"),
        JournalEntryId::parse("je-rev"),
    ) else {
        return;
    };

    let Ok(orig) = post_journal(JournalEntryDraft {
        entry_id: je_id,
        environment: LedgerEnvironment::Research,
        idempotency_key: "kani-orig".to_string(),
        external_event_id: None,
        effective_at: sample_ts(),
        recorded_at: sample_ts(),
        reverses_entry_id: None,
        description: "kani orig".to_string(),
        lines: vec![
            JournalLine {
                account_id: cash_id,
                account_type: AccountType::Asset,
                side: EntrySide::Debit,
                amount,
                memo: None,
            },
            JournalLine {
                account_id: eq_id,
                account_type: AccountType::Equity,
                side: EntrySide::Credit,
                amount,
                memo: None,
            },
        ],
        quantities: vec![],
    }) else {
        return;
    };

    let Ok(rev) = build_reversal(
        &orig,
        rev_id,
        "kani-rev".to_string(),
        sample_ts(),
        sample_ts(),
        "kani rev".to_string(),
    ) else {
        return;
    };

    let Ok(balances) = compute_account_balances(&[orig, rev]) else {
        panic!("compute_account_balances must succeed for valid entry + reversal");
    };
    for v in balances.values() {
        assert!(v.amount().is_zero());
    }
}

#[kani::proof]
fn prove_non_positive_line_rejected() {
    let cents: i64 = kani::any();
    kani::assume(cents <= 0 && cents >= -1_000_000);
    let Some(amount) = exact_usd_from_cents(cents) else {
        return;
    };
    let (Ok(cash_id), Ok(eq_id), Ok(je_id)) = (
        LedgerAccountId::parse("cash_usd"),
        LedgerAccountId::parse("contrib_usd"),
        JournalEntryId::parse("je-nonpos"),
    ) else {
        return;
    };

    let res = post_journal(JournalEntryDraft {
        entry_id: je_id,
        environment: LedgerEnvironment::Research,
        idempotency_key: "kani-nonpos".to_string(),
        external_event_id: None,
        effective_at: sample_ts(),
        recorded_at: sample_ts(),
        reverses_entry_id: None,
        description: "kani nonpos".to_string(),
        lines: vec![
            JournalLine {
                account_id: cash_id,
                account_type: AccountType::Asset,
                side: EntrySide::Debit,
                amount,
                memo: None,
            },
            JournalLine {
                account_id: eq_id,
                account_type: AccountType::Equity,
                side: EntrySide::Credit,
                amount,
                memo: None,
            },
        ],
        quantities: vec![],
    });

    assert!(matches!(res, Err(AccountingError::NonPositiveAmount)));
}
