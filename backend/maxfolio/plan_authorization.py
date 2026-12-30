"""Service layer and Pydantic v2 contracts for M10a immutable plan authorization."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Literal, cast
from uuid import uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.db import (
    IntentionConsolidationRunRecord,
    PlanApprovalRecord,
    PlanApprovalRevocationRecord,
    PlanAuthorizationEvaluationRecord,
)
from maxfolio.observability import list_emergency_stops

EnvironmentLiteral = Literal["research", "simulated", "shadow", "live"]
ApprovalKindLiteral = Literal[
    "manual_plan", "paper_auto", "live_explicit", "research_promotion"
]
AuthorizationPrecedenceLiteral = Literal[
    "emergency_stop",
    "approval_integrity",
    "compliance",
    "risk_veto",
    "protected_asset",
    "cash_only_and_funding",
    "market_data_freshness",
    "exchange_schedule",
    "limits_and_anomalies",
]


class PlanAuthorizationError(Exception):
    """Raised when plan authorization input or native evaluation fails."""


class PlanApprovalConflictError(Exception):
    """Raised when an approval_id already exists with different immutable fields."""


class PlanApprovalNotFoundError(Exception):
    """Raised when a referenced plan approval cannot be found."""


class PlanAuthorizationNotFoundError(Exception):
    """Raised when a persisted authorization evaluation cannot be found."""


def _parse_utc(raw: str) -> datetime:
    normalized = raw.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _format_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


class AuthorizationPolicyDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_version: str = Field(min_length=1, max_length=64)
    cash_only_mode: bool = True
    protected_symbols: list[str] = Field(default_factory=list)
    protected_instrument_ids: list[str] = Field(default_factory=list)
    max_price_age_s: int = Field(default=300, ge=0, le=86_400)
    max_future_skew_s: int = Field(default=5, ge=0, le=300)
    max_price_jump_bps: int = Field(default=200, ge=0, le=10_000)
    max_order_notional: str = Field(default="25000.00", min_length=1, max_length=64)
    max_plan_turnover_notional: str = Field(
        default="50000.00", min_length=1, max_length=64
    )
    max_order_count: int = Field(default=25, ge=0, le=1000)
    require_open_exchange_session: bool = True
    allow_early_close_session: bool = True
    early_close_cutoff_buffer_s: int = Field(default=900, ge=0, le=86_400)
    require_preclearance: bool = True
    require_explicit_live_approval: bool = True


class IssuePlanApprovalRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_id: str = Field(
        default_factory=lambda: f"apr-{uuid4().hex[:16]}", min_length=1, max_length=128
    )
    plan_hash: str = Field(min_length=1, max_length=128)
    policy_version: str = Field(min_length=1, max_length=64)
    policy_hash: str = Field(min_length=1, max_length=128)
    environment: EnvironmentLiteral = "simulated"
    account_id: str = Field(min_length=1, max_length=128)
    approved_by: str = Field(min_length=1, max_length=128)
    approval_kind: ApprovalKindLiteral = "manual_plan"
    approved_at: str = Field(min_length=1, max_length=64)
    expires_at: str = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def _validate_window(self) -> IssuePlanApprovalRequestDTO:
        if _parse_utc(self.expires_at) <= _parse_utc(self.approved_at):
            raise ValueError("expires_at must be strictly after approved_at")
        return self


class RevokePlanApprovalRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revocation_id: str = Field(
        default_factory=lambda: f"rev-{uuid4().hex[:16]}", min_length=1, max_length=128
    )
    revoked_by: str = Field(min_length=1, max_length=128)
    reason: str = Field(min_length=1, max_length=512)
    revoked_at: str = Field(min_length=1, max_length=64)

    @field_validator("revoked_at")
    @classmethod
    def _validate_revoked_at(cls, v: str) -> str:
        _parse_utc(v)
        return v


class PlanApprovalDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_id: str
    plan_hash: str
    policy_version: str
    policy_hash: str
    environment: EnvironmentLiteral
    account_id: str
    approved_by: str
    approval_kind: ApprovalKindLiteral
    approved_at: str
    expires_at: str
    revoked: bool
    revoked_reason: str | None = None
    created_at: str


class PlanOrderQuoteFreshnessDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: str = Field(min_length=1, max_length=128)
    quote_price: str = Field(min_length=1, max_length=64)
    quote_as_of: str | None = None


class SessionWindowDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["pre_market", "regular", "after_hours", "auction", "extended"] = (
        "regular"
    )
    open_utc: str
    close_utc: str


class CalendarDayEntryDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["open", "early_close", "holiday", "weekend", "exceptional_closure"]
    sessions: list[SessionWindowDTO] = Field(default_factory=list)
    settlement_cutoff_utc: str | None = None
    reason: str | None = None


class ExchangeSessionInputDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trading_date: str = Field(min_length=10, max_length=10)
    day_entry: CalendarDayEntryDTO
    session_kind: Literal[
        "pre_market", "regular", "after_hours", "auction", "extended"
    ] = "regular"


class BalanceBucketsInputDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    settled_cash: str = Field(min_length=1, max_length=64)
    open_order_reserved: str = Field(default="0", min_length=1, max_length=64)
    margin_debt: str = Field(default="0", min_length=1, max_length=64)
    cash_reserve: str = Field(default="0", min_length=1, max_length=64)
    native_currency: str = Field(default="USD", min_length=3, max_length=3)
    base_currency: str = Field(default="USD", min_length=3, max_length=3)
    native_amount: str | None = None
    fx_rate_to_base: str | None = "1"
    fx_as_of: str | None = None


class AuthorizePlanRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authorization_id: str = Field(
        default_factory=lambda: f"auth-{uuid4().hex[:16]}", min_length=1, max_length=128
    )
    consolidation_id: str = Field(min_length=1, max_length=128)
    plan_hash: str = Field(min_length=1, max_length=128)
    environment: EnvironmentLiteral = "simulated"
    execution_mode: str = Field(default="local_simulation", min_length=1, max_length=64)
    account_id: str = Field(min_length=1, max_length=128)
    evaluated_at: str = Field(min_length=1, max_length=64)
    approval_id: str | None = Field(default=None, max_length=128)
    orders: list[dict[str, object]] = Field(default_factory=list)
    selected_candidate_is_do_nothing: bool = False
    policy: AuthorizationPolicyDTO
    balance_buckets: BalanceBucketsInputDTO
    quote_freshness: list[PlanOrderQuoteFreshnessDTO] = Field(default_factory=list)
    exchange_session: ExchangeSessionInputDTO | None = None
    capability_gate_request: dict[str, object] | None = None
    preclearance_granted: bool = False
    risk_engine_veto: bool = False
    risk_engine_veto_reason: str | None = None

    @field_validator("evaluated_at")
    @classmethod
    def _validate_evaluated_at(cls, v: str) -> str:
        _parse_utc(v)
        return v


class AuthorizationRefusalDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    precedence: AuthorizationPrecedenceLiteral
    requirement_id: str
    instrument_id: str | None = None
    message: str


class ManualPlanExportManifestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str
    authorization_id: str
    consolidation_id: str
    plan_hash: str
    policy_version: str
    policy_hash: str
    environment: EnvironmentLiteral
    account_id: str
    evaluated_at: str
    orders: list[dict[str, object]]
    export_hash: str


class PlanAuthorizationVerdictDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authorized: bool
    authorization_id: str
    plan_hash: str
    policy_version: str
    policy_hash: str
    environment: EnvironmentLiteral
    account_id: str
    evaluated_at: str
    refusal_codes: list[str]
    refusals: list[AuthorizationRefusalDTO]
    spendable_cash: str | None = None
    total_buy_notional: str
    total_turnover_notional: str
    manual_export: ManualPlanExportManifestDTO | None = None


class PlanAuthorizationSummaryDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authorization_id: str
    consolidation_id: str
    plan_hash: str
    approval_id: str | None = None
    policy_version: str
    policy_hash: str
    environment: EnvironmentLiteral
    account_id: str
    authorized: bool
    refusal_codes: list[str]
    created_at: str


def compute_policy_hash(policy: AuthorizationPolicyDTO) -> str:
    try:
        import maxfolio_native

        return str(
            maxfolio_native.compute_authorization_policy_hash_json(
                json.dumps(policy.model_dump(mode="json"))
            )
        )
    except Exception as exc:
        raise PlanAuthorizationError(
            f"failed to compute authorization policy hash: {exc}"
        ) from exc


def _approval_to_dto(
    row: PlanApprovalRecord, revocation: PlanApprovalRevocationRecord | None
) -> PlanApprovalDTO:
    return PlanApprovalDTO(
        approval_id=row.approval_id,
        plan_hash=row.plan_hash,
        policy_version=row.policy_version,
        policy_hash=row.policy_hash,
        environment=cast(EnvironmentLiteral, row.environment),
        account_id=row.account_id,
        approved_by=row.approved_by,
        approval_kind=cast(ApprovalKindLiteral, row.approval_kind),
        approved_at=_format_utc(row.approved_at),
        expires_at=_format_utc(row.expires_at),
        revoked=revocation is not None,
        revoked_reason=revocation.reason if revocation is not None else None,
        created_at=_format_utc(row.created_at),
    )


def issue_plan_approval(
    session: Session, req: IssuePlanApprovalRequestDTO
) -> PlanApprovalDTO:
    approved_at = _parse_utc(req.approved_at)
    expires_at = _parse_utc(req.expires_at)
    existing = session.get(PlanApprovalRecord, req.approval_id)
    if existing is not None:
        same = (
            existing.plan_hash == req.plan_hash
            and existing.policy_version == req.policy_version
            and existing.policy_hash == req.policy_hash
            and existing.environment == req.environment
            and existing.account_id == req.account_id
            and existing.approved_by == req.approved_by
            and existing.approval_kind == req.approval_kind
            and existing.approved_at == approved_at
            and existing.expires_at == expires_at
        )
        if not same:
            raise PlanApprovalConflictError(
                f"approval_id {req.approval_id!r} already exists with different immutable payload"
            )
        rev = session.scalars(
            select(PlanApprovalRevocationRecord).where(
                PlanApprovalRevocationRecord.approval_id == req.approval_id
            )
        ).first()
        return _approval_to_dto(existing, rev)

    row = PlanApprovalRecord(
        approval_id=req.approval_id,
        plan_hash=req.plan_hash,
        policy_version=req.policy_version,
        policy_hash=req.policy_hash,
        environment=req.environment,
        account_id=req.account_id,
        approved_by=req.approved_by,
        approval_kind=req.approval_kind,
        approved_at=approved_at,
        expires_at=expires_at,
        created_at=datetime.now(UTC),
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        existing_after = session.get(PlanApprovalRecord, req.approval_id)
        if existing_after is not None:
            same_after = (
                existing_after.plan_hash == req.plan_hash
                and existing_after.policy_version == req.policy_version
                and existing_after.policy_hash == req.policy_hash
                and existing_after.environment == req.environment
                and existing_after.account_id == req.account_id
                and existing_after.approved_by == req.approved_by
                and existing_after.approval_kind == req.approval_kind
                and existing_after.approved_at == approved_at
                and existing_after.expires_at == expires_at
            )
            if same_after:
                rev = session.scalars(
                    select(PlanApprovalRevocationRecord).where(
                        PlanApprovalRevocationRecord.approval_id == req.approval_id
                    )
                ).first()
                return _approval_to_dto(existing_after, rev)
        raise PlanApprovalConflictError(
            f"approval_id {req.approval_id!r} conflicts with an existing immutable approval"
        ) from exc
    return _approval_to_dto(row, None)


def revoke_plan_approval(
    session: Session, approval_id: str, req: RevokePlanApprovalRequestDTO
) -> PlanApprovalDTO:
    row = session.get(PlanApprovalRecord, approval_id)
    if row is None:
        raise PlanApprovalNotFoundError(f"approval {approval_id!r} not found")

    existing_rev = session.scalars(
        select(PlanApprovalRevocationRecord).where(
            PlanApprovalRevocationRecord.approval_id == approval_id
        )
    ).first()
    if existing_rev is not None:
        return _approval_to_dto(row, existing_rev)

    rev_ts = _parse_utc(req.revoked_at)
    approved_at_utc = (
        row.approved_at.replace(tzinfo=UTC)
        if row.approved_at.tzinfo is None
        else row.approved_at.astimezone(UTC)
    )
    if rev_ts <= approved_at_utc:
        raise PlanAuthorizationError("revoked_at must be strictly after approved_at")
    rev = PlanApprovalRevocationRecord(
        revocation_id=req.revocation_id,
        approval_id=approval_id,
        revoked_by=req.revoked_by,
        reason=req.reason,
        revoked_at=rev_ts,
    )
    try:
        with session.begin_nested():
            session.add(rev)
            session.flush()
    except IntegrityError as exc:
        existing_after = session.scalars(
            select(PlanApprovalRevocationRecord).where(
                PlanApprovalRevocationRecord.approval_id == approval_id
            )
        ).first()
        if existing_after is not None:
            return _approval_to_dto(row, existing_after)
        raise PlanApprovalConflictError(
            f"revocation_id {req.revocation_id!r} conflicts with an existing revocation"
        ) from exc
    return _approval_to_dto(row, rev)


def list_plan_approvals(session: Session, *, limit: int = 50) -> list[PlanApprovalDTO]:
    stmt = (
        select(PlanApprovalRecord)
        .order_by(
            PlanApprovalRecord.created_at.desc(),
            PlanApprovalRecord.approval_id.desc(),
        )
        .limit(max(1, min(limit, 200)))
    )
    rows = session.scalars(stmt).all()
    if not rows:
        return []
    approval_ids = [r.approval_id for r in rows]
    rev_rows = session.scalars(
        select(PlanApprovalRevocationRecord).where(
            PlanApprovalRevocationRecord.approval_id.in_(approval_ids)
        )
    ).all()
    rev_map = {rev.approval_id: rev for rev in rev_rows}
    return [_approval_to_dto(r, rev_map.get(r.approval_id)) for r in rows]


def authorize_plan(
    session: Session, req: AuthorizePlanRequestDTO
) -> PlanAuthorizationVerdictDTO:
    # Fail closed: require a persisted consolidation run matching hash, env, and account.
    cons = session.get(IntentionConsolidationRunRecord, req.consolidation_id)
    if cons is None:
        raise PlanAuthorizationError(
            f"consolidation run {req.consolidation_id!r} not found"
        )
    if cons.plan_hash != req.plan_hash:
        raise PlanAuthorizationError(
            f"plan_hash mismatch for consolidation {req.consolidation_id!r}: "
            f"expected {cons.plan_hash}, got {req.plan_hash}"
        )
    if cons.environment != req.environment or cons.account_id != req.account_id:
        raise PlanAuthorizationError(
            f"scope mismatch for consolidation {req.consolidation_id!r}: "
            f"expected {cons.environment}/{cons.account_id}, got {req.environment}/{req.account_id}"
        )

    evaluated_at_dt = _parse_utc(req.evaluated_at)
    evaluated_at_str = _format_utc(evaluated_at_dt)

    # Always read persisted emergency stop latches directly from Postgres (Q165)
    stops_by_scope = {s.scope: s.active for s in list_emergency_stops(session)}
    global_stop_active = bool(stops_by_scope.get("global", False))
    env_stop_active = bool(stops_by_scope.get(req.environment, False))

    approval_payload: dict[str, object] | None = None
    approval_revoked = False
    if req.approval_id is not None:
        appr_row = session.get(PlanApprovalRecord, req.approval_id)
        if appr_row is not None:
            rev = session.scalars(
                select(PlanApprovalRevocationRecord).where(
                    PlanApprovalRevocationRecord.approval_id == req.approval_id
                )
            ).first()
            approval_revoked = rev is not None
            approval_payload = {
                "approval_id": appr_row.approval_id,
                "plan_hash": appr_row.plan_hash,
                "policy_version": appr_row.policy_version,
                "policy_hash": appr_row.policy_hash,
                "environment": appr_row.environment,
                "account_id": appr_row.account_id,
                "approved_by": appr_row.approved_by,
                "approval_kind": appr_row.approval_kind,
                "approved_at": _format_utc(appr_row.approved_at),
                "expires_at": _format_utc(appr_row.expires_at),
            }

    buckets = req.balance_buckets.model_dump(mode="json")
    # Rust BalanceBuckets requires native_amount; default omitted values to settled_cash.
    if buckets.get("native_amount") is None:
        buckets["native_amount"] = req.balance_buckets.settled_cash

    rust_request: dict[str, object] = {
        "authorization_id": req.authorization_id,
        "consolidation_id": req.consolidation_id,
        "plan_hash": req.plan_hash,
        "environment": req.environment,
        "execution_mode": req.execution_mode,
        "account_id": req.account_id,
        "evaluated_at": evaluated_at_str,
        "orders": req.orders,
        "selected_candidate_is_do_nothing": req.selected_candidate_is_do_nothing,
        "approval": approval_payload,
        "approval_revoked": approval_revoked,
        "policy": req.policy.model_dump(mode="json"),
        "global_stop_active": global_stop_active,
        "environment_stop_active": env_stop_active,
        "balance_buckets": buckets,
        "quote_freshness": [q.model_dump(mode="json") for q in req.quote_freshness],
        "exchange_session": (
            req.exchange_session.model_dump(mode="json")
            if req.exchange_session is not None
            else None
        ),
        "capability_gate_request": req.capability_gate_request,
        "preclearance_granted": req.preclearance_granted,
        "risk_engine_veto": req.risk_engine_veto,
        "risk_engine_veto_reason": req.risk_engine_veto_reason,
    }

    try:
        import maxfolio_native

        raw_verdict = maxfolio_native.evaluate_plan_authorization_json(
            json.dumps(rust_request)
        )
        verdict = PlanAuthorizationVerdictDTO.model_validate(json.loads(raw_verdict))
    except (ValueError, ValidationError) as exc:
        raise PlanAuthorizationError(f"plan authorization failed: {exc}") from exc
    except Exception as exc:
        raise PlanAuthorizationError(f"plan authorization failed: {exc}") from exc

    record = PlanAuthorizationEvaluationRecord(
        authorization_id=verdict.authorization_id,
        consolidation_id=req.consolidation_id,
        plan_hash=verdict.plan_hash,
        approval_id=req.approval_id,
        policy_version=verdict.policy_version,
        policy_hash=verdict.policy_hash,
        environment=verdict.environment,
        account_id=verdict.account_id,
        authorized=verdict.authorized,
        refusal_codes=verdict.refusal_codes,
        request_payload=req.model_dump(mode="json"),
        verdict_payload=verdict.model_dump(mode="json"),
        export_manifest=(
            verdict.manual_export.model_dump(mode="json")
            if verdict.manual_export is not None
            else None
        ),
        created_at=datetime.now(UTC),
    )
    try:
        with session.begin_nested():
            session.add(record)
            session.flush()
    except IntegrityError as exc:
        raise PlanAuthorizationError(
            f"authorization_id {verdict.authorization_id!r} already exists"
        ) from exc
    return verdict


def list_plan_authorizations(
    session: Session, *, limit: int = 50
) -> list[PlanAuthorizationSummaryDTO]:
    stmt = (
        select(PlanAuthorizationEvaluationRecord)
        .order_by(
            PlanAuthorizationEvaluationRecord.created_at.desc(),
            PlanAuthorizationEvaluationRecord.authorization_id.desc(),
        )
        .limit(max(1, min(limit, 200)))
    )
    rows = session.scalars(stmt).all()
    return [
        PlanAuthorizationSummaryDTO(
            authorization_id=r.authorization_id,
            consolidation_id=r.consolidation_id,
            plan_hash=r.plan_hash,
            approval_id=r.approval_id,
            policy_version=r.policy_version,
            policy_hash=r.policy_hash,
            environment=cast(EnvironmentLiteral, r.environment),
            account_id=r.account_id,
            authorized=bool(r.authorized),
            refusal_codes=list(r.refusal_codes),
            created_at=_format_utc(r.created_at),
        )
        for r in rows
    ]


def get_plan_authorization(
    session: Session, authorization_id: str
) -> PlanAuthorizationVerdictDTO:
    row = session.get(PlanAuthorizationEvaluationRecord, authorization_id)
    if row is None:
        raise PlanAuthorizationNotFoundError(
            f"plan authorization {authorization_id!r} not found"
        )
    try:
        return PlanAuthorizationVerdictDTO.model_validate(row.verdict_payload)
    except ValidationError as exc:
        raise PlanAuthorizationError(
            f"persisted verdict invalid for {authorization_id!r}: {exc}"
        ) from exc
