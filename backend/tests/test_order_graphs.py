"""Integration & Temporal replay tests for durable order graphs (M10b, Q155-Q161, Q673)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from maxfolio.db import Base, PlanAuthorizationEvaluationRecord
from maxfolio.order_graphs import (
    OrderGraphCancelRequestDTO,
    OrderGraphConflictError,
    OrderGraphCreateRequestDTO,
    OrderGraphDstRequestDTO,
    OrderGraphFillRequestDTO,
    OrderGraphReconcileRequestDTO,
    OrderGraphReplanRequestDTO,
    OrderGraphSubmitAckRequestDTO,
    OrderGraphSubmitAttemptRequestDTO,
    OrderGraphUnauthorizedError,
    apply_fill,
    confirm_cancel,
    create_order_graph,
    propose_replan,
    reconcile_unknown,
    record_submit_ack,
    record_submit_attempt,
    request_cancel,
    run_order_graph_dst,
)
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def _sqlite_session() -> Session:
    eng = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(eng)
    return Session(eng)


def _seed_auth(session: Session, auth_id: str, *, authorized: bool = True) -> None:
    now = datetime(2026, 1, 15, 15, 0, tzinfo=UTC)
    session.add(
        PlanAuthorizationEvaluationRecord(
            authorization_id=auth_id,
            consolidation_id="cons-1",
            plan_hash="plan-hash-m10b",
            approval_id="appr-1" if authorized else None,
            policy_version="v1",
            policy_hash="pol-hash-1",
            environment="simulated",
            account_id="acct-sim-1",
            authorized=authorized,
            refusal_codes=[] if authorized else ["missing_approval"],
            request_payload={},
            verdict_payload={},
            export_manifest=None,
            created_at=now,
        )
    )
    session.commit()


def _order(
    client_order_id: str,
    instrument_id: str,
    symbol: str,
    qty: str,
    price: str,
    depends_on: list[str] | None = None,
) -> dict[str, object]:
    return {
        "client_order_id": client_order_id,
        "environment": "simulated",
        "account_id": "acct-sim-1",
        "sleeve_id": "sleeve-core",
        "decision_id": "dec-1",
        "instrument_id": instrument_id,
        "symbol": symbol,
        "instrument_class": "etf",
        "side": "buy",
        "order_type": "limit",
        "quantity": qty,
        "limit_price": price,
        "currency": "USD",
        "time_in_force": "day",
        "expected_price": price,
        "max_slippage_bps": 50,
        "depends_on": depends_on or [],
        "submitted_at": "2026-01-15T15:00:00Z",
    }


def _has_order_graph_native() -> bool:
    try:
        import maxfolio_native

        return hasattr(maxfolio_native, "order_graph_create_json")
    except ImportError:
        return False


requires_native = pytest.mark.skipif(
    not _has_order_graph_native(),
    reason="maxfolio_native extension not built with order_graph bindings in this env",
)


@requires_native
def test_order_graph_requires_authorized_m10a_plan() -> None:
    session = _sqlite_session()
    _seed_auth(session, "auth-denied", authorized=False)
    with pytest.raises(OrderGraphUnauthorizedError):
        create_order_graph(
            session,
            OrderGraphCreateRequestDTO(
                graph_id="g-denied",
                plan_authorization_id="auth-denied",
                plan_version=1,
                fencing_token=1,
                requests=[_order("ord-a", "inst-vti", "VTI", "10", "100")],
                available_cash={"USD": "5000"},
                created_at="2026-01-15T15:00:00Z",
            ),
        )


@requires_native
def test_order_graph_end_to_end_unknown_reconcile_cancel_replan() -> None:
    session = _sqlite_session()
    _seed_auth(session, "auth-ok", authorized=True)

    ord_a = _order("ord-a", "inst-vti", "VTI", "10", "100")
    ord_b = _order("ord-b", "inst-bnd", "BND", "4", "50", depends_on=["ord-a"])
    ord_c = _order("ord-c", "inst-vxus", "VXUS", "10", "60")

    graph = create_order_graph(
        session,
        OrderGraphCreateRequestDTO(
            graph_id="g-1",
            plan_authorization_id="auth-ok",
            plan_version=1,
            fencing_token=1,
            requests=[ord_a, ord_b, ord_c],
            available_cash={"USD": "5000"},
            created_at="2026-01-15T15:00:00Z",
        ),
    )
    assert graph.ready_order_ids == ["ord-a", "ord-c"]

    # Submit A with dropped ack -> submitted_unknown.
    record_submit_attempt(
        session,
        "g-1",
        OrderGraphSubmitAttemptRequestDTO(
            client_order_id="ord-a",
            idempotency_key="sub-a-1",
            fence_token=1,
            at="2026-01-15T15:00:01Z",
        ),
    )
    res = record_submit_ack(
        session,
        "g-1",
        OrderGraphSubmitAckRequestDTO(
            ack={
                "order_id": "brk-a",
                "client_order_id": "ord-a",
                "status": "accepted",
                "accepted_at": "2026-01-15T15:00:02Z",
                "response_dropped": True,
            },
            fence_token=1,
        ),
    )
    assert res.graph.status == "blocked_unknown"
    assert res.graph.ready_order_ids == ["ord-c"]

    # Blind retry is blocked.
    with pytest.raises(OrderGraphConflictError):
        record_submit_attempt(
            session,
            "g-1",
            OrderGraphSubmitAttemptRequestDTO(
                client_order_id="ord-a",
                idempotency_key="sub-a-retry",
                fence_token=1,
                at="2026-01-15T15:00:03Z",
            ),
        )

    # Independent branch C submits and fills completely.
    record_submit_attempt(
        session,
        "g-1",
        OrderGraphSubmitAttemptRequestDTO(
            client_order_id="ord-c",
            idempotency_key="sub-c-1",
            fence_token=1,
            at="2026-01-15T15:00:04Z",
        ),
    )
    record_submit_ack(
        session,
        "g-1",
        OrderGraphSubmitAckRequestDTO(
            ack={
                "order_id": "brk-c",
                "client_order_id": "ord-c",
                "status": "accepted",
                "accepted_at": "2026-01-15T15:00:05Z",
                "response_dropped": False,
            },
            fence_token=1,
        ),
    )
    apply_fill(
        session,
        "g-1",
        OrderGraphFillRequestDTO(
            fill={
                "fill_id": "f-c-1",
                "order_id": "brk-c",
                "client_order_id": "ord-c",
                "sequence": 1,
                "quantity": "10",
                "price": "60",
                "fee": "0",
                "currency": "USD",
                "executed_at": "2026-01-15T15:00:06Z",
                "idempotency_key": "fill-c-1",
            },
            fence_token=1,
        ),
    )

    # Reconcile A with partial fill (4/10), cancel remainder, then propose replan.
    reconcile_unknown(
        session,
        "g-1",
        OrderGraphReconcileRequestDTO(
            broker_snapshot={
                "order_id": "brk-a",
                "client_order_id": "ord-a",
                "request": ord_a,
                "status": "partially_filled",
                "ordered_qty": "10",
                "filled_qty": "4",
                "remaining_qty": "6",
                "fills": [
                    {
                        "fill_id": "f-a-1",
                        "order_id": "brk-a",
                        "client_order_id": "ord-a",
                        "sequence": 1,
                        "quantity": "4",
                        "price": "100",
                        "fee": "0",
                        "currency": "USD",
                        "executed_at": "2026-01-15T15:00:07Z",
                        "idempotency_key": "fill-a-1",
                    }
                ],
                "cancel_request_id": None,
                "submission_unknown": False,
                "rejection_reason": None,
                "updated_at": "2026-01-15T15:00:07Z",
            },
            idempotency_key="rec-a-1",
            fence_token=2,
            at="2026-01-15T15:00:08Z",
        ),
    )
    request_cancel(
        session,
        "g-1",
        OrderGraphCancelRequestDTO(
            client_order_id="ord-a",
            cancel_id="cxl-a-1",
            idempotency_key="cxl-req-a-1",
            fence_token=2,
            at="2026-01-15T15:00:09Z",
        ),
    )
    confirm_cancel(
        session,
        "g-1",
        OrderGraphCancelRequestDTO(
            client_order_id="ord-a",
            cancel_id="cxl-a-1",
            idempotency_key="cxl-cfm-a-1",
            fence_token=2,
            at="2026-01-15T15:00:10Z",
        ),
    )
    replanned = propose_replan(
        session,
        "g-1",
        OrderGraphReplanRequestDTO(fence_token=2, next_version=2),
    )
    assert replanned.status == "reconciled"
    assert replanned.replan_proposal is not None
    from typing import cast

    orders = replanned.replan_proposal["orders"]
    assert isinstance(orders, list)
    first_order = cast(list[object], orders)[0]
    assert isinstance(first_order, dict)
    assert first_order["quantity"] == "6"

    dst_report = run_order_graph_dst(OrderGraphDstRequestDTO(seed=42))
    assert dst_report["passed"] is True


@pytest.mark.asyncio
async def test_replay_order_graph_workflow_history() -> None:
    from pathlib import Path

    from maxfolio.workflow import OrderGraphExecutionWorkflow
    from temporalio.client import WorkflowHistory
    from temporalio.contrib.pydantic import pydantic_data_converter
    from temporalio.worker import Replayer

    fixture = Path("tests/fixtures/order_graph_workflow_history.json")
    assert fixture.exists(), f"Missing fixture: {fixture}"
    history = WorkflowHistory.from_json(
        "wf-order-graph-fixture",
        fixture.read_text(encoding="utf-8"),
    )
    assert len(history.events) > 0
    assert history.events[-1].HasField("workflow_execution_completed_event_attributes")
    replayer = Replayer(
        workflows=[OrderGraphExecutionWorkflow],
        data_converter=pydantic_data_converter,
    )
    await replayer.replay_workflow(history)
