//! Bounded model checking harnesses for Kani (`Q667`).
//!
//! Only compiled when running under `cargo kani` (`#[cfg(kani)]`).
//!
//! ## Scope and CBMC Tractability Note (`M00h` / #121)
//!
//! Harnesses verify pure, CBMC-tractable accounting and domain invariants
//! directly using [`FixedDecimal::from_i128_with_scale`] (avoiding `format!`,
//! string parsing, `serde_json`, SHA-256, and unbounded `rust_decimal` loops
//! inside the symbolic solver).
//!
//! The original 9 end-to-end `M03a`/`M03b` harnesses (`post_journal`,
//! `build_reversal`, and `replay_positions` covering balanced/unbalanced
//! postings, reversals, non-positive amounts, partial fills, splits, transfers,
//! held lots, and replay determinism) exceeded the 30-minute `nightly.yml`
//! timeout because CBMC unwound `core::fmt::builders::PadAdapter::write_str`,
//! `Decimal::normalize_assign`, `core::str::validations::run_utf8_validation`,
//! and `rust_decimal::ops::add::unaligned_add`. Those full end-to-end
//! conservation invariants remain exercised by property and unit tests in
//! `crates/accounting/tests/ledger_test.rs` and
//! `crates/accounting/tests/projections_test.rs`; pure integer-kernel
//! conservation harnesses (and `M03c`/`M09b`/`M10a`/`M28a` harnesses) remain
//! tracked under `M00h`.

use maxfolio_domain::{
    CurrencyCode, DomainError, FixedDecimal, LedgerAccountId, MAX_SCALE, Money, RoundingMode,
};

use crate::{
    AccountType, AccountingError, EntrySide, FxRate, JournalLine, LotSelectionMethod, ReplayPolicy,
    journal::validate_lines_balanced,
};

fn usd(cents: i32) -> Option<Money> {
    let ccy = CurrencyCode::parse("USD").ok()?;
    let amount = FixedDecimal::from_i128_with_scale(i128::from(cents), 2).ok()?;
    Some(Money::from_parts(amount, ccy))
}

fn fixed_2(cents: i32) -> Option<FixedDecimal> {
    FixedDecimal::from_i128_with_scale(i128::from(cents), 2).ok()
}

fn line(acct: &str, acct_type: AccountType, side: EntrySide, amount: Money) -> Option<JournalLine> {
    Some(JournalLine {
        account_id: LedgerAccountId::parse(acct).ok()?,
        account_type: acct_type,
        side,
        amount,
        memo: None,
    })
}

fn symbolic_currency() -> CurrencyCode {
    let b0: u8 = kani::any();
    let b1: u8 = kani::any();
    let b2: u8 = kani::any();
    kani::assume(b0.is_ascii_uppercase() && b1.is_ascii_uppercase() && b2.is_ascii_uppercase());
    let buf = [b0, b1, b2];
    let Ok(s) = std::str::from_utf8(&buf) else {
        panic!("ASCII uppercase bytes must be valid UTF-8");
    };
    let Ok(ccy) = CurrencyCode::parse(s) else {
        panic!("three ASCII uppercase bytes must parse as CurrencyCode");
    };
    ccy
}

#[kani::proof]
fn prove_entry_side_opposite_involution() {
    let is_debit: bool = kani::any();
    let side = if is_debit {
        EntrySide::Debit
    } else {
        EntrySide::Credit
    };
    assert_eq!(side.opposite().opposite(), side);
    assert_ne!(side.opposite(), side);
}

#[kani::proof]
#[kani::unwind(4)]
fn prove_currency_code_accepts_uppercase_triples() {
    let ccy = symbolic_currency();
    let bytes = ccy.as_str().as_bytes();
    assert_eq!(bytes.len(), 3);
    assert!(bytes.iter().all(u8::is_ascii_uppercase));
}

#[kani::proof]
#[kani::unwind(4)]
fn prove_currency_code_rejects_non_uppercase_byte() {
    let b0: u8 = kani::any();
    let b1: u8 = kani::any();
    let b2: u8 = kani::any();
    kani::assume(b0.is_ascii() && b1.is_ascii() && b2.is_ascii());
    kani::assume(!b0.is_ascii_uppercase() || !b1.is_ascii_uppercase() || !b2.is_ascii_uppercase());
    let buf = [b0, b1, b2];
    let Ok(s) = std::str::from_utf8(&buf) else {
        panic!("ASCII bytes must be valid UTF-8");
    };
    assert!(matches!(
        CurrencyCode::parse(s),
        Err(DomainError::InvalidCurrency(_))
    ));
}

