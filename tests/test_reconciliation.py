"""Differential Decimal oracle, API validation, and Temporal workflow tests for M03d."""

from __future__ import annotations

import json
from decimal import Decimal
from typing import cast

import maxfolio.api as api_mod
import maxfolio_native
import pytest
from fastapi.testclient import TestClient
from maxfolio.reconciliation import (
    DiscrepancyNotFoundError,
    ExternalBrokerSnapshotDTO,
    FreshnessActivityInputDTO,
    FreshnessActivityResultDTO,
    OutageIsolationInputDTO,
    ReconciliationRecoveryInputDTO,
    ReconciliationRunResponse,
)
from maxfolio.workflow import ReconciliationRecoveryWorkflow
from temporalio import activity
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker


def _base_native_payload(
    *,
    env: str = "simulated",
    ext_cash: str = "10000.00",
    int_cash: str = "10000.00",
    ext_qty: str = "100.0000",
    int_qty: str = "100.0000",
    completeness: str = "complete",
    designation_kind: str | None = None,
    protected_qty: str | None = None,
) -> dict[str, object]:
    designations: list[dict[str, object]] = []
    if designation_kind is not None:
        designations.append(
            {
                "environment": env,
                "ledger_account_id": "acct-1",
                "instrument_id": "VTI",
                "lot_id": None,
                "kind": designation_kind,
                "protected_quantity": protected_qty,
                "reason": "test designation",
            }
        )
    return {
        "run_id": "run-diff-1",
        "environment": env,
        "mode": "pretrade",
        "now": "2026-12-27T12:00:00Z",
        "policy": {
            "policy_version": "1",
            "cash_tolerance": "0.01",
            "quantity_tolerance": "0.0001",
            "freshness_limits": {
                "order_execution": 60,
                "rebalance": 300,
                "risk_report": 900,
                "analytics": 3600,
                "research": 86400,
            },
        },
        "snapshot": {
            "source_id": "synth-broker",
            "environment": env,
            "as_of_at": "2026-12-27T11:59:50Z",
            "completeness_flag": completeness,
            "cash": [
                {
                    "ledger_account_id": "acct-1",
                    "currency": "USD",
                    "balance": ext_cash,
                }
            ],
            "positions": [
                {
                    "ledger_account_id": "acct-1",
                    "instrument_id": "VTI",
                    "quantity": ext_qty,
                }
            ],
            "lots": [],
            "trades": [],
            "covered_scopes": [],
        },
        "internal_cash": [
            {
                "ledger_account_id": "acct-1",
                "currency": "USD",
                "balance": int_cash,
                "reserved": "0.00",
            }
        ],
        "internal_positions": [
            {
                "ledger_account_id": "acct-1",
                "instrument_id": "VTI",
                "quantity": int_qty,
                "has_unknown_basis": False,
            }
        ],
        "internal_lots": [],
        "virtual_cash": [
            {
                "ledger_account_id": "acct-1",
                "sleeve_id": "core",
                "currency": "USD",
                "balance": int_cash,
                "reserved": "0.00",
                "approved_borrowing_limit": "0.00",
            }
        ],
        "virtual_positions": [
            {
                "ledger_account_id": "acct-1",
                "sleeve_id": "core",
                "instrument_id": "VTI",
                "quantity": int_qty,
            }
        ],
        "designations": designations,
        "known_external_trade_ids": [],
        "pending_plans": [],
        "existing_discrepancies": [],
        "ledger_balanced": True,
    }


@pytest.mark.parametrize(
    ("ext_cash", "int_cash", "expect_disc"),
    [
        ("10000.00", "10000.00", False),
        ("10000.01", "10000.00", False),
        ("9999.50", "10000.00", True),
        ("10250.75", "10000.00", True),
    ],
)
def test_differential_decimal_oracle_cash_delta(
    ext_cash: str, int_cash: str, expect_disc: bool
) -> None:
    payload = _base_native_payload(ext_cash=ext_cash, int_cash=int_cash)
    raw = maxfolio_native.reconcile_external_snapshot_json(json.dumps(payload))
    res = cast(dict[str, object], json.loads(raw))
    discs = cast(list[dict[str, object]], res["new_discrepancies"])

    oracle_delta = Decimal(ext_cash) - Decimal(int_cash)
    if expect_disc:
        assert len(discs) == 1
        assert Decimal(str(discs[0]["delta_value"])) == oracle_delta
        assert discs[0]["kind"] == "cash_mismatch"
        assert discs[0]["blocks_operations"] is True
    else:
        assert discs == []


