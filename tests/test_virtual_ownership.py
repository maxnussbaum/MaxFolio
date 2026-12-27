"""Differential pure-Python Decimal oracle (Q671) and API/service tests for M03c."""

from __future__ import annotations

import json
import random
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Protocol, cast

import maxfolio.api as api_mod
import pytest
from fastapi.testclient import TestClient
from maxfolio.virtual_ownership import (
    AppendVirtualOwnershipEventRequest,
    RebuildVirtualOwnershipResponse,
    ReconcileVirtualOwnershipResponse,
    VirtualOwnershipConflictError,
    VirtualOwnershipEventResponse,
    VirtualOwnershipNotFoundError,
    append_virtual_ownership_event,
    rebuild_virtual_ownership_projections,
    reconcile_virtual_ownership,
)


def _oracle_allocate(
    total: Decimal,
    weights: list[tuple[str, Decimal]],
    scale: int,
    residual_mode: str,
) -> tuple[list[tuple[str, Decimal]], Decimal]:
    """Independent pure-Python decimal.Decimal reference oracle for virtual allocation."""
    sorted_w = sorted(weights, key=lambda pair: pair[0])
    total_w = sum((w for _, w in sorted_w), Decimal("0"))
    quantum = Decimal(1).scaleb(-scale)
    unit_int = int(total.scaleb(scale))

    if total_w == 0:
        return (
            [(sid, Decimal("0").quantize(quantum)) for sid, _ in sorted_w],
            total.quantize(quantum),
        )

    if residual_mode == "residual_bucket":
        shares: list[tuple[str, Decimal]] = []
        distributed = 0
        for sid, w in sorted_w:
            raw_int = (unit_int * int(w)) // int(total_w)
            distributed += raw_int
            shares.append((sid, Decimal(raw_int).scaleb(-scale).quantize(quantum)))
        residual = Decimal(unit_int - distributed).scaleb(-scale).quantize(quantum)
        return shares, residual

    if residual_mode == "largest_remainder":
        floors: list[int] = []
        rems: list[tuple[int, int]] = []
        for idx, (_, w) in enumerate(sorted_w):
            numer = unit_int * int(w)
            q, r = divmod(numer, int(total_w))
            floors.append(q)
            rems.append((r, -idx))
        leftover = unit_int - sum(floors)
        order = sorted(
            range(len(sorted_w)), key=lambda i: (rems[i][0], rems[i][1]), reverse=True
        )
        for i in order[:leftover]:
            floors[i] += 1
        shares = [
            (sorted_w[i][0], Decimal(floors[i]).scaleb(-scale).quantize(quantum))
            for i in range(len(sorted_w))
        ]
        return shares, Decimal("0").quantize(quantum)

    if residual_mode == "last_sleeve":
        running = Decimal("0").quantize(quantum)
        shares = []
        for idx, (sid, w) in enumerate(sorted_w):
            if idx == len(sorted_w) - 1:
                share = (total - running).quantize(quantum)
            else:
                raw = (total * w) / total_w
                share = raw.quantize(quantum, rounding=ROUND_HALF_EVEN)
                max_allowed = total - running
                if share > max_allowed:
                    share = max_allowed
                if share < 0:
                    share = Decimal("0").quantize(quantum)
                running += share
            shares.append((sid, share))
        return shares, Decimal("0").quantize(quantum)

    raise ValueError(f"unsupported residual_mode: {residual_mode}")


class _NativeVirtualOracle(Protocol):
    def allocate_virtual_json(
        self,
        total_amount: str,
        currency: str,
        scale: int,
        weights_json: str,
        policy_json: str,
    ) -> str: ...
    def replay_virtual_ownership_json(
        self, events_json: str, policy_json: str
    ) -> str: ...
    def verify_virtual_reconciliation_json(
        self,
        replay_json: str,
        physical_cash_json: str,
        physical_positions_json: str,
        policy_json: str,
    ) -> bool: ...


def _native() -> _NativeVirtualOracle:
    return cast(_NativeVirtualOracle, pytest.importorskip("maxfolio_native"))