#[kani::proof]
fn prove_fixed_decimal_zero_not_negative() {
    let scale: u8 = kani::any();
    kani::assume(scale <= MAX_SCALE);
    let Ok(val) = FixedDecimal::from_i128_with_scale(0, scale) else {
        panic!("zero must succeed for all scales <= MAX_SCALE");
    };
    assert!(val.is_zero());
    assert!(!val.is_negative());
    assert_eq!(val.scale(), scale);
}

#[kani::proof]
fn prove_fixed_decimal_invalid_scale_rejected() {
    let scale: u8 = kani::any();
    kani::assume(scale > MAX_SCALE);
    assert!(matches!(
        FixedDecimal::from_i128_with_scale(1, scale),
        Err(DomainError::InvalidScale { .. })
    ));
}

#[kani::proof]
#[kani::unwind(4)]
fn prove_insufficient_lines_rejected() {
    let cents: i32 = kani::any();
    kani::assume(cents > 0 && cents <= 1_000_000);
    let Some(amount) = usd(cents) else {
        return;
    };
    let Some(l1) = line("a", AccountType::Asset, EntrySide::Debit, amount) else {
        return;
    };

    assert!(matches!(
        validate_lines_balanced(&[]),
        Err(AccountingError::EmptyJournal)
    ));
    assert!(matches!(
        validate_lines_balanced(&[l1]),
        Err(AccountingError::InsufficientLines)
    ));
}

#[kani::proof]
#[kani::unwind(4)]
fn prove_fx_same_currency_rejected() {
    let ccy = symbolic_currency();
    let rate_raw: i32 = kani::any();
    kani::assume(rate_raw > 0 && rate_raw <= 1_000_000);
    let Some(rate) = fixed_2(rate_raw) else {
        return;
    };
    assert!(matches!(
        FxRate::new(ccy, ccy, rate),
        Err(AccountingError::SameFxCurrency)
    ));
}

#[kani::proof]
#[kani::unwind(4)]
fn prove_fx_non_positive_rate_rejected() {
    let base = symbolic_currency();
    let quote = symbolic_currency();
    kani::assume(base != quote);
    let rate_raw: i32 = kani::any();
    kani::assume(rate_raw <= 0 && rate_raw >= -1_000_000);
    let Some(rate) = fixed_2(rate_raw) else {
        return;
    };
    let res = FxRate::new(base, quote, rate);
    if rate_raw == 0 {
        assert!(matches!(res, Err(AccountingError::ZeroFxRate)));
    } else {
        assert!(matches!(res, Err(AccountingError::InvalidFxRate)));
    }
}

#[kani::proof]
#[kani::unwind(4)]
fn prove_fx_positive_rate_accepted() {
    let base = symbolic_currency();
    let quote = symbolic_currency();
    kani::assume(base != quote);
    let rate_raw: i32 = kani::any();
    kani::assume(rate_raw > 0 && rate_raw <= 1_000_000);
    let Some(rate) = fixed_2(rate_raw) else {
        return;
    };
    let Ok(fx) = FxRate::new(base, quote, rate) else {
        panic!("strictly positive cross-currency rate must be accepted");
    };
    assert_eq!(fx.base(), base);
    assert_eq!(fx.quote(), quote);
    assert_eq!(*fx.rate(), rate);
}

#[kani::proof]
#[kani::unwind(16)]
fn prove_replay_policy_rejects_invalid_scales() {
    let money_scale: u8 = kani::any();
    let qty_scale: u8 = kani::any();
    kani::assume(money_scale > MAX_SCALE || qty_scale > MAX_SCALE);
    let res = ReplayPolicy::new(
        "1",
        RoundingMode::HalfEven,
        money_scale,
        qty_scale,
        LotSelectionMethod::Fifo,
    );
    if money_scale > MAX_SCALE {
        assert!(matches!(
            res,
            Err(AccountingError::InvalidField {
                field: "money_scale",
                ..
            })
        ));
    } else {
        assert!(matches!(
            res,
            Err(AccountingError::InvalidField {
                field: "quantity_scale",
                ..
            })
        ));
    }
}
