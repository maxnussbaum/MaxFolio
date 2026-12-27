"""Differential Python Decimal oracle (Q671), service, and API tests for M03b."""

from __future__ import annotations

import json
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

import maxfolio_native  # type: ignore[import-not-found]
import pytest
from fastapi.testclient import TestClient
from maxfolio.api import app
from maxfolio.db import (
    PositionEventRecord,
    PositionProjectionRecord,
    ResidualCashBalanceRecord,
    TaxLotRecord,
)
from maxfolio.projections import (
    AppendPositionEventRequest,
    ProjectionConflictError,
    ReplayPolicyDTO,
    append_position_event,
    list_positions,
    list_residual_cash,
    list_tax_lots,
    rebuild_position_projections,
)
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

_ROUND_MAP = {
    "half_even": ROUND_HALF_EVEN,
    "half_up": ROUND_HALF_UP,
    "toward_zero": ROUND_DOWN,
    "floor": ROUND_FLOOR,
    "ceil": ROUND_CEILING,
}


def _q(val: Decimal, scale: int, mode: str = "half_even") -> Decimal:
    quant = Decimal(10) ** (-scale)
    rounded = val.quantize(quant, rounding=_ROUND_MAP[mode])
    return Decimal(0).quantize(quant) if rounded == 0 else rounded


def _fmt(val: Decimal, scale: int) -> str:
    quant = Decimal(10) ** (-scale)
    norm = Decimal(0).quantize(quant) if val == 0 else val.quantize(quant)
    return f"{norm:.{scale}f}"


def _str_field(d: dict[str, object], key: str) -> str:
    val = d[key]
    assert isinstance(val, str)
    return val


def _int_field(d: dict[str, object], key: str) -> int:
    val = d[key]
    assert isinstance(val, int)
    return val


def _dict_field(d: dict[str, object], key: str) -> dict[str, object]:
    val = d[key]
    assert isinstance(val, dict)
    return cast(dict[str, object], val)


def _oracle_alloc_pro_rata(
    total: Decimal, weights: list[Decimal], scale: int, mode: str
) -> list[Decimal]:
    if not weights:
        return []
    total_w = sum(weights, Decimal(0))
    if total_w == 0:
        return [_q(Decimal(0), scale) for _ in weights]
    out: list[Decimal] = []
    running = _q(Decimal(0), scale)
    for idx, w in enumerate(weights):
        if idx == len(weights) - 1:
            out.append(_q(total - running, scale))
        else:
            share = _q((total * w) / total_w, scale, mode)
            max_allowed = total - running
            if share > max_allowed:
                share = max_allowed
            if share < 0:
                share = _q(Decimal(0), scale)
            running += share
            out.append(share)
    return out


class _OracleLot:
    def __init__(
        self,
        lot_id: str,
        account_id: str,
        instrument_id: str,
        currency: str,
        acquired_at: str,
        qty_open: Decimal,
        qty_closed: Decimal,
        basis_rem: Decimal,
        basis_closed: Decimal,
        status: str,
        hold_flag: str,
    ) -> None:
        self.lot_id = lot_id
        self.account_id = account_id
        self.instrument_id = instrument_id
        self.currency = currency
        self.acquired_at = acquired_at
        self.qty_open = qty_open
        self.qty_closed = qty_closed
        self.basis_rem = basis_rem
        self.basis_closed = basis_closed
        self.status = status
        self.hold_flag = hold_flag


class _OraclePos:
    def __init__(self, qty: Decimal, basis: Decimal) -> None:
        self.quantity = qty
        self.total_cost_basis = basis
        self.open_lot_count = 0
        self.closed_lot_count = 0


