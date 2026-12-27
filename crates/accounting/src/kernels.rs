//! Pure, zero-allocation integer-mantissa accounting kernels (`Q667`).
//!
//! These functions capture the core arithmetic conservation invariants of
//! double-entry balancing, pro-rata basis allocation, partial-fill lot reduction,
//! basis-preserving transfers, and explicit rounding/residual conservation
//! without heap allocation, string formatting, `serde_json`, or hashing —
//! making them directly tractable for Kani bounded model checking as well as
//! differential testing against `rust_decimal` and `proptest`.

use maxfolio_domain::RoundingMode;

use crate::types::{AccountingError, EntrySide};

/// Accumulates a single journal line amount onto `(debit_sum, credit_sum)`.
///
/// Rejects non-positive amounts and checked integer overflow.
pub fn accumulate_side_i128(
    debit_sum: i128,
    credit_sum: i128,
    side: EntrySide,
    amount: i128,
) -> Result<(i128, i128), AccountingError> {
    if amount <= 0 {
        return Err(AccountingError::NonPositiveAmount);
    }
    match side {
        EntrySide::Debit => Ok((
            debit_sum
                .checked_add(amount)
                .ok_or(AccountingError::Overflow)?,
            credit_sum,
        )),
        EntrySide::Credit => Ok((
            debit_sum,
            credit_sum
                .checked_add(amount)
                .ok_or(AccountingError::Overflow)?,
        )),
    }
}

/// Computes the signed net balance `debit_sum - credit_sum` using checked math.
pub fn balance_net_i128(debit_sum: i128, credit_sum: i128) -> Result<i128, AccountingError> {
    debit_sum
        .checked_sub(credit_sum)
        .ok_or(AccountingError::Overflow)
}

/// Divides `numerator` by strictly positive `divisor` under `mode`, returning
/// `(quotient, residual)` such that `quotient * divisor + residual == numerator`.
pub fn divide_with_residual_i128(
    numerator: i128,
    divisor: i128,
    mode: RoundingMode,
) -> Result<(i128, i128), AccountingError> {
    if divisor <= 0 {
        return Err(AccountingError::InvalidField {
            field: "divisor",
            reason: "must be strictly positive",
        });
    }
    let q = numerator
        .checked_div(divisor)
        .ok_or(AccountingError::Overflow)?;
    let r = numerator
        .checked_rem(divisor)
        .ok_or(AccountingError::Overflow)?;
    if r == 0 {
        return Ok((q, 0));
    }

    let abs_r = r.unsigned_abs();
    let abs_d = divisor.unsigned_abs();
    let double_r = abs_r.checked_mul(2).ok_or(AccountingError::Overflow)?;
    let is_neg = numerator < 0;

    let step: i128 = match mode {
        RoundingMode::TowardZero => 0,
        RoundingMode::Floor => {
            if is_neg {
                -1
            } else {
                0
            }
        }
        RoundingMode::Ceil => {
            if is_neg {
                0
            } else {
                1
            }
        }
        RoundingMode::HalfUp => {
            if double_r >= abs_d {
                if is_neg { -1 } else { 1 }
            } else {
                0
            }
        }
        RoundingMode::HalfEven => {
            if double_r > abs_d || (double_r == abs_d && (q & 1) != 0) {
                if is_neg { -1 } else { 1 }
            } else {
                0
            }
        }
    };

    let rounded = q.checked_add(step).ok_or(AccountingError::Overflow)?;
    let reconstructed = rounded
        .checked_mul(divisor)
        .ok_or(AccountingError::Overflow)?;
    let residual = numerator
        .checked_sub(reconstructed)
        .ok_or(AccountingError::Overflow)?;
    Ok((rounded, residual))
}