@pytest.mark.parametrize(
    "residual_mode",
    ["largest_remainder", "last_sleeve", "residual_bucket"],
)
def test_differential_decimal_oracle_matches_native(residual_mode: str) -> None:
    native = _native()
    rng = random.Random(20261227)
    policy = {
        "policy_version": "1",
        "rounding_mode": "half_even",
        "money_scale": 2,
        "quantity_scale": 6,
        "residual_mode": residual_mode,
        "default_lot_method": "fifo",
    }
    policy_json = json.dumps(policy)

    for _ in range(50):
        total_cents = rng.randint(0, 100_000)
        total = Decimal(total_cents).scaleb(-2)
        sleeve_count = rng.randint(1, 6)
        weights = [
            (f"sleeve_{chr(97 + idx)}", Decimal(rng.randint(0, 500)))
            for idx in range(sleeve_count)
        ]
        shuffled = weights[:]
        rng.shuffle(shuffled)

        expected_allocs, expected_res = _oracle_allocate(
            total, weights, scale=2, residual_mode=residual_mode
        )
        weights_json = json.dumps(
            [
                {"sleeve_id": sid, "weight": str(int(w)), "weight_scale": 0}
                for sid, w in shuffled
            ]
        )
        actual = cast(
            dict[str, object],
            json.loads(
                native.allocate_virtual_json(
                    str(total), "USD", 2, weights_json, policy_json
                )
            ),
        )
        alloc_items = cast(list[dict[str, object]], actual["allocations"])
        residual_obj = cast(dict[str, object], actual["residual"])
        actual_allocs = [
            (str(item["sleeve_id"]), Decimal(str(item["amount"])))
            for item in alloc_items
        ]
        actual_res = Decimal(str(residual_obj["amount"]))

        assert actual_allocs == expected_allocs
        assert actual_res == expected_res
        assert sum((v for _, v in actual_allocs), Decimal("0")) + actual_res == total


def test_differential_replay_and_reconciliation_via_native() -> None:
    native = _native()
    policy_json = json.dumps(
        {
            "policy_version": "1",
            "rounding_mode": "half_even",
            "money_scale": 2,
            "quantity_scale": 6,
            "residual_mode": "largest_remainder",
            "default_lot_method": "fifo",
        }
    )
    events = [
        {
            "event_id": "ev-1",
            "environment": "research",
            "sequence_no": 1,
            "effective_at": "2026-01-01T15:00:00Z",
            "recorded_at": "2026-01-01T15:00:01Z",
            "linked_journal_entry_id": None,
            "account_id": "acct_1",
            "currency": "USD",
            "payload": {
                "kind": "external_cash_flow",
                "sleeve_id": "s_alpha",
                "amount": "100.00",
                "money_scale": 2,
                "is_deposit": True,
                "borrowing_approval": None,
            },
        },
        {
            "event_id": "ev-2",
            "environment": "research",
            "sequence_no": 2,
            "effective_at": "2026-01-01T16:00:00Z",
            "recorded_at": "2026-01-01T16:00:01Z",
            "linked_journal_entry_id": None,
            "account_id": "acct_1",
            "currency": "USD",
            "payload": {
                "kind": "capital_transfer",
                "transfer_id": "t-1",
                "from_sleeve_id": "s_alpha",
                "to_sleeve_id": "s_beta",
                "amount": "25.00",
                "money_scale": 2,
                "borrowing_approval": None,
            },
        },
    ]
    replay_json = native.replay_virtual_ownership_json(json.dumps(events), policy_json)
    replay = cast(dict[str, object], json.loads(replay_json))
    audit_trail = cast(list[dict[str, object]], replay["audit_trail"])
    assert replay["event_count"] == 2
    assert audit_trail[1]["is_internal_transfer"] is True
    assert audit_trail[1]["is_taxable_event"] is False
    assert audit_trail[1]["is_economic_pnl"] is False

    phys_cash = json.dumps(
        [
            {
                "account_id": "acct_1",
                "currency": "USD",
                "balance": "100.00",
                "money_scale": 2,
            }
        ]
    )
    assert (
        native.verify_virtual_reconciliation_json(
            replay_json, phys_cash, "[]", policy_json
        )
        is True
    )

    bad_cash = json.dumps(
        [
            {
                "account_id": "acct_1",
                "currency": "USD",
                "balance": "100.01",
                "money_scale": 2,
            }
        ]
    )
    with pytest.raises(ValueError, match="reconciliation mismatch"):
        native.verify_virtual_reconciliation_json(
            replay_json, bad_cash, "[]", policy_json
        )


