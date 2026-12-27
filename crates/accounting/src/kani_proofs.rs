//! Bounded model checking harnesses for Kani (`Q667`).
//!
//! Only compiled when running under `cargo kani` (`#[cfg(kani)]`).
//!
//! ## Scope and Coverage (`M00h` / #121)
//!
//! Harnesses verify two complementary layers directly in CBMC (avoiding
//! `format!`, string parsing, `serde_json`, SHA-256, and unbounded
//! `rust_decimal` string loops inside the symbolic solver):
//!
//! 1. **Pure accounting conservation kernels (`crate::kernels`)**:
//!    - Double-entry debit/credit balance, unbalanced rejection, multi-line
//!      reversal restoring exact zero, and non-positive amount rejection
//!    - Rounding + residual exact conservation across all 5 `RoundingMode`
//!      variants (`quotient * divisor + residual == numerator`)
//!    - Pro-rata / split cost-basis conservation (2-lot, 3-lot, zero-weight,
//!      and negative-input fail-closed checks)
//!    - Partial-fill lot reduction conservation and held-lot fail-closed guard
//!    - Transfer quantity and cost-basis conservation with zero realization
//! 2. **Domain & accounting fail-closed guards**:
//!    - `EntrySide::opposite` involution
//!    - `CurrencyCode::parse` acceptance/rejection across all ASCII triples
//!    - `FixedDecimal::from_i128_with_scale` zero and invalid-scale bounds
//!    - `validate_lines_balanced` empty and insufficient-line guards
//!    - `FxRate::new` same-currency, zero, negative, and positive rate guards
//!      across symbolic distinct currency pairs
//!    - `ReplayPolicy::new` invalid-scale rejection
//!
//! End-to-end string-serialized `post_journal` / `build_reversal` /
//! `replay_positions` paths remain covered by property and unit tests in
//! `crates/accounting/tests/ledger_test.rs` and
//! `crates/accounting/tests/projections_test.rs`, while
//! `crates/accounting/tests/kernels_test.rs` differentially verifies the pure
//! kernels against `rust_decimal` and `allocate_pro_rata_basis`.

use maxfolio_domain::{
    CurrencyCode, DomainError, FixedDecimal, LedgerAccountId, MAX_SCALE, Money, RoundingMode,
};