/// Allocates non-negative `total` across non-negative `weights` into `out`
/// so that `sum(out) == total` exactly.
///
/// The final bucket absorbs any rounding remainder. When `sum(weights) == 0`,
/// all outputs are set to `0`.
pub fn allocate_pro_rata_i128(
    total: i128,
    weights: &[i128],
    out: &mut [i128],
    mode: RoundingMode,
) -> Result<(), AccountingError> {
    if weights.len() != out.len() {
        return Err(AccountingError::InvalidField {
            field: "out",
            reason: "output slice length must match weights length",
        });
    }
    if weights.is_empty() {
        return Ok(());
    }
    if total < 0 {
        return Err(AccountingError::NegativeBasis);
    }

    let mut weight_sum: i128 = 0;
    for &w in weights {
        if w < 0 {
            return Err(AccountingError::NegativeBasis);
        }
        weight_sum = weight_sum.checked_add(w).ok_or(AccountingError::Overflow)?;
    }

    if weight_sum == 0 {
        for slot in out.iter_mut() {
            *slot = 0;
        }
        return Ok(());
    }

    let last_idx = weights.len() - 1;
    let mut running: i128 = 0;
    for idx in 0..weights.len() {
        if idx == last_idx {
            let remainder = total
                .checked_sub(running)
                .ok_or(AccountingError::Overflow)?;
            if remainder < 0 {
                return Err(AccountingError::NegativeBasis);
            }
            out[idx] = remainder;
        } else {
            let numer = total
                .checked_mul(weights[idx])
                .ok_or(AccountingError::Overflow)?;
            let (mut share, _res) = divide_with_residual_i128(numer, weight_sum, mode)?;
            let max_allowed = total
                .checked_sub(running)
                .ok_or(AccountingError::Overflow)?;
            if share > max_allowed {
                share = max_allowed;
            }
            if share < 0 {
                share = 0;
            }
            running = running
                .checked_add(share)
                .ok_or(AccountingError::Overflow)?;
            out[idx] = share;
        }
    }
    Ok(())
}

/// Computes a partial-fill or full lot reduction returning
/// `(remaining_qty, removed_basis, remaining_basis)`.
///
/// Fails closed if the lot is held, `sell_qty <= 0`, `open_qty <= 0`,
/// `open_basis < 0`, or `sell_qty > open_qty`. Guarantees exact conservation:
/// `remaining_qty + sell_qty == open_qty` and
/// `removed_basis + remaining_basis == open_basis`.
pub fn reduce_lot_i128(
    open_qty: i128,
    open_basis: i128,
    sell_qty: i128,
    held: bool,
    mode: RoundingMode,
) -> Result<(i128, i128, i128), AccountingError> {
    if held {
        return Err(AccountingError::LotHeld {
            lot_id: String::new(),
            reason: "lot is held",
        });
    }
    if open_qty <= 0 || sell_qty <= 0 {
        return Err(AccountingError::NonPositiveAmount);
    }
    if open_basis < 0 {
        return Err(AccountingError::NegativeBasis);
    }
    if sell_qty > open_qty {
        return Err(AccountingError::InvalidField {
            field: "sell_qty",
            reason: "exceeds open lot quantity",
        });
    }
    let remaining_qty = open_qty
        .checked_sub(sell_qty)
        .ok_or(AccountingError::Overflow)?;
    let mut shares = [0i128; 2];
    allocate_pro_rata_i128(open_basis, &[sell_qty, remaining_qty], &mut shares, mode)?;
    Ok((remaining_qty, shares[0], shares[1]))
}

/// Transfers `xfer_qty` units and their pro-rata cost basis from a source lot
/// to a destination lot without triggering taxable realization.
///
/// Returns `(new_src_qty, new_src_basis, new_dst_qty, new_dst_basis)`.
/// Guarantees exact conservation of both total quantity and total cost basis.
pub fn transfer_lot_i128(
    src_qty: i128,
    src_basis: i128,
    dst_qty: i128,
    dst_basis: i128,
    xfer_qty: i128,
    held: bool,
    mode: RoundingMode,
) -> Result<(i128, i128, i128, i128), AccountingError> {
    if dst_qty < 0 || dst_basis < 0 {
        return Err(AccountingError::NegativeBasis);
    }
    let (new_src_qty, moved_basis, new_src_basis) =
        reduce_lot_i128(src_qty, src_basis, xfer_qty, held, mode)?;
    let new_dst_qty = dst_qty
        .checked_add(xfer_qty)
        .ok_or(AccountingError::Overflow)?;
    let new_dst_basis = dst_basis
        .checked_add(moved_basis)
        .ok_or(AccountingError::Overflow)?;
    Ok((new_src_qty, new_src_basis, new_dst_qty, new_dst_basis))
}