def test_virtual_ownership_api_routes_and_error_mapping(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = TestClient(api_mod.app)
    routes = {getattr(r, "path", "") for r in api_mod.app.routes}
    assert {
        "/api/v1/ledger/virtual/events",
        "/api/v1/ledger/virtual/cash/{environment}",
        "/api/v1/ledger/virtual/positions/{environment}",
        "/api/v1/ledger/virtual/reservations/{environment}",
        "/api/v1/ledger/virtual/residuals/{environment}",
        "/api/v1/ledger/virtual/{environment}/rebuild",
        "/api/v1/ledger/virtual/{environment}/reconcile",
    }.issubset(routes)

    payload = {
        "event_id": "ev-api-1",
        "environment": "research",
        "idempotency_key": "idem-1",
        "sequence_no": 1,
        "effective_at": "2026-01-01T15:00:00Z",
        "recorded_at": "2026-01-01T15:00:01Z",
        "account_id": "acct_1",
        "currency": "USD",
        "payload": {"kind": "external_cash_flow"},
    }
    echo = VirtualOwnershipEventResponse(
        event_id="ev-api-1",
        environment="research",
        idempotency_key="idem-1",
        sequence_no=1,
        event_kind="external_cash_flow",
        account_id="acct_1",
        currency="USD",
        effective_at="2026-01-01T15:00:00Z",
        recorded_at="2026-01-01T15:00:01Z",
        linked_journal_entry_id=None,
        content_hash="a" * 64,
        replay_hash="b" * 64,
    )

    def _echo(_req: object) -> VirtualOwnershipEventResponse:
        return echo

    monkeypatch.setattr(api_mod, "append_virtual_ownership_event", _echo)
    assert client.post("/api/v1/ledger/virtual/events", json=payload).status_code == 200

    def _raise_404(_req: object) -> VirtualOwnershipEventResponse:
        raise VirtualOwnershipNotFoundError("missing")

    def _raise_409(_req: object) -> VirtualOwnershipEventResponse:
        raise VirtualOwnershipConflictError("conflict")

    def _raise_422(_req: object) -> VirtualOwnershipEventResponse:
        raise ValueError("invalid")

    monkeypatch.setattr(api_mod, "append_virtual_ownership_event", _raise_404)
    assert client.post("/api/v1/ledger/virtual/events", json=payload).status_code == 404
    monkeypatch.setattr(api_mod, "append_virtual_ownership_event", _raise_409)
    assert client.post("/api/v1/ledger/virtual/events", json=payload).status_code == 409
    monkeypatch.setattr(api_mod, "append_virtual_ownership_event", _raise_422)
    assert client.post("/api/v1/ledger/virtual/events", json=payload).status_code == 422

    rebuilt = RebuildVirtualOwnershipResponse(
        environment="research",
        policy_version="1",
        residual_mode="largest_remainder",
        event_count=0,
        sleeve_cash_count=0,
        sleeve_position_count=0,
        reservation_count=0,
        rounding_residual_count=0,
        replay_hash="0" * 64,
    )

    def _rebuild(_env: object, _req: object = None) -> RebuildVirtualOwnershipResponse:
        return rebuilt

    monkeypatch.setattr(api_mod, "rebuild_virtual_ownership_projections", _rebuild)
    assert client.post("/api/v1/ledger/virtual/research/rebuild").status_code == 200

    reconciled = ReconcileVirtualOwnershipResponse(
        environment="research",
        reconciled=True,
        replay_hash="0" * 64,
        checked_cash_accounts=0,
        checked_positions=0,
    )

    captured_residual_mode: list[str] = []

    def _reconcile(
        _env: object,
        ledger_account_id: str | None = None,
        policy: object = None,
    ) -> ReconcileVirtualOwnershipResponse:
        _ = ledger_account_id
        if policy is not None:
            captured_residual_mode.append(str(getattr(policy, "residual_mode", "")))
        return reconciled

    monkeypatch.setattr(api_mod, "reconcile_virtual_ownership", _reconcile)
    assert (
        client.get(
            "/api/v1/ledger/virtual/research/reconcile?residual_mode=residual_bucket"
        ).status_code
        == 200
    )
    assert captured_residual_mode == ["residual_bucket"]

    # Keep unused helper references clean for ruff
    assert callable(append_virtual_ownership_event)
    assert callable(rebuild_virtual_ownership_projections)
    assert callable(reconcile_virtual_ownership)
    assert AppendVirtualOwnershipEventRequest is not None
