"""Tests for M03a balanced journal entries, Python Decimal differential oracle (Q671), and DB integration."""

from __future__ import annotations

import json
import os
import random
from decimal import (
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
    Decimal,
)
from typing import cast

import pytest
from fastapi.testclient import TestClient
from maxfolio.api import app
from maxfolio.ledger import (
    JournalLineDTO,
    LedgerAccountDTO,
    LedgerConflictError,
    PostJournalRequest,
    QuantityMovementDTO,
    ReverseJournalRequest,
    create_ledger_account,
    post_journal_entry,
    rebuild_cash_balances,
    reverse_journal_entry,
)
from maxfolio_native import (
    build_reversal_journal_json,
    compute_ledger_balances_json,
    convert_fx_quote,
    validate_and_post_journal_json,
    verify_ledger_balanced_json,
)

_PY_ROUNDING = {
    "half_even": ROUND_HALF_EVEN,
    "half_up": ROUND_HALF_UP,
    "toward_zero": ROUND_DOWN,
    "floor": ROUND_FLOOR,
    "ceil": ROUND_CEILING,
}


def _oracle_balance_check(lines: list[dict[str, object]]) -> dict[str, Decimal]:
    """Independent naive pure-Python Decimal reference oracle for double-entry balance."""
    debits: dict[str, Decimal] = {}
    credits: dict[str, Decimal] = {}
    for line in lines:
        ccy = str(line["currency"])
        amt = Decimal(str(line["amount"]))
        if amt <= 0:
            raise ValueError("non-positive amount")
        if line["side"] == "debit":
            debits[ccy] = debits.get(ccy, Decimal("0")) + amt
        elif line["side"] == "credit":
            credits[ccy] = credits.get(ccy, Decimal("0")) + amt
        else:
            raise ValueError("invalid side")
    nets: dict[str, Decimal] = {}
    for ccy in sorted(set(debits) | set(credits)):
        d = debits.get(ccy, Decimal("0"))
        c = credits.get(ccy, Decimal("0"))
        if d != c:
            raise ValueError(f"unbalanced {ccy}: {d} != {c}")
        nets[ccy] = d - c
    return nets


def _oracle_running_balances(
    entries: list[dict[str, object]],
) -> dict[tuple[str, str], Decimal]:
    totals: dict[tuple[str, str], Decimal] = {}
    for entry in entries:
        lines = cast(list[dict[str, object]], entry["lines"])
        _oracle_balance_check(lines)
        for line in lines:
            key = (str(line["account_id"]), str(line["currency"]))
            amt = Decimal(str(line["amount"]))
            delta = amt if line["side"] == "debit" else -amt
            totals[key] = totals.get(key, Decimal("0")) + delta
    return totals


def _oracle_fx_convert(
    amount_str: str,
    rate_str: str,
    target_scale: int,
    rounding_mode: str,
) -> tuple[Decimal, Decimal]:
    exact = Decimal(amount_str) * Decimal(rate_str)
    quant = Decimal("1") if target_scale == 0 else Decimal(f"1e-{target_scale}")
    rounded = exact.quantize(quant, rounding=_PY_ROUNDING[rounding_mode])
    residual = exact - rounded
    return rounded, residual


