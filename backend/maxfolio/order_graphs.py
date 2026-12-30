"""Durable order graph coordination service & DTOs (M10b, Q155-Q161, Q673).

Delegates all state transitions, DAG dependency checks, reservation math,
idempotency checks, and fencing validation to the Rust `maxfolio_native` core.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import cast

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.db import (
    OrderGraphEventRecord,
    OrderGraphRecord,
    PlanAuthorizationEvaluationRecord,
)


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
    session: Session, req: OrderGraphCreateRequestDTO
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

    payload: dict[str, object] = {
        "graph_id": req.graph_id,
        "parent_graph_id": req.parent_graph_id,
        "plan_hash": auth.plan_hash,
        "plan_version": req.plan_version,
        "environment": auth.environment,
        "account_id": auth.account_id,
        "fencing_token": req.fencing_token,
        "requests": req.requests,
        "available_cash": req.available_cash,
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