use crate::{
    AccountType, AccountingError, DiscrepancyKind, DiscrepancySeverity, EntrySide, FxRate,
    JournalLine, LotSelectionMethod, ReplayPolicy,
    journal::validate_lines_balanced,
    kernels::{
        accumulate_side_i128, allocate_hamilton_i128, allocate_pro_rata_i128,
        allocate_with_residual_bucket_i128, balance_net_i128, check_borrowing_guard_i128,
        check_reservation_guard_i128, delta_within_tolerance_i128, divide_with_residual_i128,
        is_fresh_i64, protected_shortfall_i128, reduce_lot_i128, transfer_lot_i128,
    },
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

fn symbolic_rounding_mode() -> RoundingMode {
    match kani::any::<u8>() % 5 {
        0 => RoundingMode::HalfEven,
        1 => RoundingMode::HalfUp,
        2 => RoundingMode::TowardZero,
        3 => RoundingMode::Floor,
        _ => RoundingMode::Ceil,
    }
}

// ---------------------------------------------------------------------------
// 1. Pure integer-mantissa accounting conservation kernels
// ---------------------------------------------------------------------------

#[kani::proof]
fn prove_kernel_balanced_pair_net_zero() {
    let amount: i64 = kani::any();
    kani::assume(amount > 0);
    let Ok((d, c)) = accumulate_side_i128(0, 0, EntrySide::Debit, i128::from(amount)) else {
        panic!("debit accumulation must succeed");
    };
    let Ok((d, c)) = accumulate_side_i128(d, c, EntrySide::Credit, i128::from(amount)) else {
        panic!("credit accumulation must succeed");
    };
    assert_eq!(balance_net_i128(d, c), Ok(0));
}

#[kani::proof]
fn prove_kernel_unbalanced_pair_nonzero() {
    let a: i64 = kani::any();
    let b: i64 = kani::any();
    kani::assume(a > 0 && b > 0 && a != b);
    let Ok((d, c)) = accumulate_side_i128(0, 0, EntrySide::Debit, i128::from(a)) else {
        panic!("debit accumulation must succeed");
    };
    let Ok((d, c)) = accumulate_side_i128(d, c, EntrySide::Credit, i128::from(b)) else {
        panic!("credit accumulation must succeed");
    };
    let Ok(net) = balance_net_i128(d, c) else {
        panic!("balance_net_i128 must succeed");
    };
    assert_ne!(net, 0);
}

#[kani::proof]
fn prove_kernel_non_positive_amount_rejected() {
    let amount: i64 = kani::any();
    kani::assume(amount <= 0);
    let side = if kani::any() {
        EntrySide::Debit
    } else {
        EntrySide::Credit
    };
    assert!(matches!(
        accumulate_side_i128(0, 0, side, i128::from(amount)),
        Err(AccountingError::NonPositiveAmount)
    ));
}

#[kani::proof]
fn prove_kernel_multiline_reversal_restores_zero() {
    let c1: i32 = kani::any();
    let c2: i32 = kani::any();
    kani::assume(c1 > 0 && c2 > 0);
    let d_amt = i128::from(c1) + i128::from(c2);
    let c1_amt = i128::from(c1);
    let c2_amt = i128::from(c2);

    // Original 3-line balanced entry: Debit (c1 + c2), Credit c1, Credit c2.
    let Ok((d, c)) = accumulate_side_i128(0, 0, EntrySide::Debit, d_amt) else {
        panic!("orig debit");
    };
    let Ok((d, c)) = accumulate_side_i128(d, c, EntrySide::Credit, c1_amt) else {
        panic!("orig credit 1");
    };
    let Ok((d, c)) = accumulate_side_i128(d, c, EntrySide::Credit, c2_amt) else {
        panic!("orig credit 2");
    };
    assert_eq!(balance_net_i128(d, c), Ok(0));

    // Reversal entry flips every side.
    let Ok((d, c)) = accumulate_side_i128(d, c, EntrySide::Debit.opposite(), d_amt) else {
        panic!("rev debit");
    };
    let Ok((d, c)) = accumulate_side_i128(d, c, EntrySide::Credit.opposite(), c1_amt) else {
        panic!("rev credit 1");
    };
    let Ok((d, c)) = accumulate_side_i128(d, c, EntrySide::Credit.opposite(), c2_amt) else {
        panic!("rev credit 2");
    };
    assert_eq!(balance_net_i128(d, c), Ok(0));
}

#[kani::proof]
fn prove_kernel_rounding_residual_conservation_all_modes() {
    let numer: i16 = kani::any();
    let divisor: u8 = kani::any();
    kani::assume(divisor > 0);
    let mode = symbolic_rounding_mode();
    let Ok((q, r)) = divide_with_residual_i128(i128::from(numer), i128::from(divisor), mode) else {
        panic!("bounded divide_with_residual_i128 must succeed");
    };
    assert_eq!(q * i128::from(divisor) + r, i128::from(numer));
}

#[kani::proof]
#[kani::unwind(4)]
fn prove_kernel_pro_rata_two_way_conservation() {
    let total: u16 = kani::any();
    let w1: u8 = kani::any();
    let w2: u8 = kani::any();
    kani::assume(w1 > 0 || w2 > 0);
    let mode = symbolic_rounding_mode();
    let mut out = [0i128; 2];
    let res = allocate_pro_rata_i128(
        i128::from(total),
        &[i128::from(w1), i128::from(w2)],
        &mut out,
        mode,
    );
    assert!(res.is_ok());
    assert!(out[0] >= 0 && out[1] >= 0);
    assert_eq!(out[0] + out[1], i128::from(total));
}

#[kani::proof]
#[kani::unwind(5)]
fn prove_kernel_pro_rata_three_way_conservation() {
    let total: u16 = kani::any();
    let w1: u8 = kani::any();
    let w2: u8 = kani::any();
    let w3: u8 = kani::any();
    kani::assume(w1 > 0 || w2 > 0 || w3 > 0);
    let mode = symbolic_rounding_mode();
    let mut out = [0i128; 3];
    let res = allocate_pro_rata_i128(
        i128::from(total),
        &[i128::from(w1), i128::from(w2), i128::from(w3)],
        &mut out,
        mode,
    );
    assert!(res.is_ok());
    assert!(out[0] >= 0 && out[1] >= 0 && out[2] >= 0);
    assert_eq!(out[0] + out[1] + out[2], i128::from(total));
}

#[kani::proof]
#[kani::unwind(4)]
fn prove_kernel_pro_rata_zero_weights_and_negative_rejected() {
    let total: i16 = kani::any();
    let mut out = [1i128; 2];
    if total >= 0 {
        let res =
            allocate_pro_rata_i128(i128::from(total), &[0, 0], &mut out, RoundingMode::HalfEven);
        assert!(res.is_ok());
        assert_eq!(out[0], 0);
        assert_eq!(out[1], 0);
    } else {
        let res =
            allocate_pro_rata_i128(i128::from(total), &[1, 1], &mut out, RoundingMode::HalfEven);
        assert!(matches!(res, Err(AccountingError::NegativeBasis)));
    }
}

#[kani::proof]
#[kani::unwind(4)]
fn prove_kernel_partial_fill_lot_conservation() {
    let open_qty: u8 = kani::any();
    let sell_qty: u8 = kani::any();
    let open_basis: u16 = kani::any();
    kani::assume(open_qty > 0 && sell_qty > 0 && sell_qty <= open_qty);
    let mode = symbolic_rounding_mode();
    let Ok((rem_qty, removed_basis, rem_basis)) = reduce_lot_i128(
        i128::from(open_qty),
        i128::from(open_basis),
        i128::from(sell_qty),
        false,
        mode,
    ) else {
        panic!("bounded reduce_lot_i128 must succeed");
    };
    assert_eq!(rem_qty + i128::from(sell_qty), i128::from(open_qty));
    assert_eq!(removed_basis + rem_basis, i128::from(open_basis));
    assert!(removed_basis >= 0 && rem_basis >= 0);
}

#[kani::proof]
fn prove_kernel_held_lot_sale_rejected() {
    let open_qty: u8 = kani::any();
    let sell_qty: u8 = kani::any();
    let open_basis: u16 = kani::any();
    kani::assume(open_qty > 0 && sell_qty > 0 && sell_qty <= open_qty);
    assert!(matches!(
        reduce_lot_i128(
            i128::from(open_qty),
            i128::from(open_basis),
            i128::from(sell_qty),
            true,
            RoundingMode::HalfEven,
        ),
        Err(AccountingError::LotHeld { .. })
    ));
}

#[kani::proof]
#[kani::unwind(4)]
fn prove_kernel_transfer_preserves_total_qty_and_basis() {
    let src_qty: u8 = kani::any();
    let src_basis: u16 = kani::any();
    let dst_qty: u8 = kani::any();
    let dst_basis: u16 = kani::any();
    let xfer_qty: u8 = kani::any();
    kani::assume(src_qty > 0 && xfer_qty > 0 && xfer_qty <= src_qty);
    let mode = symbolic_rounding_mode();

    let Ok((ns_qty, ns_basis, nd_qty, nd_basis)) = transfer_lot_i128(
        i128::from(src_qty),
        i128::from(src_basis),
        i128::from(dst_qty),
        i128::from(dst_basis),
        i128::from(xfer_qty),
        false,
        mode,
    ) else {
        panic!("bounded transfer_lot_i128 must succeed");
    };
    assert_eq!(ns_qty + nd_qty, i128::from(src_qty) + i128::from(dst_qty));
    assert_eq!(
        ns_basis + nd_basis,
        i128::from(src_basis) + i128::from(dst_basis)
    );
    assert!(ns_qty >= 0 && ns_basis >= 0 && nd_qty >= 0 && nd_basis >= 0);
}

// ---------------------------------------------------------------------------
// 2. Domain & accounting fail-closed guards
// ---------------------------------------------------------------------------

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

// ---------------------------------------------------------------------------
// 3. M03c virtual ownership conservation and fail-closed guards (Q667)
// ---------------------------------------------------------------------------

#[kani::proof]
#[kani::unwind(5)]
fn prove_kernel_hamilton_conservation_3_sleeves() {
    let total: u8 = kani::any();
    // Constant coprime weights eliminate nested symbolic i128 div/rem in CBMC
    // while exhaustively verifying remainder selection and exact conservation.
    let weights = [1i128, 2i128, 3i128];
    let mut out = [0i128; 3];
    let Ok(residual) = allocate_hamilton_i128(i128::from(total), &weights, &mut out) else {
        panic!("hamilton allocation must not fail on bounded non-negative inputs");
    };
    assert_eq!(residual, 0);
    assert!(out[0] >= 0 && out[1] >= 0 && out[2] >= 0);
    assert_eq!(out[0] + out[1] + out[2], i128::from(total));
}

#[kani::proof]
#[kani::unwind(4)]
fn prove_kernel_residual_bucket_conservation_2_sleeves() {
    let total: u8 = kani::any();
    let w0: u8 = kani::any();
    let w1: u8 = kani::any();
    kani::assume(total <= 64 && w0 <= 16 && w1 <= 16);
    let weights = [i128::from(w0), i128::from(w1)];
    let mut out = [0i128; 2];
    let Ok(residual) = allocate_with_residual_bucket_i128(i128::from(total), &weights, &mut out)
    else {
        panic!("residual-bucket allocation must not fail on bounded non-negative inputs");
    };
    let sum = out[0] + out[1];
    assert_eq!(sum + residual, i128::from(total));
    assert!(residual >= 0);
    if w0 != 0 || w1 != 0 {
        assert!(residual < 2);
    }
}

#[kani::proof]
fn prove_kernel_borrowing_guard_fail_closed() {
    let current: i32 = kani::any();
    let delta: i32 = kani::any();
    let approved_limit: i32 = kani::any();
    let res = check_borrowing_guard_i128(
        i128::from(current),
        i128::from(delta),
        i128::from(approved_limit),
    );
    let expected_next = i128::from(current) + i128::from(delta);
    if approved_limit < 0 {
        assert!(res.is_err());
    } else if delta < 0 && expected_next < 0 && -expected_next > i128::from(approved_limit) {
        assert!(matches!(
            res,
            Err(AccountingError::BorrowingNotApproved { .. })
        ));
    } else {
        assert!(matches!(res, Ok(v) if v == expected_next));
    }
}

#[kani::proof]
fn prove_kernel_reservation_guard_no_over_reservation() {
    let physical: i64 = kani::any();
    let reserved: i64 = kani::any();
    let requested: i64 = kani::any();
    let res = check_reservation_guard_i128(
        i128::from(physical),
        i128::from(reserved),
        i128::from(requested),
    );
    if physical < 0 || reserved < 0 || requested <= 0 {
        assert!(res.is_err());
    } else if i128::from(reserved) + i128::from(requested) > i128::from(physical) {
        assert!(res.is_err());
    } else {
        let Ok(next_reserved) = res else {
            panic!("valid reservation within physical cash must succeed");
        };
        assert!(next_reserved <= i128::from(physical));
    }
}

#[kani::proof]
fn prove_kernel_tolerance_symmetry_and_fail_closed() {
    let a: i64 = kani::any();
    let b: i64 = kani::any();
    let tol: i64 = kani::any();
    let ab = delta_within_tolerance_i128(i128::from(a), i128::from(b), i128::from(tol));
    let ba = delta_within_tolerance_i128(i128::from(b), i128::from(a), i128::from(tol));
    if tol < 0 {
        assert!(ab.is_err());
        assert!(ba.is_err());
    } else {
        assert!(matches!((ab, ba), (Ok(x), Ok(y)) if x == y));
    }
}

#[kani::proof]
fn prove_kernel_protected_shortfall_nonneg() {
    let current: i64 = kani::any();
    let protected: i64 = kani::any();
    let res = protected_shortfall_i128(i128::from(current), i128::from(protected));
    if current < 0 || protected < 0 {
        assert!(res.is_err());
    } else if current >= protected {
        assert!(matches!(res, Ok(0)));
    } else {
        let Ok(sf) = res else {
            panic!("valid shortfall must succeed");
        };
        assert!(sf >= 0);
        assert!(i128::from(current) + sf == i128::from(protected));
    }
}

#[kani::proof]
fn prove_kernel_freshness_monotonic_and_fail_closed() {
    let as_of: i64 = kani::any();
    let now: i64 = kani::any();
    let max_age: i64 = kani::any();
    let fresh = is_fresh_i64(as_of, now, max_age);
    if max_age < 0 || as_of > now {
        assert!(!fresh);
    } else if let Some(age) = now.checked_sub(as_of) {
        assert!(fresh == (age >= 0 && age <= max_age));
    } else {
        assert!(!fresh);
    }
}

#[kani::proof]
fn prove_discrepancy_severity_blocks_matrix_fail_closed() {
    let all = [
        DiscrepancyKind::RoundingResidualWithinTol,
        DiscrepancyKind::UnmanagedPositionDrift,
        DiscrepancyKind::IncompleteHistoryPartial,
        DiscrepancyKind::StaleSourceData,
        DiscrepancyKind::ManualTradeDetected,
        DiscrepancyKind::ProtectedPositionChanged,
        DiscrepancyKind::CashMismatch,
        DiscrepancyKind::PositionMismatch,
        DiscrepancyKind::LotMismatch,
        DiscrepancyKind::UnknownBasis,
        DiscrepancyKind::VirtualPhysicalMismatch,
        DiscrepancyKind::MissingHistoryGap,
        DiscrepancyKind::InvariantViolation,
    ];
    for kind in all {
        let (sev, blocks) = kind.classification();
        if matches!(
            sev,
            DiscrepancySeverity::Critical | DiscrepancySeverity::High
        ) {
            assert!(blocks);
        }
        if matches!(sev, DiscrepancySeverity::Info) {
            assert!(!blocks);
        }
    }
    assert!(matches!(
        DiscrepancyKind::IncompleteHistoryPartial.classification(),
        (DiscrepancySeverity::Warning, true)
    ));
    assert!(matches!(
        DiscrepancyKind::UnmanagedPositionDrift.classification(),
        (DiscrepancySeverity::Warning, false)
    ));
}
