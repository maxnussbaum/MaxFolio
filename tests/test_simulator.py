"""Tests for M06a local brokerage simulator, differential Python Decimal oracle, restart reconciliation, and API."""

from __future__ import annotations

import json
from collections.abc import Iterator
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol, cast

import maxfolio.api as api_mod
import maxfolio_native
import pytest
from fastapi.testclient import TestClient
from maxfolio.db import Base
from maxfolio.simulator import (
    SimAccountCreateDTO,
    SimCancelInputDTO,
    SimFillInputDTO,
    SimOrderSubmitDTO,
    SimReconcileInputDTO,
    SimulatorConflictError,
    SimulatorError,
    apply_sim_fill,
    cancel_sim_order_remainder,
    ensure_sim_account,
    flush_sim_pending_fills,
    get_sim_account,
    list_sim_events,
    list_sim_orders,
    reconcile_sim_after_interruption,
    submit_sim_order,
)
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


class _SqliteCursor(Protocol):
    def execute(self, sql: str) -> object: ...
    def close(self) -> None: ...


class _SqliteConn(Protocol):
    def cursor(self) -> _SqliteCursor: ...


def _make_sqlite_engine() -> Engine:
    eng = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(eng, "connect")
    def _set_fk(dbapi_conn: object, _record: object) -> None:
        conn = cast(_SqliteConn, dbapi_conn)
        cursor = conn.cursor()
        _ = cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(eng)
    return eng


@pytest.fixture()
def sim_engine() -> Iterator[Engine]:
    eng = _make_sqlite_engine()
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture()
def sim_session(sim_engine: Engine) -> Iterator[Session]:
    factory = sessionmaker(bind=sim_engine, future=True)
    with factory() as session:
        yield session


def _oracle_estimate_cost(
    *,
    qty: Decimal,
    quote_price: Decimal,
    adv_qty: Decimal,
    half_spread_bps: int,
    impact_bps_per_pct_adv: int,
    fixed_fee: Decimal,
    side: str,
) -> dict[str, Decimal]:
    q6 = Decimal("0.000001")
    bps_div = Decimal("10000")
    notional = qty * quote_price
    spread = (notional * (Decimal(half_spread_bps) / bps_div)).quantize(
        q6, rounding=ROUND_HALF_UP
    )
    pct_adv = (qty / adv_qty) * Decimal("100")
    impact_rate = (pct_adv * Decimal(impact_bps_per_pct_adv)) / bps_div
    impact = (notional * impact_rate).quantize(q6, rounding=ROUND_HALF_UP)
    total = spread + impact + fixed_fee
    per_share = (spread + impact) / qty
    fill_price = (
        (quote_price + per_share) if side == "buy" else (quote_price - per_share)
    ).quantize(q6, rounding=ROUND_HALF_UP)
    return {
        "expected_notional": notional,
        "spread_cost": spread,
        "impact_cost": impact,
        "fee_cost": fixed_fee,
        "total_cost": total,
        "expected_fill_price": fill_price,
    }


