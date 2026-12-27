"""External reconciliation service, verification-gated discrepancies, designations, and freshness policies (M03d)."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import (
    CashBalanceProjectionRecord,
    OperationBlockRecord,
    PlanInvalidationRecord,
    PositionDesignationRecord,
    PositionProjectionRecord,
    ReconciliationDiscrepancyRecord,
    ReconciliationEventRecord,
    ReconciliationFreshnessPolicyRecord,
    ReconciliationRunRecord,
    TaxLotRecord,
    VirtualSleeveCashRecord,
    VirtualSleevePositionRecord,
    engine,
)
from .ledger import LedgerEnvironment

IngestionMode = Literal["polling", "streaming", "recovery_check"]
ReconciliationMode = Literal["incremental", "daily", "startup", "pretrade"]
HistoryCompletenessFlag = Literal["complete", "partial", "missing_gap", "unverified"]
DiscrepancySeverity = Literal["info", "warning", "high", "critical"]
ImpactScope = Literal["position", "cash", "lot", "sleeve", "account", "environment"]
DiscrepancyStatus = Literal[
    "open", "evidence_recorded", "acknowledged", "verified_resolved"
]
PositionDesignationKind = Literal["managed", "protected", "unmanaged"]
DecisionType = Literal[
    "order_execution", "rebalance", "risk_report", "analytics", "research"
]

RECONCILIATION_BLOCKED_ERROR_TYPE = "ReconciliationBlockedError"
STALE_DATA_ERROR_TYPE = "StaleDataError"

_DEFAULT_FRESHNESS_LIMITS: dict[DecisionType, int] = {
    "order_execution": 60,
    "rebalance": 300,
    "risk_report": 900,
    "analytics": 3600,
    "research": 86400,
}


class ReconciliationError(ValueError):
    """Base error for reconciliation operations."""


class ReconciliationBlockedError(ReconciliationError):
    """Raised when an operation is blocked by unresolved discrepancies."""


class StaleDataError(ReconciliationError):
    """Raised when snapshot freshness fails the policy for a decision type."""


class DiscrepancyNotFoundError(ReconciliationError):
    """Raised when a referenced discrepancy does not exist in the environment."""


class ReconciliationConflictError(ReconciliationError):
    """Raised when an immutable run or idempotency key conflicts."""


def _parse_utc(raw: str) -> datetime:
    normalized = raw.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        raise ValueError(f"timestamp must include timezone: {raw}")
    return dt.astimezone(UTC)


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _sha256(label: str, *parts: str) -> str:
    joined = label + "\0" + "\0".join(parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def _env_advisory_lock_key(environment: LedgerEnvironment) -> int:
    digest = hashlib.sha256(f"m03d-recon:{environment}".encode()).digest()
    return int.from_bytes(digest[:8], "big", signed=True)


def _load_freshness_limits(
    session: Session, environment: LedgerEnvironment
) -> dict[DecisionType, int]:
    limits = dict(_DEFAULT_FRESHNESS_LIMITS)
    rows = session.scalars(
        select(ReconciliationFreshnessPolicyRecord).where(
            ReconciliationFreshnessPolicyRecord.environment == environment
        )
    ).all()
    for row in rows:
        limits[cast(DecisionType, row.decision_type)] = int(row.max_age_seconds)
    return limits


class ExternalCashDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    ledger_account_id: str = Field(min_length=1, max_length=128)
    currency: str = Field(min_length=3, max_length=3)
    balance: str = Field(min_length=1, max_length=64)


class ExternalPositionDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    ledger_account_id: str = Field(min_length=1, max_length=128)
    instrument_id: str = Field(min_length=1, max_length=128)
    quantity: str = Field(min_length=1, max_length=64)


class ExternalLotDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    ledger_account_id: str = Field(min_length=1, max_length=128)
    instrument_id: str = Field(min_length=1, max_length=128)
    lot_id: str = Field(min_length=1, max_length=128)
    quantity: str = Field(min_length=1, max_length=64)
    has_unknown_basis: bool = False


class ExternalTradeDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    external_trade_id: str = Field(min_length=1, max_length=128)
    ledger_account_id: str = Field(min_length=1, max_length=128)
    instrument_id: str = Field(min_length=1, max_length=128)
    quantity_delta: str = Field(min_length=1, max_length=64)
    executed_at: str


class ExternalBrokerSnapshotDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    source_id: str = Field(min_length=1, max_length=128)
    environment: LedgerEnvironment
    as_of_at: str
    completeness_flag: HistoryCompletenessFlag = "complete"
    cash: list[ExternalCashDTO] = Field(default_factory=list)
    positions: list[ExternalPositionDTO] = Field(default_factory=list)
    lots: list[ExternalLotDTO] = Field(default_factory=list)
    trades: list[ExternalTradeDTO] = Field(default_factory=list)
    covered_scopes: list[str] = Field(default_factory=list)


class PendingPlanRefDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    decision_id: str = Field(min_length=1, max_length=128)
    ledger_account_id: str = Field(min_length=1, max_length=128)
    instrument_ids: list[str] = Field(default_factory=list)
    created_at: str


class ReconciliationPolicyDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    policy_version: str = Field(default="1", min_length=1, max_length=64)
    cash_tolerance: str = Field(default="0.01", min_length=1, max_length=32)
    quantity_tolerance: str = Field(default="0.0001", min_length=1, max_length=32)
    freshness_limits: dict[DecisionType, int] | None = None


class RunReconciliationRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    run_id: str = Field(min_length=1, max_length=128)
    idempotency_key: str = Field(min_length=1, max_length=128)
    mode: ReconciliationMode
    now: str
    snapshot: ExternalBrokerSnapshotDTO
    policy: ReconciliationPolicyDTO = Field(default_factory=ReconciliationPolicyDTO)
    known_external_trade_ids: list[str] = Field(default_factory=list)
    pending_plans: list[PendingPlanRefDTO] = Field(default_factory=list)
    ledger_balanced: bool = True


class DiscrepancyResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    environment: LedgerEnvironment
    discrepancy_id: str
    scope_key: str
    kind: str
    severity: DiscrepancySeverity
    impact_scope: ImpactScope
    status: DiscrepancyStatus
    blocks_operations: bool
    expected_value: str
    actual_value: str
    delta_value: str
    ledger_account_id: str | None
    instrument_id: str | None
    lot_id: str | None
    sleeve_id: str | None
    currency: str | None
    detected_run_id: str
    verified_run_id: str | None
    detected_at: str
    content_hash: str


class ReconciliationRunResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    environment: LedgerEnvironment
    run_id: str
    mode: ReconciliationMode
    source_id: str
    completeness_flag: HistoryCompletenessFlag
    analytics_stale: bool
    blocks_all_execution: bool
    discrepancy_count: int
    resolved_count: int
    invariant_failures: int
    snapshot_hash: str
    run_hash: str
    resolved_discrepancy_ids: list[str]
    still_open_discrepancy_ids: list[str]
    new_discrepancies: list[DiscrepancyResponse]
    plan_invalidation_ids: list[str]


class RecordEvidenceRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    actor_id: str = Field(min_length=1, max_length=128)
    note: str = Field(min_length=1, max_length=512)
    evidence_hash: str | None = Field(default=None, min_length=64, max_length=64)
    acknowledge: bool = False
    recorded_at: str


class SetPositionDesignationRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    designation_id: str = Field(min_length=1, max_length=128)
    ledger_account_id: str = Field(min_length=1, max_length=128)
    instrument_id: str = Field(min_length=1, max_length=128)
    lot_id: str | None = Field(default=None, max_length=128)
    designation_kind: PositionDesignationKind
    protected_quantity: str | None = Field(default=None, max_length=64)
    reason: str = Field(min_length=1, max_length=256)
    set_by: str = Field(min_length=1, max_length=128)
    effective_at: str


class PositionDesignationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    environment: LedgerEnvironment
    designation_id: str
    ledger_account_id: str
    instrument_id: str
    lot_id: str | None
    designation_kind: PositionDesignationKind
    protected_quantity: str | None
    reason: str
    set_by: str
    effective_at: str
    content_hash: str


class PlanInvalidationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    environment: LedgerEnvironment
    invalidation_id: str
    decision_id: str
    triggering_discrepancy_id: str
    external_trade_id: str | None
    reason: str
    invalidated_at: str
    content_hash: str


class OperationBlockResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    environment: LedgerEnvironment
    scope_key: str
    discrepancy_id: str
    severity: DiscrepancySeverity
    impact_scope: ImpactScope
    reason: str
    blocked_since_at: str


class OperationGateRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    scope_key: str = Field(min_length=1, max_length=256)
    decision_type: DecisionType
    snapshot_as_of: str
    now: str


class OperationGateResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    allowed: bool
    blocked_by_discrepancies: list[str]
    freshness_ok: bool
    age_seconds: int
    max_age_seconds: int
    reason: str


class UpsertFreshnessPolicyRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    decision_type: DecisionType
    max_age_seconds: int = Field(gt=0, le=31_536_000)
    policy_version: str = Field(default="1", min_length=1, max_length=64)


class FreshnessPolicyResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    environment: LedgerEnvironment
    decision_type: DecisionType
    max_age_seconds: int
    policy_version: str


class InvariantCheckResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    invariant_name: str
    passed: bool
    scope: ImpactScope
    key: str
    detail: str


class ReconciliationRecoveryInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    environment: LedgerEnvironment
    workflow_run_id: str = Field(min_length=1, max_length=128)
    source_id: str = Field(min_length=1, max_length=128)
    ingestion_mode: IngestionMode
    reconciliation_mode: ReconciliationMode
    decision_type: DecisionType = "order_execution"
    stream_healthy: bool = True
    retry_backoff_seconds: int = Field(default=1, ge=0, le=300)
    now: str | None = Field(default=None, min_length=1, max_length=64)
    snapshot: ExternalBrokerSnapshotDTO
    policy: ReconciliationPolicyDTO = Field(default_factory=ReconciliationPolicyDTO)
    ledger_balanced: bool = True
    known_external_trade_ids: list[str] = Field(default_factory=list)
    pending_plans: list[PendingPlanRefDTO] = Field(default_factory=list)


class ReconciliationRecoveryOutcomeDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    environment: LedgerEnvironment
    run_id: str
    source_id: str
    ingestion_mode: IngestionMode
    outage_isolated: bool
    analytics_stale: bool
    recovery_check_triggered: bool
    blocks_all_execution: bool
    discrepancy_count: int
    resolved_count: int
    plan_invalidation_ids: tuple[str, ...]
    freshness_ok: bool


class OutageIsolationInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    environment: LedgerEnvironment
    source_id: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=1, max_length=256)
    now: str


class FreshnessActivityInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    environment: LedgerEnvironment
    decision_type: DecisionType
    snapshot_as_of: str
    now: str


class FreshnessActivityResultDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    is_fresh: bool
    age_seconds: int
    max_age_seconds: int
    reason: str


def _row_to_disc(row: ReconciliationDiscrepancyRecord) -> DiscrepancyResponse:
    return DiscrepancyResponse(
        environment=cast(LedgerEnvironment, row.environment),
        discrepancy_id=row.discrepancy_id,
        scope_key=row.scope_key,
        kind=row.kind,
        severity=cast(DiscrepancySeverity, row.severity),
        impact_scope=cast(ImpactScope, row.impact_scope),
        status=cast(DiscrepancyStatus, row.status),
        blocks_operations=row.blocks_operations,
        expected_value=row.expected_value_str,
        actual_value=row.actual_value_str,
        delta_value=row.delta_value_str,
        ledger_account_id=row.ledger_account_id,
        instrument_id=row.instrument_id,
        lot_id=row.lot_id,
        sleeve_id=row.sleeve_id,
        currency=row.currency,
        detected_run_id=row.detected_run_id,
        verified_run_id=row.verified_run_id,
        detected_at=_format_utc(row.detected_at),
        content_hash=row.content_hash,
    )


def _rebuild_operation_blocks(session: Session, environment: LedgerEnvironment) -> None:
    session.execute(
        delete(OperationBlockRecord).where(
            OperationBlockRecord.environment == environment
        )
    )
    unresolved = session.scalars(
        select(ReconciliationDiscrepancyRecord).where(
            ReconciliationDiscrepancyRecord.environment == environment,
            ReconciliationDiscrepancyRecord.status != "verified_resolved",
            ReconciliationDiscrepancyRecord.blocks_operations.is_(True),
        )
    ).all()
    by_scope: dict[str, ReconciliationDiscrepancyRecord] = {}
    sev_rank = {"info": 0, "warning": 1, "high": 2, "critical": 3}
    for row in unresolved:
        existing = by_scope.get(row.scope_key)
        if existing is None or sev_rank.get(row.severity, 0) > sev_rank.get(
            existing.severity, 0
        ):
            by_scope[row.scope_key] = row
    for scope_key, row in by_scope.items():
        session.add(
            OperationBlockRecord(
                environment=environment,
                scope_key=scope_key,
                discrepancy_id=row.discrepancy_id,
                severity=row.severity,
                impact_scope=row.impact_scope,
                reason=f"{row.kind}: {row.delta_value_str}",
                blocked_since_at=row.detected_at,
            )
        )


def _build_native_request(
    session: Session,
    environment: LedgerEnvironment,
    req: RunReconciliationRequest,
) -> dict[str, object]:
    freshness = (
        dict(req.policy.freshness_limits)
        if req.policy.freshness_limits is not None
        else _load_freshness_limits(session, environment)
    )
    cash_rows = session.scalars(
        select(CashBalanceProjectionRecord).where(
            CashBalanceProjectionRecord.environment == environment
        )
    ).all()
    pos_rows = session.scalars(
        select(PositionProjectionRecord).where(
            PositionProjectionRecord.environment == environment
        )
    ).all()
    lot_rows = session.scalars(
        select(TaxLotRecord).where(TaxLotRecord.environment == environment)
    ).all()
    vcash_rows = session.scalars(
        select(VirtualSleeveCashRecord).where(
            VirtualSleeveCashRecord.environment == environment
        )
    ).all()
    vpos_rows = session.scalars(
        select(VirtualSleevePositionRecord).where(
            VirtualSleevePositionRecord.environment == environment
        )
    ).all()
    desig_rows = session.scalars(
        select(PositionDesignationRecord)
        .where(PositionDesignationRecord.environment == environment)
        .order_by(PositionDesignationRecord.effective_at.desc())
    ).all()
    existing_disc_rows = session.scalars(
        select(ReconciliationDiscrepancyRecord).where(
            ReconciliationDiscrepancyRecord.environment == environment,
            ReconciliationDiscrepancyRecord.status != "verified_resolved",
        )
    ).all()

    return {
        "run_id": req.run_id,
        "environment": environment,
        "mode": req.mode,
        "now": req.now,
        "policy": {
            "policy_version": req.policy.policy_version,
            "cash_tolerance": req.policy.cash_tolerance,
            "quantity_tolerance": req.policy.quantity_tolerance,
            "freshness_limits": freshness,
        },
        "snapshot": req.snapshot.model_dump(),
        "internal_cash": [
            {
                "ledger_account_id": r.ledger_account_id,
                "currency": r.currency,
                "balance": r.net_balance_str,
                "reserved": "0",
            }
            for r in cash_rows
        ],
        "internal_positions": [
            {
                "ledger_account_id": r.ledger_account_id,
                "instrument_id": r.instrument_id,
                "quantity": r.quantity_str,
                "has_unknown_basis": r.has_unknown_basis,
            }
            for r in pos_rows
        ],
        "internal_lots": [
            {
                "ledger_account_id": r.ledger_account_id,
                "instrument_id": r.instrument_id,
                "lot_id": r.lot_id,
                "quantity": r.quantity_open_str,
                "is_open": r.status == "open",
                "has_unknown_basis": r.hold_flag == "unknown_basis",
            }
            for r in lot_rows
        ],
        "virtual_cash": [
            {
                "ledger_account_id": r.ledger_account_id,
                "sleeve_id": r.sleeve_id,
                "currency": r.currency,
                "balance": r.balance_str,
                "reserved": r.reserved_str,
                "approved_borrowing_limit": "0",
            }
            for r in vcash_rows
        ],
        "virtual_positions": [
            {
                "ledger_account_id": r.ledger_account_id,
                "sleeve_id": r.sleeve_id,
                "instrument_id": r.instrument_id,
                "quantity": r.quantity_str,
            }
            for r in vpos_rows
        ],
        "designations": [
            {
                "environment": d.environment,
                "ledger_account_id": d.ledger_account_id,
                "instrument_id": d.instrument_id,
                "lot_id": d.lot_id,
                "kind": d.designation_kind,
                "protected_quantity": d.protected_quantity_str,
                "reason": d.reason,
            }
            for d in desig_rows
        ],
        "known_external_trade_ids": req.known_external_trade_ids,
        "pending_plans": [p.model_dump() for p in req.pending_plans],
        "existing_discrepancies": [
            {
                "discrepancy_id": d.discrepancy_id,
                "scope_key": d.scope_key,
                "kind": d.kind,
                "severity": d.severity,
                "impact_scope": d.impact_scope,
                "status": d.status,
                "blocks_operations": d.blocks_operations,
                "expected_value": d.expected_value_str,
                "actual_value": d.actual_value_str,
                "delta_value": d.delta_value_str,
                "ledger_account_id": d.ledger_account_id,
                "instrument_id": d.instrument_id,
                "lot_id": d.lot_id,
                "sleeve_id": d.sleeve_id,
                "currency": d.currency,
                "detected_at": _format_utc(d.detected_at),
                "verified_run_id": d.verified_run_id,
                "content_hash": d.content_hash,
            }
            for d in existing_disc_rows
        ],
        "ledger_balanced": req.ledger_balanced,
    }


def run_reconciliation(
    environment: LedgerEnvironment,
    req: RunReconciliationRequest,
    *,
    session: Session | None = None,
) -> ReconciliationRunResponse:
    if req.snapshot.environment != environment:
        raise ReconciliationError(
            f"environment mismatch: expected {environment}, got {req.snapshot.environment}"
        )

    def _exec(sess: Session) -> ReconciliationRunResponse:
        sess.execute(
            text("SELECT pg_advisory_xact_lock(:key)"),
            {"key": _env_advisory_lock_key(environment)},
        )
        existing = sess.scalar(
            select(ReconciliationRunRecord).where(
                ReconciliationRunRecord.environment == environment,
                ReconciliationRunRecord.idempotency_key == req.idempotency_key,
            )
        )
        if existing is not None:
            if json.dumps(existing.request_json, sort_keys=True) != json.dumps(
                req.model_dump(), sort_keys=True
            ):
                raise ReconciliationConflictError(
                    f"idempotency key {req.idempotency_key} already used with a different request payload"
                )
            res_dict = existing.result_json
            disc_rows = sess.scalars(
                select(ReconciliationDiscrepancyRecord).where(
                    ReconciliationDiscrepancyRecord.environment == environment,
                    ReconciliationDiscrepancyRecord.detected_run_id == existing.run_id,
                )
            ).all()
            return ReconciliationRunResponse(
                environment=environment,
                run_id=existing.run_id,
                mode=cast(ReconciliationMode, existing.mode),
                source_id=existing.source_id,
                completeness_flag=cast(
                    HistoryCompletenessFlag, existing.completeness_flag
                ),
                analytics_stale=existing.analytics_stale,
                blocks_all_execution=existing.blocks_all_execution,
                discrepancy_count=existing.discrepancy_count,
                resolved_count=existing.resolved_count,
                invariant_failures=existing.invariant_failures,
                snapshot_hash=existing.snapshot_hash,
                run_hash=existing.run_hash,
                resolved_discrepancy_ids=cast(
                    list[str], res_dict.get("resolved_discrepancy_ids", [])
                ),
                still_open_discrepancy_ids=cast(
                    list[str], res_dict.get("still_open_discrepancy_ids", [])
                ),
                new_discrepancies=[_row_to_disc(d) for d in disc_rows],
                plan_invalidation_ids=[
                    str(inv["invalidation_id"])
                    for inv in cast(
                        list[dict[str, object]], res_dict.get("plan_invalidations", [])
                    )
                ],
            )

        import maxfolio_native

        native_req = _build_native_request(sess, environment, req)
        raw_res = maxfolio_native.reconcile_external_snapshot_json(
            json.dumps(native_req)
        )
        res = cast(dict[str, object], json.loads(raw_res))
        raw_new_discs = cast(list[dict[str, object]], res["new_discrepancies"])
        seen_disc_ids: set[str] = set()
        new_discs: list[dict[str, object]] = []
        for item in raw_new_discs:
            did = str(item["discrepancy_id"])
            if did not in seen_disc_ids:
                seen_disc_ids.add(did)
                new_discs.append(item)
        resolved_ids = cast(list[str], res["resolved_discrepancy_ids"])
        still_open_ids = cast(list[str], res["still_open_discrepancy_ids"])
        invalidations = cast(list[dict[str, object]], res["plan_invalidations"])
        invariants = cast(list[dict[str, object]], res["invariant_results"])
        inv_failures = sum(1 for item in invariants if not item["passed"])
        completed_dt = _parse_utc(req.now)
        as_of_dt = _parse_utc(req.snapshot.as_of_at)

        run_row = ReconciliationRunRecord(
            environment=environment,
            run_id=req.run_id,
            idempotency_key=req.idempotency_key,
            mode=req.mode,
            source_id=req.snapshot.source_id,
            completeness_flag=str(res["completeness_flag"]),
            analytics_stale=bool(res["analytics_stale"]),
            blocks_all_execution=bool(res["blocks_all_execution"]),
            as_of_at=as_of_dt,
            completed_at=completed_dt,
            discrepancy_count=len(new_discs),
            resolved_count=len(resolved_ids),
            invariant_failures=inv_failures,
            snapshot_hash=str(res["snapshot_hash"]),
            run_hash=str(res["run_hash"]),
            policy_version=req.policy.policy_version,
            request_json=req.model_dump(),
            result_json=res,
        )
        sess.add(run_row)
        sess.flush()

        disc_responses: list[DiscrepancyResponse] = []
        for d in new_discs:
            d_row = ReconciliationDiscrepancyRecord(
                environment=environment,
                discrepancy_id=str(d["discrepancy_id"]),
                scope_key=str(d["scope_key"]),
                ledger_account_id=cast(str | None, d.get("ledger_account_id")),
                instrument_id=cast(str | None, d.get("instrument_id")),
                lot_id=cast(str | None, d.get("lot_id")),
                sleeve_id=cast(str | None, d.get("sleeve_id")),
                currency=cast(str | None, d.get("currency")),
                kind=str(d["kind"]),
                severity=str(d["severity"]),
                impact_scope=str(d["impact_scope"]),
                status="open",
                blocks_operations=bool(d["blocks_operations"]),
                expected_value_str=str(d["expected_value"]),
                actual_value_str=str(d["actual_value"]),
                delta_value_str=str(d["delta_value"]),
                detected_run_id=req.run_id,
                verified_run_id=None,
                content_hash=str(d["content_hash"]),
                detected_at=completed_dt,
            )
            sess.add(d_row)
            disc_responses.append(_row_to_disc(d_row))
            sess.add(
                ReconciliationEventRecord(
                    environment=environment,
                    event_id=f"ev-{_sha256('open', req.run_id, d_row.discrepancy_id)[:20]}",
                    discrepancy_id=d_row.discrepancy_id,
                    run_id=req.run_id,
                    event_type="discrepancy_opened",
                    actor_id="reconciliation_engine",
                    note=f"{d_row.kind} on {d_row.scope_key}",
                    evidence_hash=d_row.content_hash,
                    event_json=d,
                    recorded_at=completed_dt,
                )
            )

        for disc_id in resolved_ids:
            existing_disc = sess.get(
                ReconciliationDiscrepancyRecord, (environment, disc_id)
            )
            if existing_disc is not None:
                existing_disc.status = "verified_resolved"
                existing_disc.verified_run_id = req.run_id
                existing_disc.updated_at = completed_dt
                sess.add(
                    ReconciliationEventRecord(
                        environment=environment,
                        event_id=f"ev-{_sha256('res', req.run_id, disc_id)[:20]}",
                        discrepancy_id=disc_id,
                        run_id=req.run_id,
                        event_type="discrepancy_verified_resolved",
                        actor_id="reconciliation_engine",
                        note=f"verified clean by run {req.run_id}",
                        evidence_hash=str(res["run_hash"]),
                        event_json={"verified_run_id": req.run_id},
                        recorded_at=completed_dt,
                    )
                )

        inv_ids: list[str] = []
        for inv in invalidations:
            inv_id = str(inv["invalidation_id"])
            inv_ids.append(inv_id)
            sess.add(
                PlanInvalidationRecord(
                    environment=environment,
                    invalidation_id=inv_id,
                    decision_id=str(inv["decision_id"]),
                    triggering_discrepancy_id=str(inv["triggering_discrepancy_id"]),
                    external_trade_id=cast(str | None, inv.get("external_trade_id")),
                    reason=str(inv["reason"]),
                    invalidated_at=completed_dt,
                    content_hash=str(inv["content_hash"]),
                )
            )
            sess.add(
                ReconciliationEventRecord(
                    environment=environment,
                    event_id=f"ev-{_sha256('inv', req.run_id, inv_id)[:20]}",
                    discrepancy_id=str(inv["triggering_discrepancy_id"]),
                    run_id=req.run_id,
                    event_type="plan_invalidated",
                    actor_id="reconciliation_engine",
                    note=str(inv["reason"]),
                    evidence_hash=str(inv["content_hash"]),
                    event_json=inv,
                    recorded_at=completed_dt,
                )
            )

        sess.flush()
        _rebuild_operation_blocks(sess, environment)
        sess.add(
            ReconciliationEventRecord(
                environment=environment,
                event_id=f"ev-{_sha256('run', req.run_id, str(res['run_hash']))[:20]}",
                discrepancy_id=None,
                run_id=req.run_id,
                event_type="run_completed",
                actor_id="reconciliation_engine",
                note=f"mode={req.mode} completeness={res['completeness_flag']}",
                evidence_hash=str(res["run_hash"]),
                event_json={
                    "discrepancy_count": len(new_discs),
                    "resolved_count": len(resolved_ids),
                    "invariant_failures": inv_failures,
                },
                recorded_at=completed_dt,
            )
        )
        return ReconciliationRunResponse(
            environment=environment,
            run_id=req.run_id,
            mode=req.mode,
            source_id=req.snapshot.source_id,
            completeness_flag=cast(HistoryCompletenessFlag, res["completeness_flag"]),
            analytics_stale=bool(res["analytics_stale"]),
            blocks_all_execution=bool(res["blocks_all_execution"]),
            discrepancy_count=len(new_discs),
            resolved_count=len(resolved_ids),
            invariant_failures=inv_failures,
            snapshot_hash=str(res["snapshot_hash"]),
            run_hash=str(res["run_hash"]),
            resolved_discrepancy_ids=resolved_ids,
            still_open_discrepancy_ids=still_open_ids,
            new_discrepancies=disc_responses,
            plan_invalidation_ids=inv_ids,
        )

    try:
        if session is not None:
            return _exec(session)
        with Session(engine()) as own_session:
            result = _exec(own_session)
            own_session.commit()
            return result
    except IntegrityError as exc:
        from .outcomes import constraint_name

        if constraint_name(exc) == "uq_reconciliation_runs_idempotency":
            raise ReconciliationConflictError(
                f"reconciliation idempotency conflict: {exc}"
            ) from exc
        raise


def record_discrepancy_evidence(
    environment: LedgerEnvironment,
    discrepancy_id: str,
    req: RecordEvidenceRequest,
) -> DiscrepancyResponse:
    """Record evidence or acknowledgement without ever unblocking the discrepancy (A3)."""
    try:
        with Session(engine()) as sess:
            row = sess.scalar(
                select(ReconciliationDiscrepancyRecord)
                .where(
                    ReconciliationDiscrepancyRecord.environment == environment,
                    ReconciliationDiscrepancyRecord.discrepancy_id == discrepancy_id,
                )
                .with_for_update()
            )
            if row is None:
                raise DiscrepancyNotFoundError(
                    f"discrepancy {discrepancy_id} not found in {environment}"
                )
            recorded_dt = _parse_utc(req.recorded_at)
            if row.status != "verified_resolved":
                if req.acknowledge:
                    row.status = "acknowledged"
                elif row.status != "acknowledged":
                    row.status = "evidence_recorded"
                row.updated_at = recorded_dt
            event_type = (
                "discrepancy_acknowledged" if req.acknowledge else "evidence_recorded"
            )
            sess.add(
                ReconciliationEventRecord(
                    environment=environment,
                    event_id=f"ev-{_sha256(event_type, discrepancy_id, req.recorded_at, req.actor_id, req.note, req.evidence_hash or '')[:20]}",
                    discrepancy_id=discrepancy_id,
                    run_id=None,
                    event_type=event_type,
                    actor_id=req.actor_id,
                    note=req.note,
                    evidence_hash=req.evidence_hash,
                    event_json={"acknowledge": req.acknowledge, "note": req.note},
                    recorded_at=recorded_dt,
                )
            )
            sess.commit()
            return _row_to_disc(row)
    except IntegrityError as exc:
        raise ReconciliationConflictError(
            f"conflicting evidence event for {discrepancy_id}: {exc}"
        ) from exc


def set_position_designation(
    environment: LedgerEnvironment,
    req: SetPositionDesignationRequest,
) -> PositionDesignationResponse:
    content_hash = _sha256(
        "designation",
        environment,
        req.designation_id,
        req.ledger_account_id,
        req.instrument_id,
        req.lot_id or "",
        req.designation_kind,
        req.protected_quantity or "",
        req.reason,
        req.set_by,
        req.effective_at,
    )
    eff_dt = _parse_utc(req.effective_at)
    try:
        with Session(engine()) as sess:
            row = PositionDesignationRecord(
                environment=environment,
                designation_id=req.designation_id,
                ledger_account_id=req.ledger_account_id,
                instrument_id=req.instrument_id,
                lot_id=req.lot_id,
                designation_kind=req.designation_kind,
                protected_quantity_str=req.protected_quantity,
                reason=req.reason,
                set_by=req.set_by,
                effective_at=eff_dt,
                content_hash=content_hash,
            )
            sess.add(row)
            sess.add(
                ReconciliationEventRecord(
                    environment=environment,
                    event_id=f"ev-{_sha256('desig', req.designation_id, content_hash)[:20]}",
                    discrepancy_id=None,
                    run_id=None,
                    event_type="designation_set",
                    actor_id=req.set_by,
                    note=f"{req.designation_kind} on {req.ledger_account_id}/{req.instrument_id}",
                    evidence_hash=content_hash,
                    event_json=req.model_dump(),
                    recorded_at=eff_dt,
                )
            )
            sess.commit()
            return PositionDesignationResponse(
                environment=environment,
                designation_id=row.designation_id,
                ledger_account_id=row.ledger_account_id,
                instrument_id=row.instrument_id,
                lot_id=row.lot_id,
                designation_kind=cast(PositionDesignationKind, row.designation_kind),
                protected_quantity=row.protected_quantity_str,
                reason=row.reason,
                set_by=row.set_by,
                effective_at=_format_utc(row.effective_at),
                content_hash=row.content_hash,
            )
    except IntegrityError as exc:
        raise ReconciliationConflictError(
            f"designation {req.designation_id} already exists in {environment}"
        ) from exc


def upsert_freshness_policy(
    environment: LedgerEnvironment,
    req: UpsertFreshnessPolicyRequest,
) -> FreshnessPolicyResponse:
    with Session(engine()) as sess:
        row = ReconciliationFreshnessPolicyRecord(
            environment=environment,
            decision_type=req.decision_type,
            max_age_seconds=req.max_age_seconds,
            policy_version=req.policy_version,
        )
        sess.merge(row)
        sess.commit()
        return FreshnessPolicyResponse(
            environment=environment,
            decision_type=req.decision_type,
            max_age_seconds=req.max_age_seconds,
            policy_version=req.policy_version,
        )


def evaluate_freshness(
    environment: LedgerEnvironment,
    decision_type: DecisionType,
    snapshot_as_of: str,
    now: str,
    *,
    session: Session | None = None,
) -> FreshnessActivityResultDTO:
    def _eval(sess: Session) -> FreshnessActivityResultDTO:
        import maxfolio_native

        limits = _load_freshness_limits(sess, environment)
        policy = {
            "policy_version": "1",
            "cash_tolerance": "0.01",
            "quantity_tolerance": "0.0001",
            "freshness_limits": limits,
        }
        raw = maxfolio_native.evaluate_decision_freshness_json(
            snapshot_as_of, now, json.dumps(policy), decision_type
        )
        parsed = cast(dict[str, object], json.loads(raw))
        return FreshnessActivityResultDTO(
            is_fresh=bool(parsed["is_fresh"]),
            age_seconds=int(cast(int, parsed["age_seconds"])),
            max_age_seconds=int(cast(int, parsed["max_age_seconds"])),
            reason=str(parsed["reason"]),
        )

    if session is not None:
        return _eval(session)
    with Session(engine()) as own_session:
        return _eval(own_session)


def check_operation_gate(
    environment: LedgerEnvironment,
    req: OperationGateRequest,
) -> OperationGateResponse:
    with Session(engine()) as sess:
        import maxfolio_native
        from sqlalchemy import or_

        unresolved = sess.scalars(
            select(ReconciliationDiscrepancyRecord).where(
                ReconciliationDiscrepancyRecord.environment == environment,
                ReconciliationDiscrepancyRecord.status != "verified_resolved",
                ReconciliationDiscrepancyRecord.blocks_operations.is_(True),
                or_(
                    ReconciliationDiscrepancyRecord.scope_key == req.scope_key,
                    ReconciliationDiscrepancyRecord.impact_scope.in_(
                        ("account", "environment")
                    ),
                ),
            )
        ).all()
        disc_payload = [
            {
                "discrepancy_id": d.discrepancy_id,
                "scope_key": d.scope_key,
                "kind": d.kind,
                "severity": d.severity,
                "impact_scope": d.impact_scope,
                "status": d.status,
                "blocks_operations": d.blocks_operations,
                "expected_value": d.expected_value_str,
                "actual_value": d.actual_value_str,
                "delta_value": d.delta_value_str,
                "ledger_account_id": d.ledger_account_id,
                "instrument_id": d.instrument_id,
                "lot_id": d.lot_id,
                "sleeve_id": d.sleeve_id,
                "currency": d.currency,
                "detected_at": _format_utc(d.detected_at),
                "verified_run_id": d.verified_run_id,
                "content_hash": d.content_hash,
            }
            for d in unresolved
        ]
        block = cast(
            dict[str, object],
            json.loads(
                maxfolio_native.evaluate_operation_block_json(
                    json.dumps(disc_payload), req.scope_key
                )
            ),
        )
        fresh = evaluate_freshness(
            environment, req.decision_type, req.snapshot_as_of, req.now, session=sess
        )
        blocked_ids = cast(list[str], block["blocking_discrepancy_ids"])
        allowed = (not bool(block["blocked"])) and fresh.is_fresh
        reason = (
            "allowed"
            if allowed
            else (str(block["reason"]) if block["blocked"] else fresh.reason)
        )
        return OperationGateResponse(
            allowed=allowed,
            blocked_by_discrepancies=blocked_ids,
            freshness_ok=fresh.is_fresh,
            age_seconds=fresh.age_seconds,
            max_age_seconds=fresh.max_age_seconds,
            reason=reason,
        )


def run_continuous_invariants(
    environment: LedgerEnvironment,
    now: str,
    *,
    ledger_balanced: bool = True,
) -> list[InvariantCheckResponse]:
    dummy_req = RunReconciliationRequest(
        run_id="invariant-check",
        idempotency_key="invariant-check",
        mode="incremental",
        now=now,
        snapshot=ExternalBrokerSnapshotDTO(
            source_id="invariant-check",
            environment=environment,
            as_of_at=now,
            completeness_flag="complete",
        ),
        ledger_balanced=ledger_balanced,
    )
    with Session(engine()) as sess:
        import maxfolio_native

        native_req = _build_native_request(sess, environment, dummy_req)
        raw = maxfolio_native.check_financial_invariants_json(json.dumps(native_req))
        parsed = cast(list[dict[str, object]], json.loads(raw))
        return [
            InvariantCheckResponse(
                invariant_name=str(item["invariant_name"]),
                passed=bool(item["passed"]),
                scope=cast(ImpactScope, item["scope"]),
                key=str(item["key"]),
                detail=str(item["detail"]),
            )
            for item in parsed
        ]


def isolate_source_outage(
    session: Session,
    payload: OutageIsolationInputDTO,
) -> None:
    from .scheduler import SourceHealthDTO, set_source_health

    set_source_health(
        session,
        SourceHealthDTO(
            environment=payload.environment,
            source_key=payload.source_id,
            health_state="outage",
            last_error=payload.reason,
            stale_analytics_marked=True,
        ),
        now=payload.now,
        event_id=f"ev-{_sha256('health', payload.source_id, payload.now)[:20]}",
    )
    recorded_dt = _parse_utc(payload.now)
    session.add(
        ReconciliationEventRecord(
            environment=payload.environment,
            event_id=f"ev-{_sha256('outage', payload.source_id, payload.now)[:20]}",
            discrepancy_id=None,
            run_id=None,
            event_type="outage_isolated",
            actor_id="reconciliation_recovery_coordinator",
            note=payload.reason,
            evidence_hash=None,
            event_json={"source_id": payload.source_id, "analytics_stale": True},
            recorded_at=recorded_dt,
        )
    )
    session.add(
        ReconciliationEventRecord(
            environment=payload.environment,
            event_id=f"ev-{_sha256('stale', payload.source_id, payload.now)[:20]}",
            discrepancy_id=None,
            run_id=None,
            event_type="analytics_marked_stale",
            actor_id="reconciliation_recovery_coordinator",
            note=f"source {payload.source_id} isolated due to outage",
            evidence_hash=None,
            event_json={"source_id": payload.source_id},
            recorded_at=recorded_dt,
        )
    )


def list_reconciliation_runs(
    environment: LedgerEnvironment,
) -> list[ReconciliationRunResponse]:
    with Session(engine()) as sess:
        rows = sess.scalars(
            select(ReconciliationRunRecord)
            .where(ReconciliationRunRecord.environment == environment)
            .order_by(ReconciliationRunRecord.completed_at.desc())
        ).all()
        out: list[ReconciliationRunResponse] = []
        for r in rows:
            res_dict = r.result_json
            out.append(
                ReconciliationRunResponse(
                    environment=environment,
                    run_id=r.run_id,
                    mode=cast(ReconciliationMode, r.mode),
                    source_id=r.source_id,
                    completeness_flag=cast(
                        HistoryCompletenessFlag, r.completeness_flag
                    ),
                    analytics_stale=r.analytics_stale,
                    blocks_all_execution=r.blocks_all_execution,
                    discrepancy_count=r.discrepancy_count,
                    resolved_count=r.resolved_count,
                    invariant_failures=r.invariant_failures,
                    snapshot_hash=r.snapshot_hash,
                    run_hash=r.run_hash,
                    resolved_discrepancy_ids=cast(
                        list[str], res_dict.get("resolved_discrepancy_ids", [])
                    ),
                    still_open_discrepancy_ids=cast(
                        list[str], res_dict.get("still_open_discrepancy_ids", [])
                    ),
                    new_discrepancies=[],
                    plan_invalidation_ids=[
                        str(inv["invalidation_id"])
                        for inv in cast(
                            list[dict[str, object]],
                            res_dict.get("plan_invalidations", []),
                        )
                    ],
                )
            )
        return out


def list_discrepancies(
    environment: LedgerEnvironment,
    *,
    status: DiscrepancyStatus | None = None,
    scope_key: str | None = None,
) -> list[DiscrepancyResponse]:
    with Session(engine()) as sess:
        stmt = select(ReconciliationDiscrepancyRecord).where(
            ReconciliationDiscrepancyRecord.environment == environment
        )
        if status is not None:
            stmt = stmt.where(ReconciliationDiscrepancyRecord.status == status)
        if scope_key is not None:
            stmt = stmt.where(ReconciliationDiscrepancyRecord.scope_key == scope_key)
        rows = sess.scalars(
            stmt.order_by(ReconciliationDiscrepancyRecord.detected_at.desc())
        ).all()
        return [_row_to_disc(r) for r in rows]


def list_operation_blocks(
    environment: LedgerEnvironment,
) -> list[OperationBlockResponse]:
    with Session(engine()) as sess:
        rows = sess.scalars(
            select(OperationBlockRecord).where(
                OperationBlockRecord.environment == environment
            )
        ).all()
        return [
            OperationBlockResponse(
                environment=environment,
                scope_key=r.scope_key,
                discrepancy_id=r.discrepancy_id,
                severity=cast(DiscrepancySeverity, r.severity),
                impact_scope=cast(ImpactScope, r.impact_scope),
                reason=r.reason,
                blocked_since_at=_format_utc(r.blocked_since_at),
            )
            for r in rows
        ]


def list_position_designations(
    environment: LedgerEnvironment,
) -> list[PositionDesignationResponse]:
    with Session(engine()) as sess:
        rows = sess.scalars(
            select(PositionDesignationRecord)
            .where(PositionDesignationRecord.environment == environment)
            .order_by(PositionDesignationRecord.effective_at.desc())
        ).all()
        return [
            PositionDesignationResponse(
                environment=environment,
                designation_id=r.designation_id,
                ledger_account_id=r.ledger_account_id,
                instrument_id=r.instrument_id,
                lot_id=r.lot_id,
                designation_kind=cast(PositionDesignationKind, r.designation_kind),
                protected_quantity=r.protected_quantity_str,
                reason=r.reason,
                set_by=r.set_by,
                effective_at=_format_utc(r.effective_at),
                content_hash=r.content_hash,
            )
            for r in rows
        ]


def list_plan_invalidations(
    environment: LedgerEnvironment,
) -> list[PlanInvalidationResponse]:
    with Session(engine()) as sess:
        rows = sess.scalars(
            select(PlanInvalidationRecord)
            .where(PlanInvalidationRecord.environment == environment)
            .order_by(PlanInvalidationRecord.invalidated_at.desc())
        ).all()
        return [
            PlanInvalidationResponse(
                environment=environment,
                invalidation_id=r.invalidation_id,
                decision_id=r.decision_id,
                triggering_discrepancy_id=r.triggering_discrepancy_id,
                external_trade_id=r.external_trade_id,
                reason=r.reason,
                invalidated_at=_format_utc(r.invalidated_at),
                content_hash=r.content_hash,
            )
            for r in rows
        ]