def _fmt_cents(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def test_differential_oracle_journal_post_reversal_and_balances() -> None:
    rng = random.Random(20261226)
    native_entries: list[str] = []
    oracle_entries: list[dict[str, object]] = []

    for i in range(40):
        a_cents = rng.randint(1, 5_000_000)
        b_cents = rng.randint(1, 500_000)
        total_cents = a_cents + b_cents
        draft = {
            "entry_id": f"je-diff-{i}",
            "environment": "research",
            "idempotency_key": f"idem-diff-{i}",
            "external_event_id": f"ext-{i}",
            "effective_at": "2026-01-10T12:00:00Z",
            "recorded_at": "2026-01-10T12:00:01Z",
            "reverses_entry_id": None,
            "description": f"Differential test entry {i}",
            "lines": [
                {
                    "account_id": "sec_usd",
                    "account_type": "asset",
                    "side": "debit",
                    "amount": _fmt_cents(a_cents),
                    "currency": "USD",
                    "scale": 2,
                    "memo": None,
                },
                {
                    "account_id": "fee_usd",
                    "account_type": "expense",
                    "side": "debit",
                    "amount": _fmt_cents(b_cents),
                    "currency": "USD",
                    "scale": 2,
                    "memo": None,
                },
                {
                    "account_id": "cash_usd",
                    "account_type": "asset",
                    "side": "credit",
                    "amount": _fmt_cents(total_cents),
                    "currency": "USD",
                    "scale": 2,
                    "memo": None,
                },
            ],
            "quantities": [
                {
                    "account_id": "sec_usd",
                    "instrument_id": "SYNTH_ETF",
                    "quantity": f"{rng.randint(1, 100)}.2500",
                    "scale": 4,
                }
            ],
        }
        posted_json = validate_and_post_journal_json(json.dumps(draft))
        posted = cast(dict[str, object], json.loads(posted_json))
        native_entries.append(posted_json)
        oracle_entries.append(posted)

        if i % 4 == 0:
            rev_json = build_reversal_journal_json(
                posted_json,
                f"je-diff-{i}-rev",
                f"idem-diff-{i}-rev",
                "2026-01-10T13:00:00Z",
                "2026-01-10T13:00:01Z",
                f"Reverse {i}",
            )
            rev = cast(dict[str, object], json.loads(rev_json))
            native_entries.append(rev_json)
            oracle_entries.append(rev)

    assert verify_ledger_balanced_json(
        json.dumps([json.loads(e) for e in native_entries])
    )

    native_balances_raw = cast(
        list[dict[str, object]],
        json.loads(
            compute_ledger_balances_json(
                json.dumps([json.loads(e) for e in native_entries])
            )
        ),
    )
    native_balances = {
        (str(row["account_id"]), str(row["currency"])): Decimal(str(row["net_balance"]))
        for row in native_balances_raw
    }
    oracle_balances = _oracle_running_balances(oracle_entries)
    assert native_balances == oracle_balances

    # Tampered canonical JSON keeping original content_hash must fail closed
    tampered = cast(dict[str, object], json.loads(native_entries[0]))
    tampered["description"] = "TAMPERED DESCRIPTION"
    tampered_json = json.dumps(tampered)
    with pytest.raises(ValueError, match="content_hash mismatch"):
        build_reversal_journal_json(
            tampered_json,
            "je-tampered-rev",
            "idem-tampered-rev",
            "2026-01-10T13:00:00Z",
            "2026-01-10T13:00:01Z",
            "Should reject",
        )
    with pytest.raises(ValueError, match="content_hash mismatch"):
        compute_ledger_balances_json(json.dumps([tampered]))
    with pytest.raises(ValueError, match="content_hash mismatch"):
        verify_ledger_balanced_json(json.dumps([tampered]))


def test_differential_oracle_fx_conversion_all_rounding_modes() -> None:
    rng = random.Random(999123)
    modes = list(_PY_ROUNDING.keys())
    for _ in range(50):
        amt_cents = rng.randint(1, 1_000_000)
        rate_micro = rng.randint(500_000, 2_500_000)
        target_scale = rng.randint(0, 4)
        mode = rng.choice(modes)
        amt_str = _fmt_cents(amt_cents)
        rate_str = f"{rate_micro // 1_000_000}.{rate_micro % 1_000_000:06d}"

        native = convert_fx_quote(
            amt_str, "EUR", 2, "USD", rate_str, 6, target_scale, mode, "fx-diff-v1"
        )
        expected_target, expected_residual = _oracle_fx_convert(
            amt_str, rate_str, target_scale, mode
        )
        assert Decimal(str(native["target_amount"])) == expected_target
        assert Decimal(str(native["residual_quote"])) == expected_residual
        assert native["target_currency"] == "USD"
        assert native["rounding_mode"] == mode


def test_api_fx_quote_and_unbalanced_journal_rejected() -> None:
    client = TestClient(app)

    resp = client.post(
        "/api/v1/ledger/fx/quote",
        json={
            "amount": "10.00",
            "source_currency": "EUR",
            "source_scale": 2,
            "quote_currency": "USD",
            "rate": "1.0855",
            "rate_scale": 4,
            "target_scale": 2,
            "rounding_mode": "half_even",
            "policy_version": "fx-v1",
        },
    )
    assert resp.status_code == 200
    body = cast(dict[str, object], resp.json())
    assert body["target_amount"] == "10.86"
    assert body["residual_quote"] == "-0.005000"

    # source_scale + rate_scale > 12 must succeed with exact residual
    hi_resp = client.post(
        "/api/v1/ledger/fx/quote",
        json={
            "amount": "1.12345678",
            "source_currency": "EUR",
            "source_scale": 8,
            "quote_currency": "USD",
            "rate": "1.234567",
            "rate_scale": 6,
            "target_scale": 2,
            "rounding_mode": "half_even",
            "policy_version": "fx-v1",
        },
    )
    assert hi_resp.status_code == 200
    hi_body = cast(dict[str, object], hi_resp.json())
    expected_hi, expected_hi_res = _oracle_fx_convert(
        "1.12345678", "1.234567", 2, "half_even"
    )
    assert Decimal(str(hi_body["target_amount"])) == expected_hi
    assert Decimal(str(hi_body["residual_quote"])) == expected_hi_res
    assert hi_body["residual_scale"] == 14

    # Same currency must fail closed with 422
    bad_fx = client.post(
        "/api/v1/ledger/fx/quote",
        json={
            "amount": "10.00",
            "source_currency": "USD",
            "source_scale": 2,
            "quote_currency": "USD",
            "rate": "1.0000",
            "rate_scale": 4,
            "target_scale": 2,
            "rounding_mode": "half_even",
        },
    )
    assert bad_fx.status_code == 422

    # Unbalanced journal must fail closed with 422 before hitting DB
    bad_je = client.post(
        "/api/v1/ledger/journals",
        json={
            "entry_id": "je-unbal-api",
            "environment": "research",
            "idempotency_key": "unbal-api",
            "effective_at": "2026-01-10T12:00:00Z",
            "recorded_at": "2026-01-10T12:00:01Z",
            "description": "Unbalanced",
            "lines": [
                {
                    "account_id": "cash_usd",
                    "account_type": "asset",
                    "side": "debit",
                    "amount": "100.00",
                    "currency": "USD",
                    "scale": 2,
                },
                {
                    "account_id": "contrib_usd",
                    "account_type": "equity",
                    "side": "credit",
                    "amount": "99.99",
                    "currency": "USD",
                    "scale": 2,
                },
            ],
        },
    )
    assert bad_je.status_code == 422


@pytest.mark.skipif(
    "MAXFOLIO_DATABASE_URL" not in os.environ,
    reason="PostgreSQL integration database not configured",
)
def test_db_idempotent_deposit_reversal_rebuild_and_isolation() -> None:
    for env in ("research", "simulated"):
        create_ledger_account(
            LedgerAccountDTO(
                environment=env,
                ledger_account_id="cash_usd",
                account_type="asset",
                currency="USD",
                code="1010",
            )
        )
        create_ledger_account(
            LedgerAccountDTO(
                environment=env,
                ledger_account_id="contrib_usd",
                account_type="equity",
                currency="USD",
                code="3010",
            )
        )

    deposit = PostJournalRequest(
        entry_id="je-int-dep-1",
        environment="research",
        idempotency_key="int-dep-1",
        effective_at="2026-01-10T12:00:00Z",
        recorded_at="2026-01-10T12:00:01Z",
        description="Synthetic deposit",
        lines=[
            JournalLineDTO(
                account_id="cash_usd",
                account_type="asset",
                side="debit",
                amount="1000.00",
                currency="USD",
                scale=2,
            ),
            JournalLineDTO(
                account_id="contrib_usd",
                account_type="equity",
                side="credit",
                amount="1000.00",
                currency="USD",
                scale=2,
            ),
        ],
        quantities=[
            QuantityMovementDTO(
                account_id="cash_usd",
                instrument_id="SYNTH_CASH_UNIT",
                quantity="1000.0000",
                scale=4,
            )
        ],
    )
    first = post_journal_entry(deposit)
    assert not first.deduplicated

    # Repeated deposit changes cash once
    second = post_journal_entry(deposit)
    assert second.deduplicated
    assert second.content_hash == first.content_hash

    # Reusing idempotency_key with conflicting payload raises LedgerConflictError
    conflicting = deposit.model_copy(
        update={
            "entry_id": "je-int-dep-1-conflict",
            "description": "Conflicting deposit description",
        }
    )
    with pytest.raises(LedgerConflictError):
        post_journal_entry(conflicting)

    rebuilt = rebuild_cash_balances("research")
    cash_row = next(r for r in rebuilt if r.ledger_account_id == "cash_usd")
    assert cash_row.net_balance == "1000.00"

    # Simulated environment unaffected
    sim_balances = rebuild_cash_balances("simulated")
    assert sim_balances == []

    # Reversal restores net zero
    rev = reverse_journal_entry(
        "research",
        "je-int-dep-1",
        ReverseJournalRequest(
            reversal_id="je-int-dep-1-rev",
            idempotency_key="int-dep-1-rev",
            effective_at="2026-01-10T13:00:00Z",
            recorded_at="2026-01-10T13:00:01Z",
            description="Reverse deposit error",
        ),
    )
    assert rev.reverses_entry_id == "je-int-dep-1"

    # Double reversal blocked
    with pytest.raises(LedgerConflictError):
        reverse_journal_entry(
            "research",
            "je-int-dep-1",
            ReverseJournalRequest(
                reversal_id="je-int-dep-1-rev-dup",
                idempotency_key="int-dep-1-rev-dup",
                effective_at="2026-01-10T14:00:00Z",
                recorded_at="2026-01-10T14:00:01Z",
                description="Duplicate reversal attempt",
            ),
        )

    after_rev = rebuild_cash_balances("research")
    for row in after_rev:
        assert row.net_balance == "0.00"