def test_native_freshness_and_block_gate_fail_closed() -> None:
    policy_json = json.dumps(
        {
            "policy_version": "1",
            "cash_tolerance": "0.01",
            "quantity_tolerance": "0.0001",
            "freshness_limits": {"order_execution": 60, "analytics": 3600},
        }
    )
    stale = cast(
        dict[str, object],
        json.loads(
            maxfolio_native.evaluate_decision_freshness_json(
                "2026-12-27T11:58:00Z",
                "2026-12-27T12:00:00Z",
                policy_json,
                "order_execution",
            )
        ),
    )
    assert stale["is_fresh"] is False

    fresh = cast(
        dict[str, object],
        json.loads(
            maxfolio_native.evaluate_decision_freshness_json(
                "2026-12-27T11:58:00Z",
                "2026-12-27T12:00:00Z",
                policy_json,
                "analytics",
            )
        ),
    )
    assert fresh["is_fresh"] is True


def test_api_validation_and_error_mapping(monkeypatch: pytest.MonkeyPatch) -> None:
    client = TestClient(api_mod.app)

    # Environment mismatch returns 422
    resp = client.post(
        "/api/v1/reconciliation/simulated/run",
        json={
            "run_id": "r1",
            "idempotency_key": "k1",
            "mode": "pretrade",
            "now": "2026-12-27T12:00:00Z",
            "snapshot": {
                "source_id": "synth",
                "environment": "live",
                "as_of_at": "2026-12-27T11:59:00Z",
            },
        },
    )
    assert resp.status_code == 422

    # Invalid max_age_seconds returns 422
    resp = client.put(
        "/api/v1/reconciliation/simulated/freshness-policies",
        json={"decision_type": "order_execution", "max_age_seconds": 0},
    )
    assert resp.status_code == 422

    # Missing discrepancy returns 404
    def _missing(*_args: object, **_kwargs: object) -> object:
        raise DiscrepancyNotFoundError("not found")

    monkeypatch.setattr(api_mod, "record_discrepancy_evidence", _missing)
    resp = client.post(
        "/api/v1/reconciliation/simulated/discrepancies/disc-missing/evidence",
        json={
            "actor_id": "operator",
            "note": "checked broker portal",
            "recorded_at": "2026-12-27T12:00:00Z",
        },
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_temporal_reconciliation_recovery_workflow_escalates_unhealthy_stream() -> (
    None
):
    isolated_calls: list[OutageIsolationInputDTO] = []
    recon_modes: list[str] = []

    @activity.defn(name="evaluate_freshness_activity")
    async def mock_freshness(
        _payload: FreshnessActivityInputDTO,
    ) -> FreshnessActivityResultDTO:
        return FreshnessActivityResultDTO(
            is_fresh=True,
            age_seconds=5,
            max_age_seconds=60,
            reason="within freshness limit",
        )

    @activity.defn(name="isolate_source_outage_activity")
    async def mock_isolate(payload: OutageIsolationInputDTO) -> bool:
        isolated_calls.append(payload)
        return True

    @activity.defn(name="run_reconciliation_activity")
    async def mock_run(
        payload: ReconciliationRecoveryInputDTO,
    ) -> ReconciliationRunResponse:
        recon_modes.append(payload.ingestion_mode)
        return ReconciliationRunResponse(
            environment=payload.environment,
            run_id=payload.workflow_run_id,
            mode=payload.reconciliation_mode,
            source_id=payload.source_id,
            completeness_flag="complete",
            analytics_stale=False,
            blocks_all_execution=False,
            discrepancy_count=0,
            resolved_count=0,
            invariant_failures=0,
            snapshot_hash="a" * 64,
            run_hash="b" * 64,
            resolved_discrepancy_ids=[],
            still_open_discrepancy_ids=[],
            new_discrepancies=[],
            plan_invalidation_ids=[],
        )

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="test-recon-q",
            workflows=[ReconciliationRecoveryWorkflow],
            activities=[mock_freshness, mock_isolate, mock_run],
        ):
            outcome = await env.client.execute_workflow(
                ReconciliationRecoveryWorkflow.run,
                ReconciliationRecoveryInputDTO(
                    environment="simulated",
                    workflow_run_id="wf-recon-1",
                    source_id="synth-stream",
                    ingestion_mode="streaming",
                    reconciliation_mode="incremental",
                    stream_healthy=False,
                    retry_backoff_seconds=2,
                    snapshot=ExternalBrokerSnapshotDTO(
                        source_id="synth-stream",
                        environment="simulated",
                        as_of_at="2026-12-27T11:59:55Z",
                    ),
                ),
                id="test-wf-recon-1",
                task_queue="test-recon-q",
            )

    assert len(isolated_calls) == 1
    assert isolated_calls[0].source_id == "synth-stream"
    assert recon_modes == ["recovery_check"]
    assert outcome.outage_isolated is True
    assert outcome.recovery_check_triggered is True
    assert outcome.analytics_stale is True
    assert outcome.ingestion_mode == "recovery_check"
    assert outcome.freshness_ok is True