/// Allocates non-negative `total` across non-negative `weights` using exact
/// floor division and returns the unallocated non-negative residual for the
/// dedicated rounding-residual bucket.
///
/// Guarantees exact conservation: `sum(out) + residual == total`.
/// When `sum(weights) == 0`, all outputs are `0` and `residual == total`.
pub fn allocate_with_residual_bucket_i128(
    total: i128,
    weights: &[i128],
    out: &mut [i128],
) -> Result<i128, AccountingError> {
    if weights.len() != out.len() {
        return Err(AccountingError::InvalidField {
            field: "out",
            reason: "output slice length must match weights length",
        });
    }
    if total < 0 {
        return Err(AccountingError::NegativeBasis);
    }
    if weights.is_empty() {
        return Ok(total);
    }

    let mut weight_sum: i128 = 0;
    for &w in weights {
        if w < 0 {
            return Err(AccountingError::NegativeBasis);
        }
        weight_sum = weight_sum.checked_add(w).ok_or(AccountingError::Overflow)?;
    }

    if weight_sum == 0 {
        for slot in out.iter_mut() {
            *slot = 0;
        }
        return Ok(total);
    }

    let mut distributed: i128 = 0;
    for idx in 0..weights.len() {
        let numer = total
            .checked_mul(weights[idx])
            .ok_or(AccountingError::Overflow)?;
        let share = numer
            .checked_div(weight_sum)
            .ok_or(AccountingError::Overflow)?;
        out[idx] = share;
        distributed = distributed
            .checked_add(share)
            .ok_or(AccountingError::Overflow)?;
    }

    total
        .checked_sub(distributed)
        .ok_or(AccountingError::Overflow)
}

/// Allocates non-negative `total` across non-negative `weights` using the
/// largest-remainder (Hamilton) method with deterministic index tie-breaking.
///
/// Callers pass weights pre-sorted by canonical `SleeveId` order so ties always
/// resolve reproducibly to the earlier sleeve. Returns `0` residual whenever
/// `sum(weights) > 0` (exact conservation: `sum(out) == total`), or returns
/// `total` unchanged when `sum(weights) == 0` (all slots set to `0`).
///
/// Zero heap allocation: performs bounded selection rounds (`O(k * r)` where
/// `r < weights.len()`) so it is directly tractable for Kani CBMC proofs.
pub fn allocate_hamilton_i128(
    total: i128,
    weights: &[i128],
    out: &mut [i128],
) -> Result<i128, AccountingError> {
    let mut residual = allocate_with_residual_bucket_i128(total, weights, out)?;
    if residual == 0 || weights.is_empty() {
        return Ok(residual);
    }

    let mut weight_sum: i128 = 0;
    for &w in weights {
        weight_sum = weight_sum.checked_add(w).ok_or(AccountingError::Overflow)?;
    }
    if weight_sum == 0 {
        return Ok(residual);
    }

    // Select the k-th largest (rem_i, !idx) candidate across `residual` passes
    // so allocation stays zero-heap-allocation for any slice length.
    let mut has_prev = false;
    let mut prev_rem: i128 = 0;
    let mut prev_idx: usize = 0;

    while residual > 0 {
        let mut found = false;
        let mut best_rem: i128 = -1;
        let mut best_idx: usize = 0;

        for (idx, &w) in weights.iter().enumerate() {
            let numer = total.checked_mul(w).ok_or(AccountingError::Overflow)?;
            let rem = numer
                .checked_rem(weight_sum)
                .ok_or(AccountingError::Overflow)?;

            // Only consider candidates strictly smaller than (prev_rem, !prev_idx)
            // i.e., rem < prev_rem, or (rem == prev_rem && idx > prev_idx).
            let strictly_after_prev =
                !has_prev || rem < prev_rem || (rem == prev_rem && idx > prev_idx);
            if !strictly_after_prev {
                continue;
            }

            let better = !found || rem > best_rem;
            if better {
                found = true;
                best_rem = rem;
                best_idx = idx;
            }
        }

        if !found {
            return Err(AccountingError::Overflow);
        }

        out[best_idx] = out[best_idx]
            .checked_add(1)
            .ok_or(AccountingError::Overflow)?;
        residual = residual.checked_sub(1).ok_or(AccountingError::Overflow)?;
        has_prev = true;
        prev_rem = best_rem;
        prev_idx = best_idx;
    }

    Ok(0)
}