def test_differential_decimal_oracle_cost_estimation() -> None:
    cfg: dict[str, object] = {
        "model_version": "cost_v1",
        "half_spread_bps": 2,
        "impact_bps_per_pct_adv": 10,
        "fixed_fee": "0.50",
    }
    cases = [
        ("buy", "10", "250.00", "10000"),
        ("sell", "125.5", "101.25", "50000"),
        ("buy", "1000", "50.00", "25000"),
    ]
    for side, qty_s, price_s, adv_s in cases:
        order: dict[str, object] = {
            "client_order_id": f"ora-{side}-{qty_s}",
            "environment": "simulated",
            "account_id": "acct-ora",
            "sleeve_id": "sleeve-1",
            "decision_id": "dec-1",
            "instrument_id": "inst-vti",
            "symbol": "VTI",
            "instrument_class": "etf",
            "side": side,
            "order_type": "market",
            "quantity": qty_s,
            "limit_price": None,
            "currency": "USD",
            "time_in_force": "day",
            "expected_price": price_s,
            "max_slippage_bps": 50,
            "depends_on": [],
            "submitted_at": "2026-01-15T15:00:00Z",
        }
        rust_raw = maxfolio_native.sim_estimate_order_cost_json(
            json.dumps(order), price_s, adv_s, json.dumps(cfg)
        )
        rust_pred = cast(dict[str, str], json.loads(rust_raw))
        py_pred = _oracle_estimate_cost(
            qty=Decimal(qty_s),
            quote_price=Decimal(price_s),
            adv_qty=Decimal(adv_s),
            half_spread_bps=2,
            impact_bps_per_pct_adv=10,
            fixed_fee=Decimal("0.50"),
            side=side,
        )
        assert Decimal(rust_pred["expected_notional"]) == py_pred["expected_notional"]
        assert Decimal(rust_pred["spread_cost"]) == py_pred["spread_cost"]
        assert Decimal(rust_pred["impact_cost"]) == py_pred["impact_cost"]
        assert Decimal(rust_pred["fee_cost"]) == py_pred["fee_cost"]
        assert Decimal(rust_pred["total_cost"]) == py_pred["total_cost"]
        assert (
            Decimal(rust_pred["expected_fill_price"]) == py_pred["expected_fill_price"]
        )


def test_acceptance_submit_partial_fill_cancel_restart_reconcile(
    sim_engine: Engine,
) -> None:
    factory = sessionmaker(bind=sim_engine, future=True)

    # Session 1: initialize account, submit limit order, partial fill, cancel remainder
    with factory() as s1:
        ensure_sim_account(
            s1,
            SimAccountCreateDTO(
                account_id="acct-sim-1",
                currency="USD",
                initial_cash="10000.00",
                seed=42,
            ),
        )
        order = submit_sim_order(
            s1,
            SimOrderSubmitDTO(
                account_id="acct-sim-1",
                client_order_id="cli-1",
                instrument_id="inst-vti",
                symbol="VTI",
                side="buy",
                order_type="limit",
                quantity="10",
                limit_price="101.00",
                expected_price="100.00",
                submitted_at="2026-01-15T15:00:00Z",
            ),
        )
        assert order.status == "accepted"

        fill = apply_sim_fill(
            s1,
            order.order_id,
            SimFillInputDTO(
                quantity="4",
                price="100.50",
                fee="0.50",
                fill_id="fill-1",
                executed_at="2026-01-15T15:01:00Z",
            ),
        )
        assert fill.applied is True

        # Duplicate fill replay is idempotent no-op
        dup = apply_sim_fill(
            s1,
            order.order_id,
            SimFillInputDTO(
                quantity="4",
                price="100.50",
                fee="0.50",
                fill_id="fill-1",
                executed_at="2026-01-15T15:01:00Z",
            ),
        )
        assert dup.applied is False

        cxl = cancel_sim_order_remainder(
            s1,
            order.order_id,
            SimCancelInputDTO(
                cancel_id="cxl-1",
                canceled_at="2026-01-15T15:02:00Z",
            ),
        )
        assert cxl.status == "canceled"
        assert cxl.confirmed_filled_qty == "4"
        assert cxl.canceled_remainder_qty == "6"
        s1.commit()

    # Session 2 (simulating process restart): reconcile from durable state
    with factory() as s2:
        rec = reconcile_sim_after_interruption(
            s2,
            SimReconcileInputDTO(
                account_id="acct-sim-1",
                as_of="2026-01-15T15:05:00Z",
            ),
        )
        assert Decimal(rec.cash_balance) == Decimal("9597.50")
        assert Decimal(rec.positions["inst-vti"]) == Decimal("4")
        assert rec.trade_count == 1
        orders = list_sim_orders(s2, account_id="acct-sim-1")
        assert len(orders) == 1
        assert orders[0].status == "canceled"
        assert orders[0].filled_qty == "4"
        assert orders[0].remaining_qty == "6"
        events = list_sim_events(s2, account_id="acct-sim-1")
        assert any(e.event_type == "reconciled_after_interruption" for e in events)