@pytest.mark.asyncio
async def test_temporal_reconciliation_recovery_workflow_healthy_polling() -> None:
    @activity.defn(name="evaluate_freshness_activity")
    async def mock_freshness(
        _payload: FreshnessActivityInputDTO,
    ) -> FreshnessActivityResultDTO:
        return FreshnessActivityResultDTO(
            is_fresh=True,
            age_seconds=2,
            max_age_seconds=60,
            reason="within freshness limit",
        )

    @activity.defn(name="isolate_source_outage_activity")
    async def mock_isolate(_payload: OutageIsolationInputDTO) -> bool:
        raise AssertionError("should not isolate healthy polling source")

    @activity.defn(name="run_reconciliation_activity")
    async def mock_run(
        payload: ReconciliationRecoveryInputDTO,
    ) -> ReconciliationRunResponse:
        assert payload.now is not None and payload.now.strip() != ""
        return ReconciliationRunResponse(
            environment=payload.environment,
            run_id=payload.workflow_run_id,
            mode=payload.reconciliation_mode,
            source_id=payload.source_id,
            completeness_flag="complete",
            analytics_stale=False,
            blocks_all_execution=False,
            discrepancy_count=0,
            resolved_count=0,
            invariant_failures=0,
            snapshot_hash="a" * 64,
            run_hash="b" * 64,
            resolved_discrepancy_ids=[],
            still_open_discrepancy_ids=[],
            new_discrepancies=[],
            plan_invalidation_ids=[],
        )

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="test-recon-poll-q",
            workflows=[ReconciliationRecoveryWorkflow],
            activities=[mock_freshness, mock_isolate, mock_run],
        ):
            outcome = await env.client.execute_workflow(
                ReconciliationRecoveryWorkflow.run,
                ReconciliationRecoveryInputDTO(
                    environment="simulated",
                    workflow_run_id="wf-recon-poll-1",
                    source_id="synth-poll",
                    ingestion_mode="polling",
                    reconciliation_mode="daily",
                    stream_healthy=True,
                    snapshot=ExternalBrokerSnapshotDTO(
                        source_id="synth-poll",
                        environment="simulated",
                        as_of_at="2026-12-27T11:59:55Z",
                    ),
                ),
                id="test-wf-recon-poll-1",
                task_queue="test-recon-poll-q",
            )

    assert outcome.outage_isolated is False
    assert outcome.recovery_check_triggered is False
    assert outcome.analytics_stale is False
    assert outcome.ingestion_mode == "polling"