def oracle_replay_positions(
    events: list[dict[str, object]], policy: dict[str, object]
) -> tuple[
    dict[tuple[str, str], dict[str, object]],
    dict[tuple[str, str], str],
    int,
]:
    """Independent pure-Python decimal.Decimal reference oracle for M03b (Q671)."""
    ms = _int_field(policy, "money_scale")
    qs = _int_field(policy, "quantity_scale")
    mode = _str_field(policy, "rounding_mode")

    ordered = sorted(
        events,
        key=lambda e: (
            _str_field(e, "effective_at"),
            _str_field(e, "recorded_at"),
            _int_field(e, "sequence_no"),
            _str_field(e, "event_id"),
        ),
    )

    lots: dict[str, _OracleLot] = {}
    residual_cash: dict[tuple[str, str], Decimal] = {}
    realized_count = 0

    def _add_cash(acct: str, ccy: str, delta: Decimal) -> None:
        key = (acct, ccy)
        residual_cash[key] = _q(residual_cash.get(key, Decimal(0)) + delta, ms)

    def _select(
        acct: str,
        inst: str,
        req_qty: Decimal,
        method: str,
        spec: list[list[str]],
        reject_held: bool,
    ) -> list[tuple[str, Decimal]]:
        if method == "specific_id":
            out: list[tuple[str, Decimal]] = []
            for lot_id, q_str in spec:
                lot = lots[lot_id]
                if reject_held and lot.hold_flag != "none":
                    raise ValueError(f"lot {lot_id} held")
                out.append((lot_id, _q(Decimal(q_str), qs)))
            return out
        open_lots = [
            lot
            for lot in lots.values()
            if lot.status == "open"
            and lot.account_id == acct
            and lot.instrument_id == inst
            and lot.qty_open > 0
        ]
        if method == "fifo":
            open_lots.sort(key=lambda x: (x.acquired_at, x.lot_id))
        elif method == "lifo":
            open_lots.sort(key=lambda x: (x.acquired_at, x.lot_id), reverse=True)
        elif method == "hifo":
            open_lots.sort(
                key=lambda x: (
                    -(x.basis_rem / x.qty_open),
                    x.acquired_at,
                    x.lot_id,
                )
            )
        rem = req_qty
        selected: list[tuple[str, Decimal]] = []
        for lot in open_lots:
            if rem == 0:
                break
            if reject_held and lot.hold_flag != "none":
                raise ValueError(f"lot {lot.lot_id} held")
            take = min(lot.qty_open, rem)
            selected.append((lot.lot_id, take))
            rem = _q(rem - take, qs)
        if rem != 0:
            raise ValueError("insufficient position")
        return selected

    for ev in ordered:
        acct = _str_field(ev, "account_id")
        inst = _str_field(ev, "instrument_id")
        ccy = _str_field(ev, "currency")
        eff = _str_field(ev, "effective_at")
        p = _dict_field(ev, "payload")
        kind = _str_field(p, "kind")

        if kind == "buy_fill":
            fees = _q(Decimal(_str_field(p, "fees")), ms)
            if fees != 0:
                _add_cash(acct, ccy, -fees)
            raw_basis = p.get("total_cost_basis")
            if raw_basis is None:
                basis = _q(Decimal(0), ms)
                hold = "unknown_basis"
            else:
                assert isinstance(raw_basis, str)
                basis = _q(Decimal(raw_basis), ms)
                hold = _str_field(p, "hold_flag")
            raw_origin = p.get("tax_term_origin")
            acquired = raw_origin if isinstance(raw_origin, str) else eff
            lid = _str_field(p, "lot_id")
            lots[lid] = _OracleLot(
                lot_id=lid,
                account_id=acct,
                instrument_id=inst,
                currency=ccy,
                acquired_at=acquired,
                qty_open=_q(Decimal(_str_field(p, "quantity")), qs),
                qty_closed=_q(Decimal(0), qs),
                basis_rem=basis,
                basis_closed=_q(Decimal(0), ms),
                status="open",
                hold_flag=hold,
            )
        elif kind == "sell_fill":
            qty = _q(Decimal(_str_field(p, "quantity")), qs)
            proceeds = _q(Decimal(_str_field(p, "proceeds")), ms)
            fees = _q(Decimal(_str_field(p, "fees")), ms)
            raw_spec = cast(list[list[str]], p.get("specific_lot_ids", []))
            sel = _select(acct, inst, qty, _str_field(p, "method"), raw_spec, True)
            _add_cash(acct, ccy, proceeds - fees)
            for lot_id, take in sel:
                lot = lots[lot_id]
                if take == lot.qty_open:
                    b_rem = lot.basis_rem
                else:
                    b_rem = _q((lot.basis_rem * take) / lot.qty_open, ms, mode)
                    if b_rem > lot.basis_rem:
                        b_rem = lot.basis_rem
                lot.qty_open = _q(lot.qty_open - take, qs)
                lot.qty_closed = _q(lot.qty_closed + take, qs)
                lot.basis_rem = _q(lot.basis_rem - b_rem, ms)
                lot.basis_closed = _q(lot.basis_closed + b_rem, ms)
                if lot.qty_open == 0:
                    lot.status = "closed"
                realized_count += 1
        elif kind == "split":
            num = Decimal(_int_field(p, "numerator"))
            den = Decimal(_int_field(p, "denominator"))
            fmode = _str_field(p, "fractional_share_policy")
            cil = _q(Decimal(_str_field(p, "cash_in_lieu")), ms)
            for lot in lots.values():
                if (
                    lot.status == "open"
                    and lot.account_id == acct
                    and lot.instrument_id == inst
                ):
                    lot.qty_open = _q((lot.qty_open * num) / den, qs, fmode)
            if cil != 0:
                _add_cash(acct, ccy, cil)
        elif kind == "distribution":
            net = _q(
                Decimal(_str_field(p, "gross_amount"))
                - Decimal(_str_field(p, "withholding")),
                ms,
            )
            dk = _str_field(p, "distribution_kind")
            if dk == "cash_dividend":
                _add_cash(acct, ccy, net)
            elif dk == "return_of_capital":
                _add_cash(acct, ccy, net)
                open_ids = sorted(
                    lid
                    for lid, lot in lots.items()
                    if lot.status == "open"
                    and lot.account_id == acct
                    and lot.instrument_id == inst
                )
                if open_ids and net != 0:
                    weights = [lots[lid].qty_open for lid in open_ids]
                    alloc = _oracle_alloc_pro_rata(net, weights, ms, mode)
                    for lid, roc in zip(open_ids, alloc, strict=True):
                        lot = lots[lid]
                        red = min(roc, lot.basis_rem)
                        excess = _q(roc - red, ms)
                        lot.basis_rem = _q(lot.basis_rem - red, ms)
                        if excess != 0:
                            realized_count += 1
            elif dk == "reinvested_distribution":
                lid = _str_field(p, "reinvested_lot_id")
                lots[lid] = _OracleLot(
                    lot_id=lid,
                    account_id=acct,
                    instrument_id=inst,
                    currency=ccy,
                    acquired_at=eff,
                    qty_open=_q(Decimal(_str_field(p, "reinvested_quantity")), qs),
                    qty_closed=_q(Decimal(0), qs),
                    basis_rem=net,
                    basis_closed=_q(Decimal(0), ms),
                    status="open",
                    hold_flag="none",
                )
        elif kind == "transfer_out":
            qty = _q(Decimal(_str_field(p, "quantity")), qs)
            raw_spec = cast(list[list[str]], p.get("specific_lot_ids", []))
            sel = _select(acct, inst, qty, _str_field(p, "method"), raw_spec, False)
            for lot_id, take in sel:
                lot = lots[lot_id]
                b_rem = (
                    lot.basis_rem
                    if take == lot.qty_open
                    else _q((lot.basis_rem * take) / lot.qty_open, ms, mode)
                )
                lot.qty_open = _q(lot.qty_open - take, qs)
                lot.qty_closed = _q(lot.qty_closed + take, qs)
                lot.basis_rem = _q(lot.basis_rem - b_rem, ms)
                lot.basis_closed = _q(lot.basis_closed + b_rem, ms)
                if lot.qty_open == 0:
                    lot.status = "closed"
        elif kind == "transfer_in":
            raw_lots = cast(list[dict[str, object]], p["transferred_lots"])
            for tl in raw_lots:
                lid = _str_field(tl, "lot_id")
                lots[lid] = _OracleLot(
                    lot_id=lid,
                    account_id=acct,
                    instrument_id=inst,
                    currency=ccy,
                    acquired_at=_str_field(tl, "acquired_at"),
                    qty_open=_q(Decimal(_str_field(tl, "quantity")), qs),
                    qty_closed=_q(Decimal(0), qs),
                    basis_rem=_q(Decimal(_str_field(tl, "cost_basis")), ms),
                    basis_closed=_q(Decimal(0), ms),
                    status="open",
                    hold_flag=_str_field(tl, "hold_flag"),
                )
        elif kind == "set_lot_hold":
            lots[_str_field(p, "lot_id")].hold_flag = _str_field(p, "hold_flag")

    pos_map: dict[tuple[str, str], _OraclePos] = {}
    for lot in lots.values():
        key = (lot.account_id, lot.instrument_id)
        if key not in pos_map:
            pos_map[key] = _OraclePos(_q(Decimal(0), qs), _q(Decimal(0), ms))
        pos = pos_map[key]
        if lot.status == "open":
            pos.quantity = _q(pos.quantity + lot.qty_open, qs)
            pos.total_cost_basis = _q(pos.total_cost_basis + lot.basis_rem, ms)
            pos.open_lot_count += 1
        else:
            pos.closed_lot_count += 1

    return (
        {
            k: {
                "quantity": _fmt(v.quantity, qs),
                "total_cost_basis": _fmt(v.total_cost_basis, ms),
                "open_lot_count": v.open_lot_count,
                "closed_lot_count": v.closed_lot_count,
            }
            for k, v in pos_map.items()
        },
        {k: _fmt(v, ms) for k, v in residual_cash.items()},
        realized_count,
    )


