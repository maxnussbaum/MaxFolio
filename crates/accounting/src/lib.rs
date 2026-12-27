//! Pure double-entry accounting ledger, linked reversals, and explicit FX conversion.

pub mod fx;
pub mod journal;
#[cfg(kani)]
pub mod kani_proofs;
pub mod types;

pub use fx::{FxConversionResult, FxRate, convert_fx};
pub use journal::{
    build_reversal, compute_account_balances, post_journal, to_canonical_entry,
    verify_ledger_balanced,
};
pub use types::{
    AccountType, AccountingError, CanonicalJournalEntry, CanonicalJournalLine,
    CanonicalQuantityMovement, EntrySide, JournalEntry, JournalEntryDraft, JournalLine,
    LedgerAccount, LedgerEnvironment, MAX_KEY_LEN, QuantityMovement,
};