def test_run_reconciliation_activity_rejects_missing_or_blank_now() -> None:
    from maxfolio.activities import run_reconciliation_activity
    from temporalio.exceptions import ApplicationError

    for bad_now in (None, "   "):
        payload = ReconciliationRecoveryInputDTO(
            environment="simulated",
            workflow_run_id="wf-bad-now",
            source_id="synth",
            ingestion_mode="polling",
            reconciliation_mode="incremental",
            now=bad_now,
            snapshot=ExternalBrokerSnapshotDTO(
                source_id="synth",
                environment="simulated",
                as_of_at="2026-12-27T11:59:55Z",
            ),
        )
        with pytest.raises(ApplicationError, match="deterministic workflow"):
            run_reconciliation_activity(payload)


def test_api_conflict_and_value_error_mappings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from maxfolio.reconciliation import ReconciliationConflictError

    client = TestClient(api_mod.app)

    def _conflict(*_args: object, **_kwargs: object) -> object:
        raise ReconciliationConflictError("conflict")

    def _bad_val(*_args: object, **_kwargs: object) -> object:
        raise ValueError("invalid")

    monkeypatch.setattr(api_mod, "run_reconciliation", _conflict)
    resp = client.post(
        "/api/v1/reconciliation/simulated/run",
        json={
            "run_id": "r1",
            "idempotency_key": "k1",
            "mode": "pretrade",
            "now": "2026-12-27T12:00:00Z",
            "snapshot": {
                "source_id": "synth",
                "environment": "simulated",
                "as_of_at": "2026-12-27T11:59:00Z",
            },
        },
    )
    assert resp.status_code == 409

    monkeypatch.setattr(api_mod, "record_discrepancy_evidence", _conflict)
    resp = client.post(
        "/api/v1/reconciliation/simulated/discrepancies/disc-1/evidence",
        json={
            "actor_id": "operator",
            "note": "dup",
            "recorded_at": "2026-12-27T12:00:00Z",
        },
    )
    assert resp.status_code == 409

    monkeypatch.setattr(api_mod, "record_discrepancy_evidence", _bad_val)
    resp = client.post(
        "/api/v1/reconciliation/simulated/discrepancies/disc-1/evidence",
        json={
            "actor_id": "operator",
            "note": "bad",
            "recorded_at": "2026-12-27T12:00:00Z",
        },
    )
    assert resp.status_code == 422

    monkeypatch.setattr(api_mod, "set_position_designation", _conflict)
    resp = client.post(
        "/api/v1/reconciliation/simulated/designations",
        json={
            "designation_id": "des-1",
            "ledger_account_id": "acct-1",
            "instrument_id": "VTI",
            "designation_kind": "protected",
            "reason": "core",
            "set_by": "operator",
            "effective_at": "2026-12-27T12:00:00Z",
        },
    )
    assert resp.status_code == 409

    monkeypatch.setattr(api_mod, "set_position_designation", _bad_val)
    resp = client.post(
        "/api/v1/reconciliation/simulated/designations",
        json={
            "designation_id": "des-2",
            "ledger_account_id": "acct-1",
            "instrument_id": "VTI",
            "designation_kind": "protected",
            "reason": "core",
            "set_by": "operator",
            "effective_at": "2026-12-27T12:00:00Z",
        },
    )
    assert resp.status_code == 422

    monkeypatch.setattr(api_mod, "check_operation_gate", _bad_val)
    resp = client.post(
        "/api/v1/reconciliation/simulated/gate",
        json={
            "scope_key": "position:acct-1:VTI",
            "decision_type": "order_execution",
            "snapshot_as_of": "2026-12-27T11:59:00Z",
            "now": "2026-12-27T12:00:00Z",
        },
    )
    assert resp.status_code == 422

    monkeypatch.setattr(api_mod, "upsert_freshness_policy", _bad_val)
    resp = client.put(
        "/api/v1/reconciliation/simulated/freshness-policies",
        json={"decision_type": "order_execution", "max_age_seconds": 60},
    )
    assert resp.status_code == 422

    monkeypatch.setattr(api_mod, "run_continuous_invariants", _bad_val)
    resp = client.get(
        "/api/v1/reconciliation/simulated/invariants?now=2026-12-27T12:00:00Z"
    )
    assert resp.status_code == 422