def _default_policy() -> dict[str, object]:
    return {
        "policy_version": "1",
        "rounding_mode": "half_even",
        "money_scale": 2,
        "quantity_scale": 6,
        "default_lot_method": "fifo",
    }


def _buy(
    event_id: str,
    seq: int,
    ts: str,
    acct: str,
    inst: str,
    lot_id: str,
    qty: str,
    basis: str | None,
    fees: str = "0.00",
) -> dict[str, object]:
    return {
        "event_id": event_id,
        "environment": "research",
        "sequence_no": seq,
        "effective_at": ts,
        "settlement_at": None,
        "recorded_at": ts,
        "linked_journal_entry_id": None,
        "account_id": acct,
        "instrument_id": inst,
        "currency": "USD",
        "payload": {
            "kind": "buy_fill",
            "lot_id": lot_id,
            "quantity": qty,
            "quantity_scale": 6,
            "total_cost_basis": basis,
            "money_scale": 2,
            "currency": "USD",
            "fees": fees,
            "tax_term_origin": None,
            "hold_flag": "none",
        },
    }


def _extract_native_views(
    native_res: dict[str, object],
) -> tuple[
    dict[tuple[str, str], dict[str, object]],
    dict[tuple[str, str], str],
    int,
]:
    positions = cast(list[dict[str, object]], native_res["positions"])
    cash_rows = cast(list[dict[str, object]], native_res["residual_cash"])
    realized = cast(list[dict[str, object]], native_res["realized_events"])
    return (
        {
            (_str_field(p, "account_id"), _str_field(p, "instrument_id")): {
                "quantity": _str_field(p, "quantity"),
                "total_cost_basis": _str_field(p, "total_cost_basis"),
                "open_lot_count": _int_field(p, "open_lot_count"),
                "closed_lot_count": _int_field(p, "closed_lot_count"),
            }
            for p in positions
        },
        {
            (_str_field(r, "account_id"), _str_field(r, "currency")): _str_field(
                r, "balance"
            )
            for r in cash_rows
        },
        len(realized),
    )