def test_crash_after_accept_blocks_blind_retry_and_rejects_live_env(
    sim_session: Session,
) -> None:
    ensure_sim_account(
        sim_session,
        SimAccountCreateDTO(account_id="acct-crash", initial_cash="5000.00", seed=7),
    )
    with pytest.raises(SimulatorError, match="simulated"):
        submit_sim_order(
            sim_session,
            SimOrderSubmitDTO(
                account_id="acct-crash",
                client_order_id="cli-live",
                instrument_id="inst-vti",
                symbol="VTI",
                side="buy",
                order_type="market",
                quantity="1",
                expected_price="100.00",
                environment="live",
            ),
        )

    order = submit_sim_order(
        sim_session,
        SimOrderSubmitDTO(
            account_id="acct-crash",
            client_order_id="cli-crash",
            instrument_id="inst-vti",
            symbol="VTI",
            side="buy",
            order_type="market",
            quantity="5",
            expected_price="100.00",
            fault_mode="crash_after_accept",
        ),
    )
    assert order.status == "submitted_unknown"
    assert order.submission_unknown is True

    with pytest.raises(SimulatorConflictError, match="submitted_unknown"):
        submit_sim_order(
            sim_session,
            SimOrderSubmitDTO(
                account_id="acct-crash",
                client_order_id="cli-crash",
                instrument_id="inst-vti",
                symbol="VTI",
                side="buy",
                order_type="market",
                quantity="5",
                expected_price="100.00",
            ),
        )

    rec = reconcile_sim_after_interruption(
        sim_session, SimReconcileInputDTO(account_id="acct-crash")
    )
    assert order.order_id in rec.reconciled_order_ids
    orders = list_sim_orders(sim_session, account_id="acct-crash")
    assert orders[0].submission_unknown is False
    assert orders[0].status == "accepted"