/// Fail-closed guard enforcing central borrowing approval (`Q48`, `Q619`).
///
/// Rejects negative `approved_limit`. Computes `next = current_cash + delta`
/// and fails if `delta < 0` leaves `next < 0` and `-next > approved_limit`.
/// Non-negative inflows (`delta >= 0`) reduce debt and are always allowed.
///
/// Returns empty diagnostic strings inside `BorrowingNotApproved` to remain
/// zero-allocation for Kani CBMC proofs (matching `reduce_lot_i128`); callers
/// must catch and re-wrap with formatted identifiers and amounts.
pub fn check_borrowing_guard_i128(
    current_cash: i128,
    delta: i128,
    approved_limit: i128,
) -> Result<i128, AccountingError> {
    if approved_limit < 0 {
        return Err(AccountingError::InvalidField {
            field: "approved_limit",
            reason: "must be non-negative",
        });
    }
    let next = current_cash
        .checked_add(delta)
        .ok_or(AccountingError::Overflow)?;
    if delta < 0 && next < 0 {
        let deficit = next.checked_neg().ok_or(AccountingError::Overflow)?;
        if deficit > approved_limit {
            return Err(AccountingError::BorrowingNotApproved {
                sleeve_id: String::new(),
                deficit: String::new(),
                approved_limit: String::new(),
            });
        }
    }
    Ok(next)
}

/// Fail-closed guard preventing over-reservation of shared physical cash (`Q619`).
///
/// Rejects non-positive `requested`, negative `physical_cash` or
/// `reserved_total`, and any request where `reserved_total + requested > physical_cash`.
pub fn check_reservation_guard_i128(
    physical_cash: i128,
    reserved_total: i128,
    requested: i128,
) -> Result<i128, AccountingError> {
    if physical_cash < 0 || reserved_total < 0 {
        return Err(AccountingError::NegativeBasis);
    }
    if requested <= 0 {
        return Err(AccountingError::NonPositiveAmount);
    }
    let next_reserved = reserved_total
        .checked_add(requested)
        .ok_or(AccountingError::Overflow)?;
    if next_reserved > physical_cash {
        return Err(AccountingError::InvalidField {
            field: "requested",
            reason: "reservation exceeds available unreserved physical cash",
        });
    }
    Ok(next_reserved)
}

/// Returns `true` when `|expected - actual| <= tolerance` using overflow-safe
/// `i128::abs_diff` (`M03d`). Rejects negative tolerance fail-closed.
pub fn delta_within_tolerance_i128(
    expected: i128,
    actual: i128,
    tolerance: i128,
) -> Result<bool, AccountingError> {
    if tolerance < 0 {
        return Err(AccountingError::InvalidField {
            field: "tolerance",
            reason: "must be non-negative",
        });
    }
    Ok(expected.abs_diff(actual) <= tolerance.unsigned_abs())
}

/// Returns the non-negative shortfall below `protected_qty` (`max(0, protected - current)`).
///
/// Rejects negative quantities fail-closed (`Q125`).
pub fn protected_shortfall_i128(
    current_qty: i128,
    protected_qty: i128,
) -> Result<i128, AccountingError> {
    if current_qty < 0 || protected_qty < 0 {
        return Err(AccountingError::NegativeBasis);
    }
    if current_qty >= protected_qty {
        return Ok(0);
    }
    protected_qty
        .checked_sub(current_qty)
        .ok_or(AccountingError::Overflow)
}

/// Returns `true` iff `0 <= now_epoch_s - as_of_epoch_s <= max_age_s` and `max_age_s >= 0` (`Q123`).
///
/// Fails closed on future timestamps (`as_of_epoch_s > now_epoch_s`), negative
/// `max_age_s`, or integer subtraction overflow.
pub fn is_fresh_i64(as_of_epoch_s: i64, now_epoch_s: i64, max_age_s: i64) -> bool {
    if max_age_s < 0 {
        return false;
    }
    match now_epoch_s.checked_sub(as_of_epoch_s) {
        Some(age) => age >= 0 && age <= max_age_s,
        None => false,
    }
}