def test_differential_oracle_full_lifecycle() -> None:
    policy = _default_policy()
    events: list[dict[str, object]] = [
        _buy(
            "e1",
            1,
            "2026-01-01T10:00:00Z",
            "acct-a",
            "ETF-X",
            "lot-1",
            "10.000000",
            "1000.00",
            "1.25",
        ),
        _buy(
            "e2",
            2,
            "2026-01-03T10:00:00Z",
            "acct-a",
            "ETF-X",
            "lot-2",
            "5.000000",
            "750.00",
            "0.75",
        ),
        {
            "event_id": "e3",
            "environment": "research",
            "sequence_no": 3,
            "effective_at": "2026-01-10T10:00:00Z",
            "settlement_at": "2026-01-12T10:00:00Z",
            "recorded_at": "2026-01-10T10:00:00Z",
            "linked_journal_entry_id": None,
            "account_id": "acct-a",
            "instrument_id": "ETF-X",
            "currency": "USD",
            "payload": {
                "kind": "sell_fill",
                "quantity": "11.000000",
                "quantity_scale": 6,
                "proceeds": "1400.00",
                "fees": "2.00",
                "money_scale": 2,
                "currency": "USD",
                "method": "fifo",
                "specific_lot_ids": [],
            },
        },
        {
            "event_id": "e4",
            "environment": "research",
            "sequence_no": 4,
            "effective_at": "2026-02-01T10:00:00Z",
            "settlement_at": None,
            "recorded_at": "2026-02-01T10:00:00Z",
            "linked_journal_entry_id": None,
            "account_id": "acct-a",
            "instrument_id": "ETF-X",
            "currency": "USD",
            "payload": {
                "kind": "split",
                "numerator": 3,
                "denominator": 2,
                "cash_in_lieu": "5.11",
                "money_scale": 2,
                "currency": "USD",
                "fractional_share_policy": "half_even",
            },
        },
        {
            "event_id": "e5",
            "environment": "research",
            "sequence_no": 5,
            "effective_at": "2026-03-01T10:00:00Z",
            "settlement_at": None,
            "recorded_at": "2026-03-01T10:00:00Z",
            "linked_journal_entry_id": None,
            "account_id": "acct-a",
            "instrument_id": "ETF-X",
            "currency": "USD",
            "payload": {
                "kind": "distribution",
                "distribution_kind": "return_of_capital",
                "gross_amount": "100.00",
                "withholding": "0.00",
                "money_scale": 2,
                "currency": "USD",
                "reinvested_lot_id": None,
                "reinvested_quantity": None,
                "reinvested_quantity_scale": None,
            },
        },
        {
            "event_id": "e6",
            "environment": "research",
            "sequence_no": 6,
            "effective_at": "2026-04-01T10:00:00Z",
            "settlement_at": None,
            "recorded_at": "2026-04-01T10:00:00Z",
            "linked_journal_entry_id": None,
            "account_id": "acct-a",
            "instrument_id": "ETF-X",
            "currency": "USD",
            "payload": {
                "kind": "distribution",
                "distribution_kind": "reinvested_distribution",
                "gross_amount": "40.00",
                "withholding": "4.00",
                "money_scale": 2,
                "currency": "USD",
                "reinvested_lot_id": "lot-drip",
                "reinvested_quantity": "1.500000",
                "reinvested_quantity_scale": 6,
            },
        },
    ]

    native_json: str = maxfolio_native.replay_positions_json(
        json.dumps(events), json.dumps(policy)
    )
    assert maxfolio_native.verify_replay_conservation_json(native_json) is True
    native_res = cast(dict[str, object], json.loads(native_json))
    assert _extract_native_views(native_res) == oracle_replay_positions(events, policy)


