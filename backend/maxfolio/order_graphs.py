"""Durable order graph coordination service & DTOs (M10b, Q155-Q161, Q673).

Delegates all state transitions, DAG dependency checks, reservation math,
idempotency checks, and fencing validation to the Rust `maxfolio_native` core.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import cast

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.db import (
    CashBalanceProjectionRecord,
    JournalEntryRecord,
    JournalLineRecord,
    OrderGraphEventRecord,
    OrderGraphRecord,
    PlanAuthorizationEvaluationRecord,
    VirtualSleeveCashRecord,
)
from maxfolio.journal_reversals import JournalReversalChainError, effective_reversal_map
from maxfolio.sql_transactions import ensure_outer_transaction

_JOURNAL_LOOKUP_BATCH_SIZE = 400


class OrderGraphError(ValueError):
    """Domain or validation error raised by order graph operations."""


class OrderGraphNotFoundError(OrderGraphError):
    """Raised when an order graph ID does not exist."""


class OrderGraphUnauthorizedError(OrderGraphError):
    """Raised when creating an order graph without an authorized M10a evaluation."""


class OrderGraphConflictError(OrderGraphError):
    """Raised on duplicate graph ID, stale fence token, or unreconciled replan."""


def _parse_utc(raw: str) -> datetime:
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _json_object(raw: str) -> dict[str, object]:
    try:
        parsed = cast(object, json.loads(raw))
    except (json.JSONDecodeError, TypeError) as exc:
        raise OrderGraphError(f"malformed JSON from native engine: {exc}") from exc
    if not isinstance(parsed, dict):
        raise OrderGraphError("expected JSON object from native engine")
    return cast(dict[str, object], parsed)


def _json_str_list(raw: str) -> list[str]:
    try:
        parsed = cast(object, json.loads(raw))
    except (json.JSONDecodeError, TypeError) as exc:
        raise OrderGraphError(f"malformed JSON from native engine: {exc}") from exc
    if not isinstance(parsed, list):
        raise OrderGraphError("expected JSON list from native engine")
    return [str(item) for item in cast(list[object], parsed)]


def _require_str(mapping: dict[str, object], key: str) -> str:
    val = mapping.get(key)
    if not isinstance(val, str):
        raise OrderGraphError(f"native engine payload missing string field '{key}'")
    return val


def _require_int(mapping: dict[str, object], key: str) -> int:
    val = mapping.get(key)
    if not isinstance(val, int) or isinstance(val, bool):
        raise OrderGraphError(f"native engine payload missing integer field '{key}'")
    return val


def _ready_order_ids(state_payload: dict[str, object]) -> list[str]:
    import maxfolio_native

    try:
        raw = maxfolio_native.order_graph_ready_to_submit_json(
            json.dumps(state_payload)
        )
    except ValueError as exc:
        raise OrderGraphError(f"invalid order graph state payload: {exc}") from exc
    return _json_str_list(raw)


def lock_account_cash_balances(
    session: Session,
    *,
    environment: str,
    account_id: str,
    currencies: set[str],
) -> dict[str, Decimal]:
    """Lock the authoritative cash rows shared by every order graph creator."""
    if not currencies:
        return {}
    # SQLite ignores FOR UPDATE, so reserve write intent before reading balances.
    ensure_outer_transaction(session, immediate=True)
    rows = session.scalars(
        select(CashBalanceProjectionRecord)
        .where(
            CashBalanceProjectionRecord.environment == environment,
            CashBalanceProjectionRecord.ledger_account_id == account_id,
            CashBalanceProjectionRecord.currency.in_(sorted(currencies)),
        )
        .order_by(CashBalanceProjectionRecord.currency)
        .with_for_update()
    ).all()
    session.scalars(
        select(VirtualSleeveCashRecord)
        .where(
            VirtualSleeveCashRecord.environment == environment,
            VirtualSleeveCashRecord.ledger_account_id == account_id,
            VirtualSleeveCashRecord.currency.in_(sorted(currencies)),
        )
        .order_by(
            VirtualSleeveCashRecord.sleeve_id,
            VirtualSleeveCashRecord.currency,
        )
        .with_for_update()
    ).all()
    balances = {
        row.currency: _cash_amount(row.net_balance_str, field="settled cash")
        for row in rows
    }
    missing = currencies - balances.keys()
    if missing:
        raise OrderGraphConflictError(
            f"fresh cash projection unavailable for {', '.join(sorted(missing))}"
        )
    return balances


def _cash_amount(value: object, *, field: str) -> Decimal:
    if not isinstance(value, str):
        raise OrderGraphError(f"{field} must be a decimal string")
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise OrderGraphError(f"{field} is not a valid decimal") from exc
    if not amount.is_finite() or amount < Decimal("0"):
        raise OrderGraphError(f"{field} must be finite and non-negative")
    return amount


def order_graph_fill_external_event_id(
    graph_id: str, client_order_id: str, fill_id: str
) -> str:
    """Return the ledger source ID that ties an exact fill to its cash posting."""
    if not graph_id.strip() or not client_order_id.strip() or not fill_id.strip():
        raise OrderGraphError(
            "graph_id, client_order_id, and fill_id must be non-empty"
        )
    digest = hashlib.sha256(
        f"{graph_id}\0{client_order_id}\0{fill_id}".encode()
    ).hexdigest()
    return f"order-graph-fill:{digest}"


@dataclass(frozen=True)
class _FillCashMovement:
    external_event_id: str
    quantity: Decimal
    price: Decimal
    fee: Decimal


@dataclass(frozen=True)
class _CashReservationReflection:
    consumed: Decimal
    unit_price: Decimal
    fills: tuple[_FillCashMovement, ...]


def _cash_reservation_reflection(
    *,
    graph: OrderGraphRecord,
    node: dict[str, object],
    currency: str,
    consumed: Decimal,
) -> _CashReservationReflection | None:
    if consumed == Decimal("0"):
        return None
    request_value = node.get("request")
    snapshot_value = node.get("snapshot")
    if not isinstance(request_value, dict) or not isinstance(snapshot_value, dict):
        return None
    snapshot = cast(dict[str, object], snapshot_value)
    fills_value = snapshot.get("fills")
    if not isinstance(fills_value, list):
        return None
    request = cast(dict[str, object], request_value)
    unit_price = _cash_amount(
        request.get("limit_price") or request.get("expected_price"),
        field="order reservation unit price",
    )
    if unit_price <= Decimal("0"):
        raise OrderGraphConflictError(
            "existing order reservation price is not positive"
        )
    fills: list[_FillCashMovement] = []
    for fill_value in cast(list[object], fills_value):
        if not isinstance(fill_value, dict):
            raise OrderGraphConflictError("existing order fill is malformed")
        fill = cast(dict[str, object], fill_value)
        fill_id = fill.get("fill_id")
        fill_client_order_id = fill.get("client_order_id")
        fill_currency = fill.get("currency")
        if not isinstance(fill_id, str) or not fill_id:
            raise OrderGraphConflictError("existing order fill ID is malformed")
        if not isinstance(
            fill_client_order_id, str
        ) or fill_client_order_id != request.get("client_order_id"):
            raise OrderGraphConflictError(
                "existing order fill client ID does not match its graph node"
            )
        if fill_currency != currency:
            raise OrderGraphConflictError("existing order fill currency is mismatched")
        quantity = _cash_amount(fill.get("quantity"), field="filled quantity")
        price = _cash_amount(fill.get("price"), field="fill price")
        fee = _cash_amount(fill.get("fee"), field="fill fee")
        if quantity <= Decimal("0") or price <= Decimal("0"):
            raise OrderGraphConflictError("existing order fill amount is not positive")
        fills.append(
            _FillCashMovement(
                external_event_id=order_graph_fill_external_event_id(
                    graph.graph_id, fill_client_order_id, fill_id
                ),
                quantity=quantity,
                price=price,
                fee=fee,
            )
        )
    return _CashReservationReflection(
        consumed=consumed,
        unit_price=unit_price,
        fills=tuple(fills),
    )


def _reflected_fill_reservation(
    reflection: _CashReservationReflection,
    *,
    entries_by_external_event_id: dict[str, list[JournalEntryRecord]],
    reversed_entry_ids: set[str],
    cash_lines_by_entry_id: dict[str, list[JournalLineRecord]],
) -> Decimal:
    reflected = Decimal("0")
    for fill in reflection.fills:
        entries = entries_by_external_event_id.get(fill.external_event_id, [])
        if not entries:
            continue
        if len(entries) != 1:
            raise OrderGraphConflictError(
                "order fill has multiple matching cash journal entries"
            )
        entry = entries[0]
        if entry.entry_id in reversed_entry_ids:
            continue
        cash_lines = cash_lines_by_entry_id.get(entry.entry_id, [])
        if not cash_lines:
            raise OrderGraphConflictError(
                "matching order fill journal has no account cash debit"
            )
        net_cash_delta = Decimal("0")
        for line in cash_lines:
            amount = _cash_amount(line.amount_str, field="order fill journal cash line")
            if line.side == "debit":
                net_cash_delta += amount
            elif line.side == "credit":
                net_cash_delta -= amount
            else:
                raise OrderGraphConflictError(
                    "matching order fill journal has an invalid cash line side"
                )
        actual_fill_cash = fill.quantity * fill.price + fill.fee
        if net_cash_delta != -actual_fill_cash:
            raise OrderGraphConflictError(
                "matching order fill journal net cash debit does not match its fill"
            )
        newly_reflected = min(
            fill.quantity * reflection.unit_price,
            reflection.consumed - reflected,
        )
        reflected += max(Decimal("0"), newly_reflected)
        if reflected >= reflection.consumed:
            break
    return reflected


def _effectively_reversed_entry_ids(
    session: Session,
    *,
    environment: str,
    entry_ids: list[str],
) -> set[str]:
    """Return fill entries with an odd-length append-only reversal chain."""
    try:
        return set(
            effective_reversal_map(
                session,
                environment=environment,
                entry_ids=entry_ids,
            )
        )
    except JournalReversalChainError as exc:
        raise OrderGraphConflictError(str(exc)) from exc


def held_graph_cash_reservations(
    session: Session, *, environment: str, account_id: str, currency: str
) -> Decimal:
    """Sum graph cash still held after exact, non-reversed fill journal postings."""
    total = Decimal("0")
    reflections: list[_CashReservationReflection] = []
    rows = session.scalars(
        select(OrderGraphRecord).where(
            OrderGraphRecord.environment == environment,
            OrderGraphRecord.account_id == account_id,
            OrderGraphRecord.status.in_(
                [
                    "pending",
                    "running",
                    "blocked_unknown",
                    "partially_complete",
                    "reconciled",
                    "completed",
                ]
            ),
        )
    ).all()
    for row in rows:
        nodes_value = row.state_payload.get("nodes")
        if not isinstance(nodes_value, dict):
            raise OrderGraphConflictError(
                "existing graph reservation state is malformed"
            )
        for node_value in cast(dict[str, object], nodes_value).values():
            if not isinstance(node_value, dict):
                raise OrderGraphConflictError("existing graph node state is malformed")
            node = cast(dict[str, object], node_value)
            request_value = node.get("request")
            reservations_value = node.get("reservations")
            if not isinstance(request_value, dict) or not isinstance(
                reservations_value, list
            ):
                raise OrderGraphConflictError("existing graph reservation is malformed")
            request = cast(dict[str, object], request_value)
            if request.get("currency") != currency:
                continue
            for reservation_value in cast(list[object], reservations_value):
                if not isinstance(reservation_value, dict):
                    raise OrderGraphConflictError(
                        "existing graph cash reservation is malformed"
                    )
                reservation = cast(dict[str, object], reservation_value)
                if (
                    reservation.get("kind") != "cash"
                    or reservation.get("asset_key") != currency
                ):
                    continue
                reserved = _cash_amount(
                    reservation.get("reserved_qty"), field="order reservation"
                )
                consumed = _cash_amount(
                    reservation.get("consumed_qty"),
                    field="consumed order reservation",
                )
                released = _cash_amount(
                    reservation.get("released_qty"),
                    field="released order reservation",
                )
                used = consumed + released
                if used > reserved:
                    raise OrderGraphConflictError(
                        "existing order reservation has negative held amount"
                    )
                reflection = _cash_reservation_reflection(
                    graph=row,
                    node=node,
                    currency=currency,
                    consumed=consumed,
                )
                total += reserved - released
                if reflection is not None:
                    reflections.append(reflection)

    external_event_ids = sorted(
        {
            fill.external_event_id
            for reflection in reflections
            for fill in reflection.fills
        }
    )
    if not external_event_ids:
        return total

    entries_by_external_event_id: dict[str, list[JournalEntryRecord]] = {}
    entries: list[JournalEntryRecord] = []
    for offset in range(0, len(external_event_ids), _JOURNAL_LOOKUP_BATCH_SIZE):
        event_id_batch = external_event_ids[
            offset : offset + _JOURNAL_LOOKUP_BATCH_SIZE
        ]
        entries.extend(
            session.scalars(
                select(JournalEntryRecord).where(
                    JournalEntryRecord.environment == environment,
                    JournalEntryRecord.external_event_id.in_(event_id_batch),
                )
            ).all()
        )
    for entry in entries:
        if entry.external_event_id is not None:
            entries_by_external_event_id.setdefault(entry.external_event_id, []).append(
                entry
            )

    entry_ids = sorted({entry.entry_id for entry in entries})
    if not entry_ids:
        return total
    reversed_entry_ids = _effectively_reversed_entry_ids(
        session,
        environment=environment,
        entry_ids=entry_ids,
    )
    cash_lines_by_entry_id: dict[str, list[JournalLineRecord]] = {}
    non_reversed_entry_ids = sorted(set(entry_ids) - reversed_entry_ids)
    for offset in range(0, len(non_reversed_entry_ids), _JOURNAL_LOOKUP_BATCH_SIZE):
        entry_id_batch = non_reversed_entry_ids[
            offset : offset + _JOURNAL_LOOKUP_BATCH_SIZE
        ]
        cash_lines = session.scalars(
            select(JournalLineRecord).where(
                JournalLineRecord.environment == environment,
                JournalLineRecord.entry_id.in_(entry_id_batch),
                JournalLineRecord.ledger_account_id == account_id,
                JournalLineRecord.currency == currency,
            )
        ).all()
        for line in cash_lines:
            cash_lines_by_entry_id.setdefault(line.entry_id, []).append(line)

    for reflection in reflections:
        total -= _reflected_fill_reservation(
            reflection,
            entries_by_external_event_id=entries_by_external_event_id,
            reversed_entry_ids=reversed_entry_ids,
            cash_lines_by_entry_id=cash_lines_by_entry_id,
        )
    return total


def _held_graph_cash(
    session: Session, *, environment: str, account_id: str, currency: str
) -> Decimal:
    return held_graph_cash_reservations(
        session,
        environment=environment,
        account_id=account_id,
        currency=currency,
    )


def _fresh_available_cash(
    session: Session,
    *,
    environment: str,
    account_id: str,
    currency: str,
    settled_cash: Decimal,
) -> Decimal:
    cash_rows = session.scalars(
        select(VirtualSleeveCashRecord).where(
            VirtualSleeveCashRecord.environment == environment,
            VirtualSleeveCashRecord.ledger_account_id == account_id,
            VirtualSleeveCashRecord.currency == currency,
        )
    ).all()
    durable_reserves = sum(
        (
            _cash_amount(row.reserved_str, field="future cash reserve")
            for row in cash_rows
        ),
        Decimal("0"),
    )
    borrowed = sum(
        (_cash_amount(row.borrowed_str, field="borrowed cash") for row in cash_rows),
        Decimal("0"),
    )
    held_orders = _held_graph_cash(
        session, environment=environment, account_id=account_id, currency=currency
    )
    return max(Decimal("0"), settled_cash - durable_reserves - borrowed - held_orders)


class OrderGraphCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    graph_id: str = Field(min_length=1, max_length=128)
    parent_graph_id: str | None = Field(default=None, max_length=128)
    plan_authorization_id: str = Field(min_length=1, max_length=128)
    plan_version: int = Field(ge=1)
    fencing_token: int = Field(ge=1)
    requests: list[dict[str, object]] = Field(min_length=1)
    available_cash: dict[str, str]
    available_lots: dict[str, str] = Field(default_factory=dict)
    created_at: str


class OrderGraphSubmitAttemptRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_order_id: str = Field(min_length=1, max_length=128)
    idempotency_key: str = Field(min_length=1, max_length=192)
    fence_token: int = Field(ge=1)
    at: str


class OrderGraphSubmitAckRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ack: dict[str, object]
    fence_token: int = Field(ge=1)


class OrderGraphFillRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fill: dict[str, object]
    fence_token: int = Field(ge=1)


class OrderGraphCancelRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_order_id: str = Field(min_length=1, max_length=128)
    cancel_id: str = Field(min_length=1, max_length=128)
    idempotency_key: str = Field(min_length=1, max_length=192)
    fence_token: int = Field(ge=1)
    at: str


class OrderGraphReconcileRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    broker_snapshot: dict[str, object]
    idempotency_key: str = Field(min_length=1, max_length=192)
    fence_token: int = Field(ge=1)
    at: str


class OrderGraphReplanRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fence_token: int = Field(ge=1)
    next_version: int = Field(ge=2)
    at: str | None = None


class OrderGraphDstRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed: int = Field(ge=0)
    drop_submit_bps: int = Field(ge=0, le=10_000, default=5_000)
    duplicate_fill_bps: int = Field(ge=0, le=10_000, default=5_000)
    cancel_partial_bps: int = Field(ge=0, le=10_000, default=5_000)
    stale_fence_attempt_bps: int = Field(ge=0, le=10_000, default=5_000)


class OrderGraphDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    graph_id: str
    parent_graph_id: str | None
    plan_authorization_id: str
    plan_hash: str
    plan_version: int
    environment: str
    account_id: str
    fencing_token: int
    status: str
    ready_order_ids: list[str]
    state: dict[str, object]
    replan_proposal: dict[str, object] | None
    created_at: str
    updated_at: str


class OrderGraphStepResultDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    graph: OrderGraphDTO
    changed: bool


def _to_dto(row: OrderGraphRecord) -> OrderGraphDTO:
    return OrderGraphDTO(
        graph_id=row.graph_id,
        parent_graph_id=row.parent_graph_id,
        plan_authorization_id=row.plan_authorization_id,
        plan_hash=row.plan_hash,
        plan_version=row.plan_version,
        environment=row.environment,
        account_id=row.account_id,
        fencing_token=row.fencing_token,
        status=row.status,
        ready_order_ids=_ready_order_ids(row.state_payload),
        state=dict(row.state_payload),
        replan_proposal=(
            dict(row.replan_proposal) if row.replan_proposal is not None else None
        ),
        created_at=row.created_at.isoformat(),
        updated_at=row.updated_at.isoformat(),
    )


def _append_latest_event(
    session: Session, row: OrderGraphRecord, state: dict[str, object]
) -> None:
    raw_events = state.get("events")
    if not isinstance(raw_events, list) or not raw_events:
        return
    latest_obj = cast(object, raw_events[-1])
    if not isinstance(latest_obj, dict):
        return
    latest = cast(dict[str, object], latest_obj)
    seq_val = latest.get("seq")
    key_val = latest.get("idempotency_key")
    if not isinstance(seq_val, int) or not isinstance(key_val, str):
        return
    exists = session.scalar(
        select(OrderGraphEventRecord.event_id).where(
            OrderGraphEventRecord.graph_id == row.graph_id,
            OrderGraphEventRecord.idempotency_key == key_val,
        )
    )
    if exists is not None:
        return
    client_order_id = latest.get("client_order_id")
    session.add(
        OrderGraphEventRecord(
            event_id=f"{row.graph_id}:{seq_val}",
            graph_id=row.graph_id,
            seq=seq_val,
            idempotency_key=key_val,
            event_kind=_require_str(latest, "kind"),
            client_order_id=(
                client_order_id if isinstance(client_order_id, str) else None
            ),
            payload=dict(latest),
            created_at=_parse_utc(_require_str(latest, "at")),
        )
    )


def _get_locked(session: Session, graph_id: str) -> OrderGraphRecord:
    stmt = (
        select(OrderGraphRecord)
        .where(OrderGraphRecord.graph_id == graph_id)
        .with_for_update()
    )
    row = session.scalar(stmt)
    if row is None:
        raise OrderGraphNotFoundError(f"order graph not found: {graph_id}")
    return row


def _classify_native_error(exc: ValueError) -> OrderGraphError:
    msg = str(exc)
    if any(
        token in msg
        for token in (
            "stale fence token",
            "stale plan version",
            "submitted_unknown",
            "not reconciled",
            "reservation conflict",
            "insufficient cash",
            "insufficient position",
        )
    ):
        return OrderGraphConflictError(msg)
    return OrderGraphError(msg)


def create_order_graph(
    session: Session, req: OrderGraphCreateRequestDTO, *, commit: bool = True
) -> OrderGraphDTO:
    import maxfolio_native

    auth = session.get(PlanAuthorizationEvaluationRecord, req.plan_authorization_id)
    if auth is None:
        raise OrderGraphUnauthorizedError(
            f"plan authorization not found: {req.plan_authorization_id}"
        )
    if not auth.authorized:
        raise OrderGraphUnauthorizedError(
            f"plan authorization {req.plan_authorization_id} is not authorized"
        )
    if session.get(OrderGraphRecord, req.graph_id) is not None:
        raise OrderGraphConflictError(f"order graph already exists: {req.graph_id}")

    buy_currencies: set[str] = set()
    for order in req.requests:
        currency = order.get("currency")
        if not isinstance(currency, str) or not currency:
            raise OrderGraphError("order currency is missing or malformed")
        if order.get("side") == "buy":
            buy_currencies.add(currency)
    settled = lock_account_cash_balances(
        session,
        environment=auth.environment,
        account_id=auth.account_id,
        currencies=buy_currencies,
    )
    available_cash: dict[str, str] = {}
    for currency in sorted(buy_currencies):
        requested_cash = _cash_amount(
            req.available_cash.get(currency), field=f"available cash for {currency}"
        )
        fresh_cash = _fresh_available_cash(
            session,
            environment=auth.environment,
            account_id=auth.account_id,
            currency=currency,
            settled_cash=settled[currency],
        )
        if requested_cash > fresh_cash:
            raise OrderGraphConflictError(
                f"available cash for {currency} exceeds fresh account cash after reservations"
            )
        available_cash[currency] = format(requested_cash, "f")

    payload: dict[str, object] = {
        "graph_id": req.graph_id,
        "parent_graph_id": req.parent_graph_id,
        "plan_hash": auth.plan_hash,
        "plan_version": req.plan_version,
        "environment": auth.environment,
        "account_id": auth.account_id,
        "fencing_token": req.fencing_token,
        "requests": req.requests,
        "available_cash": available_cash,
        "available_lots": req.available_lots,
        "created_at": req.created_at,
    }
    try:
        state_json = maxfolio_native.order_graph_create_json(json.dumps(payload))
    except ValueError as exc:
        raise _classify_native_error(exc) from exc
    state = _json_object(state_json)
    created_at = _parse_utc(_require_str(state, "created_at"))
    updated_at = _parse_utc(_require_str(state, "updated_at"))
    status_str = _require_str(state, "status")

    row = OrderGraphRecord(
        graph_id=req.graph_id,
        parent_graph_id=req.parent_graph_id,
        plan_authorization_id=auth.authorization_id,
        plan_hash=auth.plan_hash,
        plan_version=req.plan_version,
        environment=auth.environment,
        account_id=auth.account_id,
        fencing_token=req.fencing_token,
        status=status_str,
        state_payload=state,
        replan_proposal=None,
        created_at=created_at,
        updated_at=updated_at,
    )
    try:
        if not commit:
            ensure_outer_transaction(session)
        with session.begin_nested():
            session.add(row)
            session.flush()
            _append_latest_event(session, row, state)
    except IntegrityError as exc:
        if req.parent_graph_id is not None and (
            session.get(OrderGraphRecord, req.parent_graph_id) is None
        ):
            raise OrderGraphConflictError(
                f"parent order graph not found: {req.parent_graph_id}"
            ) from exc
        raise OrderGraphConflictError(
            f"order graph integrity conflict for {req.graph_id}"
        ) from exc
    if commit:
        session.commit()
        session.refresh(row)
    return _to_dto(row)


def _apply_step(
    session: Session,
    graph_id: str,
    step_fn: Callable[[str, str], str],
    cmd_payload: dict[str, object],
) -> OrderGraphStepResultDTO:
    row = _get_locked(session, graph_id)
    try:
        raw = step_fn(json.dumps(row.state_payload), json.dumps(cmd_payload))
    except ValueError as exc:
        raise _classify_native_error(exc) from exc
    result = _json_object(raw)
    next_state_obj = result.get("state")
    if not isinstance(next_state_obj, dict):
        raise OrderGraphError("expected state object from native engine")
    next_state = cast(dict[str, object], next_state_obj)
    changed = bool(result.get("changed"))
    if changed:
        row.state_payload = next_state
        row.status = _require_str(next_state, "status")
        row.fencing_token = _require_int(next_state, "fencing_token")
        row.updated_at = _parse_utc(_require_str(next_state, "updated_at"))
        _append_latest_event(session, row, next_state)
        session.commit()
        session.refresh(row)
    return OrderGraphStepResultDTO(graph=_to_dto(row), changed=changed)


def record_submit_attempt(
    session: Session, graph_id: str, req: OrderGraphSubmitAttemptRequestDTO
) -> OrderGraphStepResultDTO:
    import maxfolio_native

    return _apply_step(
        session,
        graph_id,
        maxfolio_native.order_graph_record_submit_attempt_json,
        req.model_dump(),
    )


def record_submit_ack(
    session: Session, graph_id: str, req: OrderGraphSubmitAckRequestDTO
) -> OrderGraphStepResultDTO:
    import maxfolio_native

    return _apply_step(
        session,
        graph_id,
        maxfolio_native.order_graph_record_submit_ack_json,
        req.model_dump(),
    )


def apply_fill(
    session: Session, graph_id: str, req: OrderGraphFillRequestDTO
) -> OrderGraphStepResultDTO:
    import maxfolio_native

    return _apply_step(
        session,
        graph_id,
        maxfolio_native.order_graph_apply_fill_json,
        req.model_dump(),
    )


def request_cancel(
    session: Session, graph_id: str, req: OrderGraphCancelRequestDTO
) -> OrderGraphStepResultDTO:
    import maxfolio_native

    return _apply_step(
        session,
        graph_id,
        maxfolio_native.order_graph_request_cancel_json,
        req.model_dump(),
    )


def confirm_cancel(
    session: Session, graph_id: str, req: OrderGraphCancelRequestDTO
) -> OrderGraphStepResultDTO:
    import maxfolio_native

    return _apply_step(
        session,
        graph_id,
        maxfolio_native.order_graph_confirm_cancel_json,
        req.model_dump(),
    )


def reconcile_unknown(
    session: Session, graph_id: str, req: OrderGraphReconcileRequestDTO
) -> OrderGraphStepResultDTO:
    import maxfolio_native

    return _apply_step(
        session,
        graph_id,
        maxfolio_native.order_graph_reconcile_unknown_json,
        req.model_dump(),
    )


def propose_replan(
    session: Session, graph_id: str, req: OrderGraphReplanRequestDTO
) -> OrderGraphDTO:
    import maxfolio_native

    row = _get_locked(session, graph_id)
    try:
        raw = maxfolio_native.order_graph_propose_replan_json(
            json.dumps(row.state_payload),
            json.dumps(
                {
                    "fence_token": req.fence_token,
                    "next_version": req.next_version,
                }
            ),
        )
    except ValueError as exc:
        raise _classify_native_error(exc) from exc
    try:
        parsed = cast(object, json.loads(raw))
    except (json.JSONDecodeError, TypeError) as exc:
        raise OrderGraphError(f"malformed JSON from native engine: {exc}") from exc
    if isinstance(parsed, dict):
        row.replan_proposal = cast(dict[str, object], parsed)
        if req.at is not None:
            row.updated_at = _parse_utc(req.at)
        session.commit()
        session.refresh(row)
    return _to_dto(row)


def list_order_graphs(session: Session, *, limit: int = 50) -> list[OrderGraphDTO]:
    stmt = (
        select(OrderGraphRecord)
        .order_by(desc(OrderGraphRecord.created_at), desc(OrderGraphRecord.graph_id))
        .limit(limit)
    )
    return [_to_dto(r) for r in session.scalars(stmt).all()]


def get_order_graph(session: Session, graph_id: str) -> OrderGraphDTO:
    row = session.get(OrderGraphRecord, graph_id)
    if row is None:
        raise OrderGraphNotFoundError(f"order graph not found: {graph_id}")
    return _to_dto(row)


def run_order_graph_dst(req: OrderGraphDstRequestDTO) -> dict[str, object]:
    import maxfolio_native

    raw = maxfolio_native.run_order_graph_dst_json(json.dumps(req.model_dump()))
    return _json_object(raw)