def test_simulator_http_api_lifecycle(
    sim_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(api_mod, "engine", lambda: sim_engine)
    client = TestClient(api_mod.app)

    tpl_res = client.get("/api/v1/simulator/templates")
    assert tpl_res.status_code == 200
    templates = cast(list[dict[str, object]], tpl_res.json())
    assert any(t["provider_id"] == "local_sim_v1" for t in templates)

    acct_res = client.post(
        "/api/v1/simulator/accounts",
        json={"account_id": "acct-http", "initial_cash": "5000.00", "seed": 1},
    )
    assert acct_res.status_code == 200

    ord_res = client.post(
        "/api/v1/simulator/orders",
        json={
            "account_id": "acct-http",
            "client_order_id": "http-ord-1",
            "instrument_id": "inst-vti",
            "symbol": "VTI",
            "side": "buy",
            "order_type": "market",
            "quantity": "10",
            "expected_price": "100.00",
        },
    )
    assert ord_res.status_code == 200
    ord_body = cast(dict[str, object], ord_res.json())
    order_id = str(ord_body["order_id"])

    fill_res = client.post(
        f"/api/v1/simulator/orders/{order_id}/fill",
        json={"quantity": "3", "price": "100.00", "fee": "0.50"},
    )
    assert fill_res.status_code == 200
    fill_body = cast(dict[str, object], fill_res.json())
    assert fill_body["applied"] is True

    cxl_res = client.post(
        f"/api/v1/simulator/orders/{order_id}/cancel",
        json={},
    )
    assert cxl_res.status_code == 200
    cxl_body = cast(dict[str, object], cxl_res.json())
    assert cxl_body["canceled_remainder_qty"] == "7"

    rec_res = client.post(
        "/api/v1/simulator/reconcile",
        json={"account_id": "acct-http"},
    )
    assert rec_res.status_code == 200
    rec_body = cast(dict[str, object], rec_res.json())
    assert Decimal(str(rec_body["cash_balance"])) == Decimal("4699.50")

    ev_res = client.get("/api/v1/simulator/events", params={"account_id": "acct-http"})
    assert ev_res.status_code == 200
    ev_body = cast(list[dict[str, object]], ev_res.json())
    assert len(ev_body) >= 4


def test_multi_account_isolation_reset_guard_and_idempotent_cancel(
    sim_session: Session,
) -> None:
    ensure_sim_account(
        sim_session, SimAccountCreateDTO(account_id="acct-1", initial_cash="5000.00")
    )
    ensure_sim_account(
        sim_session, SimAccountCreateDTO(account_id="acct-2", initial_cash="5000.00")
    )
    o1 = submit_sim_order(
        sim_session,
        SimOrderSubmitDTO(
            account_id="acct-1",
            client_order_id="c-1",
            instrument_id="inst-vti",
            symbol="VTI",
            side="buy",
            order_type="market",
            quantity="2",
            expected_price="100.00",
        ),
    )
    o2 = submit_sim_order(
        sim_session,
        SimOrderSubmitDTO(
            account_id="acct-2",
            client_order_id="c-2",
            instrument_id="inst-vti",
            symbol="VTI",
            side="buy",
            order_type="market",
            quantity="2",
            expected_price="100.00",
        ),
    )
    assert o1.order_id != o2.order_id

    # Cross-account duplicate client_order_id raises SimulatorConflictError (409, not 503)
    with pytest.raises(SimulatorConflictError, match="duplicate client_order_id"):
        submit_sim_order(
            sim_session,
            SimOrderSubmitDTO(
                account_id="acct-2",
                client_order_id="c-1",
                instrument_id="inst-vti",
                symbol="VTI",
                side="buy",
                order_type="market",
                quantity="1",
                expected_price="100.00",
            ),
        )

    f1 = apply_sim_fill(
        sim_session, o1.order_id, SimFillInputDTO(quantity="1", price="100.00")
    )
    f2 = apply_sim_fill(
        sim_session, o2.order_id, SimFillInputDTO(quantity="1", price="100.00")
    )
    assert f1.fill_id != f2.fill_id

    # Idempotent cancel_id retry succeeds cleanly without IntegrityError
    c1 = cancel_sim_order_remainder(
        sim_session, o1.order_id, SimCancelInputDTO(cancel_id="cxl-idem-1")
    )
    c1_retry = cancel_sim_order_remainder(
        sim_session, o1.order_id, SimCancelInputDTO(cancel_id="cxl-idem-1")
    )
    assert c1.cancel_id == c1_retry.cancel_id
    assert c1.canceled_remainder_qty == c1_retry.canceled_remainder_qty

    # Reusing cancel_id on another order fails closed with SimulatorConflictError
    with pytest.raises(SimulatorConflictError, match="cancel_id"):
        cancel_sim_order_remainder(
            sim_session, o2.order_id, SimCancelInputDTO(cancel_id="cxl-idem-1")
        )

    # reset=True on an account with existing orders fails closed
    with pytest.raises(SimulatorConflictError, match="cannot reset"):
        ensure_sim_account(
            sim_session,
            SimAccountCreateDTO(
                account_id="acct-1", initial_cash="5000.00", reset=True
            ),
        )


def test_m06b_db_reorder_repeat_drop_restart_balances_identical() -> None:
    eng = _make_sqlite_engine()
    Base.metadata.create_all(eng)
    session_factory = sessionmaker(bind=eng, expire_on_commit=False)

    # 1. Clean baseline account: normal submit, in-order fills, cancel remainder.
    with session_factory() as s, s.begin():
        ensure_sim_account(
            s,
            SimAccountCreateDTO(
                account_id="acct-clean", initial_cash="10000.00", seed=42
            ),
        )
        clean_ord = submit_sim_order(
            s,
            SimOrderSubmitDTO(
                account_id="acct-clean",
                client_order_id="m06b-ord-1",
                instrument_id="inst-vti",
                symbol="VTI",
                side="buy",
                order_type="market",
                quantity="10",
                expected_price="100.00",
            ),
        )
        apply_sim_fill(
            s,
            clean_ord.order_id,
            SimFillInputDTO(
                fill_id="m06b-f1",
                quantity="3",
                price="100.00",
                fee="0.50",
                executed_at="2026-01-15T15:01:00Z",
            ),
        )
        apply_sim_fill(
            s,
            clean_ord.order_id,
            SimFillInputDTO(
                fill_id="m06b-f2",
                quantity="4",
                price="100.50",
                fee="0.50",
                executed_at="2026-01-15T15:02:00Z",
            ),
        )
        cancel_sim_order_remainder(
            s,
            clean_ord.order_id,
            SimCancelInputDTO(
                cancel_id="m06b-cxl-1", canceled_at="2026-01-15T15:03:00Z"
            ),
        )
        clean_acct = get_sim_account(s, "acct-clean")
        clean_orders = list_sim_orders(s, "acct-clean")

    # 2. Faulty account: crash_after_accept -> fresh session restart -> blocked retry ->
    #    reconcile -> reordered + duplicate fills -> cancel remainder.
    with session_factory() as s, s.begin():
        ensure_sim_account(
            s,
            SimAccountCreateDTO(
                account_id="acct-faulty", initial_cash="10000.00", seed=42
            ),
        )
        faulty_ord = submit_sim_order(
            s,
            SimOrderSubmitDTO(
                account_id="acct-faulty",
                client_order_id="m06b-faulty-ord-1",
                instrument_id="inst-vti",
                symbol="VTI",
                side="buy",
                order_type="market",
                quantity="10",
                expected_price="100.00",
                fault_mode="crash_after_accept",
            ),
        )
        assert faulty_ord.submission_unknown is True
        faulty_oid = faulty_ord.order_id

    # Fresh session simulates immediate process restart after acceptance (Q524).
    with session_factory() as s, s.begin():
        with pytest.raises(SimulatorConflictError, match="submitted_unknown"):
            submit_sim_order(
                s,
                SimOrderSubmitDTO(
                    account_id="acct-faulty",
                    client_order_id="m06b-faulty-ord-1",
                    instrument_id="inst-vti",
                    symbol="VTI",
                    side="buy",
                    order_type="market",
                    quantity="10",
                    expected_price="100.00",
                ),
            )
        reconcile_sim_after_interruption(
            s,
            SimReconcileInputDTO(
                account_id="acct-faulty", as_of="2026-01-15T15:00:30Z"
            ),
        )

        # Deliver f2 BEFORE f1 (reordered) and repeat both (duplicates).
        f2 = apply_sim_fill(
            s,
            faulty_oid,
            SimFillInputDTO(
                fill_id="m06b-faulty-f2",
                quantity="4",
                price="100.50",
                fee="0.50",
                executed_at="2026-01-15T15:02:00Z",
            ),
        )
        assert f2.applied is True
        f2_dup = apply_sim_fill(
            s,
            faulty_oid,
            SimFillInputDTO(
                fill_id="m06b-faulty-f2",
                quantity="4",
                price="100.50",
                fee="0.50",
                executed_at="2026-01-15T15:02:00Z",
            ),
        )
        assert f2_dup.applied is False
        f1 = apply_sim_fill(
            s,
            faulty_oid,
            SimFillInputDTO(
                fill_id="m06b-faulty-f1",
                quantity="3",
                price="100.00",
                fee="0.50",
                executed_at="2026-01-15T15:01:00Z",
            ),
        )
        assert f1.applied is True
        f1_dup = apply_sim_fill(
            s,
            faulty_oid,
            SimFillInputDTO(
                fill_id="m06b-faulty-f1",
                quantity="3",
                price="100.00",
                fee="0.50",
                executed_at="2026-01-15T15:01:00Z",
            ),
        )
        assert f1_dup.applied is False

        cancel_sim_order_remainder(
            s,
            faulty_oid,
            SimCancelInputDTO(
                cancel_id="m06b-faulty-cxl-1", canceled_at="2026-01-15T15:03:00Z"
            ),
        )
        flushed = flush_sim_pending_fills(s, "acct-faulty", reorder=True)
        assert flushed["applied_count"] == 0
        faulty_acct = get_sim_account(s, "acct-faulty")
        faulty_orders = list_sim_orders(s, "acct-faulty")

    assert Decimal(faulty_acct.cash_balance) == Decimal(clean_acct.cash_balance)
    assert faulty_acct.positions == clean_acct.positions
    assert Decimal(faulty_orders[0].filled_qty) == Decimal(clean_orders[0].filled_qty)
    assert Decimal(faulty_orders[0].remaining_qty) == Decimal(
        clean_orders[0].remaining_qty
    )


def test_m06b_dst_http_api_deterministic_and_fail_closed() -> None:
    client = TestClient(api_mod.app)
    payload = {
        "seed": 1337,
        "order_count": 6,
        "max_fills_per_order": 3,
        "initial_cash": "200000.00",
        "drop_submit_bps": 4000,
        "drop_cancel_bps": 3000,
        "duplicate_fill_bps": 4000,
        "delay_fill_bps": 4000,
        "crash_restart_bps": 3500,
        "reorder_fills": True,
        "include_approval_checks": True,
    }
    res1 = client.post("/api/v1/simulator/dst/run", json=payload)
    assert res1.status_code == 200
    body1 = cast(dict[str, object], res1.json())
    assert body1["passed"] is True
    assert body1["seed"] == 1337
    assert body1["baseline_cash"] == body1["faulty_cash"]
    assert body1["baseline_positions"] == body1["faulty_positions"]
    assert body1["baseline_trade_count"] == body1["faulty_trade_count"]

    res2 = client.post("/api/v1/simulator/dst/run", json=payload)
    assert res2.status_code == 200
    assert res2.json() == body1

    # Out-of-range bps fails closed with 422.
    bad = dict(payload)
    bad["drop_submit_bps"] = 20000
    bad_res = client.post("/api/v1/simulator/dst/run", json=bad)
    assert bad_res.status_code == 422


def test_m06b_flush_sim_pending_fills_syncs_order_and_fill_rows(
    sim_session: Session,
) -> None:
    from maxfolio.db import SimBrokerAccountRecord, SimFillRecord

    ensure_sim_account(
        sim_session,
        SimAccountCreateDTO(account_id="acct-flush", initial_cash="10000.00", seed=7),
    )
    order = submit_sim_order(
        sim_session,
        SimOrderSubmitDTO(
            account_id="acct-flush",
            client_order_id="flush-ord-1",
            instrument_id="inst-vti",
            symbol="VTI",
            side="buy",
            order_type="market",
            quantity="5",
            expected_price="100.00",
        ),
    )
    acct_row = sim_session.get(SimBrokerAccountRecord, ("simulated", "acct-flush"))
    assert acct_row is not None
    cp = dict(acct_row.checkpoint_json)
    cp["pending_fills"] = [
        {
            "fill_id": "flush-f-1",
            "order_id": order.order_id,
            "client_order_id": "flush-ord-1",
            "sequence": 1,
            "quantity": "2",
            "price": "100.00",
            "fee": "0.50",
            "currency": "USD",
            "executed_at": "2026-01-15T15:01:00Z",
            "idempotency_key": f"{order.order_id}:flush-f-1",
        }
    ]
    acct_row.checkpoint_json = cp
    sim_session.flush()

    res = flush_sim_pending_fills(
        sim_session,
        "acct-flush",
        reorder=True,
        flushed_at="2026-01-15T15:02:00Z",
    )
    assert res["applied_count"] == 1
    assert Decimal(str(res["cash_balance"])) == Decimal("9799.50")

    orders = list_sim_orders(sim_session, "acct-flush")
    assert Decimal(orders[0].filled_qty) == Decimal("2")
    assert Decimal(orders[0].remaining_qty) == Decimal("3")
    assert orders[0].status == "partially_filled"

    fill_row = sim_session.get(SimFillRecord, "flush-f-1")
    assert fill_row is not None
    assert Decimal(fill_row.quantity) == Decimal("2")