def test_differential_oracle_seeded_random_sequences() -> None:
    rng = random.Random(20260302)
    policy = _default_policy()
    for trial in range(15):
        events: list[dict[str, object]] = []
        seq = 1
        held_qty = Decimal(0)
        for day in range(1, 9):
            ts = f"2026-01-{day:02d}T12:00:00Z"
            if seq == 1 or rng.random() < 0.65:
                q = Decimal(rng.randint(1, 20))
                b = Decimal(rng.randint(100, 50000)) / Decimal(100)
                events.append(
                    _buy(
                        f"t{trial}-e{seq}",
                        seq,
                        ts,
                        "acct-r",
                        "ETF-R",
                        f"t{trial}-lot{seq}",
                        _fmt(q, 6),
                        _fmt(b, 2),
                    )
                )
                held_qty += q
            elif held_qty >= 1:
                sell_q = Decimal(rng.randint(1, int(held_qty)))
                method = rng.choice(["fifo", "lifo", "hifo"])
                events.append(
                    {
                        "event_id": f"t{trial}-e{seq}",
                        "environment": "research",
                        "sequence_no": seq,
                        "effective_at": ts,
                        "settlement_at": None,
                        "recorded_at": ts,
                        "linked_journal_entry_id": None,
                        "account_id": "acct-r",
                        "instrument_id": "ETF-R",
                        "currency": "USD",
                        "payload": {
                            "kind": "sell_fill",
                            "quantity": _fmt(sell_q, 6),
                            "quantity_scale": 6,
                            "proceeds": _fmt(sell_q * Decimal("50.00"), 2),
                            "fees": "0.50",
                            "money_scale": 2,
                            "currency": "USD",
                            "method": method,
                            "specific_lot_ids": [],
                        },
                    }
                )
                held_qty -= sell_q
            seq += 1

        native_json: str = maxfolio_native.replay_positions_json(
            json.dumps(events), json.dumps(policy)
        )
        assert maxfolio_native.verify_replay_conservation_json(native_json) is True
        native_res = cast(dict[str, object], json.loads(native_json))
        n_pos, n_cash, _ = _extract_native_views(native_res)
        o_pos, o_cash, _ = oracle_replay_positions(events, policy)
        assert n_pos == o_pos
        assert n_cash == o_cash


class _FakeResult:
    def __init__(self, rows: list[object]) -> None:
        self._rows = rows

    def scalars(self) -> _FakeResult:
        return self

    def all(self) -> list[object]:
        return list(self._rows)

    def first(self) -> object | None:
        return self._rows[0] if self._rows else None


class _FakeNestedTx:
    def __enter__(self) -> _FakeNestedTx:
        return self

    def __exit__(self, *args: object) -> None:
        return None


class _FakeSession:
    def __init__(self) -> None:
        self.events: list[PositionEventRecord] = []
        self.positions: list[PositionProjectionRecord] = []
        self.lots: list[TaxLotRecord] = []
        self.cash: list[ResidualCashBalanceRecord] = []

    def begin_nested(self) -> _FakeNestedTx:
        return _FakeNestedTx()

    def flush(self) -> None:
        return None

    def rollback(self) -> None:
        return None

    def add(self, obj: object) -> None:
        if isinstance(obj, PositionEventRecord):
            self.events.append(obj)
        elif isinstance(obj, PositionProjectionRecord):
            self.positions.append(obj)
        elif isinstance(obj, TaxLotRecord):
            self.lots.append(obj)
        elif isinstance(obj, ResidualCashBalanceRecord):
            self.cash.append(obj)

    def execute(self, stmt: object, _params: object = None) -> _FakeResult:
        stmt_text = str(stmt)
        if stmt_text.startswith("DELETE FROM position_projections"):
            self.positions.clear()
            return _FakeResult([])
        if stmt_text.startswith("DELETE FROM tax_lots"):
            self.lots.clear()
            return _FakeResult([])
        if stmt_text.startswith("DELETE FROM residual_cash_balances"):
            self.cash.clear()
            return _FakeResult([])
        if "FROM position_events" in stmt_text and isinstance(stmt, Select):
            params = stmt.compile().params
            env = params.get("environment_1")
            idem = params.get("idempotency_key_1")
            rows = [
                r
                for r in self.events
                if (env is None or r.environment == env)
                and (idem is None or r.idempotency_key == idem)
            ]
            rows.sort(
                key=lambda r: (r.effective_at, r.recorded_at, r.sequence_no, r.event_id)
            )
            return _FakeResult(list(rows))
        if "FROM position_projections" in stmt_text:
            return _FakeResult(list(self.positions))
        if "FROM tax_lots" in stmt_text:
            return _FakeResult(list(self.lots))
        if "FROM residual_cash_balances" in stmt_text:
            return _FakeResult(list(self.cash))
        return _FakeResult([])


def test_projection_service_idempotency_and_rebuild() -> None:
    session = cast(Session, cast(object, _FakeSession()))
    req = AppendPositionEventRequest(
        event_id="svc-e1",
        environment="research",
        idempotency_key="idem-1",
        sequence_no=1,
        effective_at="2026-01-01T10:00:00Z",
        recorded_at="2026-01-01T10:00:00Z",
        account_id="acct-s",
        instrument_id="ETF-S",
        currency="USD",
        payload={
            "kind": "buy_fill",
            "lot_id": "svc-lot-1",
            "quantity": "10.000000",
            "quantity_scale": 6,
            "total_cost_basis": "1000.00",
            "money_scale": 2,
            "currency": "USD",
            "fees": "1.00",
            "tax_term_origin": None,
            "hold_flag": "none",
        },
        policy=ReplayPolicyDTO(),
    )
    r1 = append_position_event(req, session=session)
    r2 = append_position_event(req, session=session)
    assert r1.content_hash == r2.content_hash
    assert r1.replay_hash == r2.replay_hash

    bad_req = req.model_copy(update={"event_id": "svc-e2"})
    with pytest.raises(ProjectionConflictError):
        append_position_event(bad_req, session=session)

    rebuilt = rebuild_position_projections("research", session=session)
    assert rebuilt.conservation_verified is True
    assert rebuilt.replay_hash == r1.replay_hash
    assert len(list_positions("research", session=session)) == 1
    assert len(list_tax_lots("research", session=session)) == 1
    assert len(list_residual_cash("research", session=session)) == 1


def test_projection_api_routes_registered() -> None:
    client = TestClient(app)
    schema = cast(dict[str, object], client.get("/openapi.json").json())
    paths = set(cast(dict[str, object], schema["paths"]).keys())
    assert {
        "/api/v1/ledger/events",
        "/api/v1/ledger/positions/{environment}",
        "/api/v1/ledger/lots/{environment}",
        "/api/v1/ledger/residual-cash/{environment}",
        "/api/v1/ledger/projections/{environment}/rebuild",
    }.issubset(paths)
