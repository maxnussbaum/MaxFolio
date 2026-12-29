"""Provider policy validation, template loading, source sanitization,
adapter version pinning, health/outage persistence, and contract fixture replay
(`M08b`, `Q108`-`Q110`, `Q115`, `Q120`-`Q125`, `Q129`-`Q136`, ADR 016, ADR 023).
"""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal, cast
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import (
    AccountRecord,
    ProviderAccountHealthRecord,
    ProviderAdapterPinRecord,
    ProviderPolicyEvaluationRecord,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
PROVIDER_TEMPLATES_PATH = (
    REPO_ROOT / "config" / "providers" / "provider_templates_v1.toml"
)
CONTRACT_FIXTURES_PATH = (
    REPO_ROOT / "tests" / "fixtures" / "providers" / "contract_fixtures_v1.json"
)

ProviderOperationName = Literal[
    "read_positions",
    "read_lots",
    "read_balances",
    "submit_order",
    "cancel_order",
    "liquidate",
    "bank_transfer",
    "deposit",
    "withdraw",
    "margin_borrow",
]
ProviderDecisionTypeName = Literal[
    "rebalance", "tax_lot_selection", "reporting", "risk_check"
]
RequestPriorityName = Literal["critical", "high", "normal", "low"]

ALL_PROVIDER_OPERATIONS: tuple[ProviderOperationName, ...] = (
    "read_positions",
    "read_lots",
    "read_balances",
    "submit_order",
    "cancel_order",
    "liquidate",
    "bank_transfer",
    "deposit",
    "withdraw",
    "margin_borrow",
)

# Strict allowlist for permitted source-record keys (Q129).
_PERMITTED_SOURCE_KEYS: frozenset[str] = frozenset(
    {
        "schema_version",
        "record_type",
        "account_id",
        "provider_id",
        "symbol",
        "quantity",
        "price",
        "amount",
        "currency",
        "native_currency",
        "base_currency",
        "native_amount",
        "fx_rate_to_base",
        "fx_as_of",
        "settled_cash",
        "open_order_reserved",
        "margin_debt",
        "cash_reserve",
        "as_of",
        "designation",
        "external_tx_id",
        "trade_date",
        "is_synthetic",
    }
)
_DECIMAL_SOURCE_KEYS: frozenset[str] = frozenset(
    {
        "quantity",
        "price",
        "amount",
        "native_amount",
        "fx_rate_to_base",
        "settled_cash",
        "open_order_reserved",
        "margin_debt",
        "cash_reserve",
    }
)
_SECRET_KEY_PATTERN = re.compile(
    r"(secret|token|password|api_?key|authorization|ssn|tax_?id|routing|account_?number|cookie|session)",
    re.IGNORECASE,
)


class ProviderPolicyError(ValueError):
    """Base error for provider policy service failures."""


class ProviderPolicyNotFoundError(ProviderPolicyError):
    """Raised when an account or template cannot be found."""


class ProviderPolicyValidationError(ProviderPolicyError):
    """Raised when a policy request or fixture replay gate fails."""


class ProviderTemplateEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider_id: str
    adapter_version: str
    display_name: str
    read_only: bool
    allowed_environments: list[str]
    sync_modes: list[str]
    granted_operations: list[ProviderOperationName]
    required_balance_buckets: list[str]
    supports_historical_fx: bool
    requests_per_minute: int = Field(ge=0)
    burst_limit: int = Field(ge=0)
    critical_reserve: int = Field(ge=0)
    max_age_rebalance_s: int = Field(ge=0)
    max_age_tax_lot_selection_s: int = Field(ge=0)
    max_age_reporting_s: int = Field(ge=0)
    max_age_risk_check_s: int = Field(ge=0)
    summary: str

    def max_age_for_decision(self, decision_type: ProviderDecisionTypeName) -> int:
        if decision_type == "rebalance":
            return self.max_age_rebalance_s
        if decision_type == "tax_lot_selection":
            return self.max_age_tax_lot_selection_s
        if decision_type == "risk_check":
            return self.max_age_risk_check_s
        return self.max_age_reporting_s


class ProviderTemplatePackResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str
    pack_id: str
    version: str
    effective_date: str
    provenance_source: str
    description: str
    is_synthetic: bool
    content_hash: str
    providers: list[ProviderTemplateEntry]


class SanitizedSourceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str
    content_hash: str
    record: dict[str, object]
    stripped_keys: list[str]


class BalanceBucketsInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    settled_cash: str
    open_order_reserved: str = "0.00"
    margin_debt: str = "0.00"
    cash_reserve: str = "0.00"
    native_currency: str = "USD"
    base_currency: str = "USD"
    native_amount: str | None = None
    fx_rate_to_base: str | None = None
    fx_as_of: str | None = None


class PolicyRefusalReasonDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str
    message: str
    requirement_id: str


class AdapterPinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider_id: str | None = None
    pinned_by: str = Field(default="operator", min_length=1, max_length=128)


class AdapterPinDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    pin_id: str
    account_id: str
    provider_id: str
    pinned_version: str
    template_pack_hash: str
    pinned_by: str
    fixture_replay_hash: str
    pinned_at: str


class ProviderHealthUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    outage_active: bool = False
    outage_reason: str | None = Field(default=None, max_length=512)
    last_lots_as_of: str | None = None
    revoked_operations: list[ProviderOperationName] = Field(default_factory=list)
    rate_limit_used: int = Field(default=0, ge=0)


class ProviderHealthDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    account_id: str
    provider_id: str
    outage_active: bool
    outage_reason: str | None
    last_lots_as_of: str | None
    stale_analytics: bool
    revoked_operations: list[str]
    rate_limit_used: int
    rate_limit_max: int
    rate_limit_critical_reserve: int
    updated_at: str


class ProviderPolicyEvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    operation: ProviderOperationName
    decision_type: ProviderDecisionTypeName = "rebalance"
    requested_environment: str | None = None
    priority: RequestPriorityName = "normal"
    lots_age_s: int | None = None
    balance_buckets: BalanceBucketsInput | None = None
    raw_source_record: dict[str, object] | None = None


class ProviderPolicyEvaluationDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    evaluation_id: str
    account_id: str
    provider_id: str
    template_version: str
    pinned_version: str | None
    operation: str
    decision_type: str
    allowed: bool
    stale_analytics: bool
    refusal_codes: list[str]
    reasons: list[PolicyRefusalReasonDTO]
    spendable_cash: str | None = None
    manual_fallback_guidance: str | None
    sanitized_payload_hash: str | None
    evaluated_at: str


class ContractFixtureOutcome(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scenario_id: str
    provider_id: str
    passed: bool
    expected_allowed: bool
    actual_allowed: bool
    expected_stale_analytics: bool
    actual_stale_analytics: bool
    expected_refusal_codes: list[str]
    actual_refusal_codes: list[str]
    manual_fallback_guidance: str | None


class ContractReplayReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    fixture_pack_id: str
    schema_version: str
    fixture_hash: str
    total: int
    passed: int
    failed: int
    all_passed: bool
    outcomes: list[ContractFixtureOutcome]


def _canonical_json(obj: object) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    normalized = raw.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ProviderPolicyValidationError(f"invalid ISO timestamp {raw!r}") from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def load_provider_template_pack(
    path: Path | None = None,
) -> ProviderTemplatePackResponse:
    """Load, validate, and SHA-256 hash the declarative provider templates pack (ADR 016)."""
    target = path or PROVIDER_TEMPLATES_PATH
    try:
        raw_bytes = target.read_bytes()
    except OSError as exc:
        raise ProviderPolicyValidationError(
            f"cannot read provider template pack: {exc}"
        ) from exc
    content_hash = hashlib.sha256(raw_bytes).hexdigest()
    try:
        decoded = cast(object, tomllib.loads(raw_bytes.decode("utf-8")))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ProviderPolicyValidationError(
            f"invalid provider template pack TOML: {exc}"
        ) from exc
    if not isinstance(decoded, dict):
        raise ProviderPolicyValidationError("provider template pack must be a table")
    data = cast(dict[str, object], decoded)
    required_pack_keys = (
        "schema_version",
        "pack_id",
        "version",
        "effective_date",
        "provenance_source",
        "description",
        "is_synthetic",
    )
    missing = [k for k in required_pack_keys if k not in data]
    if missing:
        raise ProviderPolicyValidationError(
            f"provider template pack missing required keys: {missing}"
        )
    raw_providers = data.get("providers", [])
    if not isinstance(raw_providers, list):
        raise ProviderPolicyValidationError(
            "provider template pack 'providers' must be a list"
        )
    try:
        providers = [
            ProviderTemplateEntry.model_validate(entry)
            for entry in cast(list[object], raw_providers)
        ]
    except ValidationError as exc:
        raise ProviderPolicyValidationError(
            f"invalid provider template entry: {exc}"
        ) from exc
    return ProviderTemplatePackResponse(
        schema_version=str(data["schema_version"]),
        pack_id=str(data["pack_id"]),
        version=str(data["version"]),
        effective_date=str(data["effective_date"]),
        provenance_source=str(data["provenance_source"]),
        description=str(data["description"]),
        is_synthetic=bool(data["is_synthetic"]),
        content_hash=content_hash,
        providers=providers,
    )


def get_provider_template(
    provider_id: str,
    pack: ProviderTemplatePackResponse | None = None,
) -> ProviderTemplateEntry:
    loaded = pack or load_provider_template_pack()
    for entry in loaded.providers:
        if entry.provider_id == provider_id:
            return entry
    raise ProviderPolicyNotFoundError(f"provider template {provider_id!r} not found")


def _normalize_decimal_str(raw: object, key: str) -> str:
    try:
        val = Decimal(str(raw))
    except (InvalidOperation, ValueError) as exc:
        raise ProviderPolicyValidationError(
            f"source record field {key!r} is not a valid decimal"
        ) from exc
    if not val.is_finite():
        raise ProviderPolicyValidationError(
            f"source record field {key!r} must be finite"
        )
    return str(val)


def sanitize_source_record(
    raw: dict[str, object],
    *,
    schema_version: str = "1.0",
) -> SanitizedSourceRecord:
    """Sanitize a raw provider payload via strict allowlist and strip sensitive keys (Q129)."""
    cleaned: dict[str, object] = {"schema_version": schema_version}
    stripped: list[str] = []

    for key in sorted(raw.keys()):
        if _SECRET_KEY_PATTERN.search(key) or key not in _PERMITTED_SOURCE_KEYS:
            stripped.append(key)
            continue
        if key == "schema_version":
            if str(raw[key]) != schema_version:
                stripped.append(key)
            continue
        value = raw[key]
        if key in _DECIMAL_SOURCE_KEYS and value is not None:
            cleaned[key] = _normalize_decimal_str(value, key)
        elif key == "designation" and value is not None:
            allowed_designations = {"managed", "protected", "unmanaged"}
            d_str = str(value).strip().lower()
            if d_str not in allowed_designations:
                stripped.append(key)
                continue
            cleaned[key] = d_str
        else:
            cleaned[key] = value

    content_hash = _sha256_text(_canonical_json(cleaned))
    return SanitizedSourceRecord(
        schema_version=schema_version,
        content_hash=content_hash,
        record=cleaned,
        stripped_keys=stripped,
    )


class _NativePolicyVerdict(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    allowed: bool
    provider_id: str
    template_version: str
    pinned_version: str | None = None
    stale_analytics: bool
    refusal_codes: list[str]
    reasons: list[PolicyRefusalReasonDTO]
    spendable_cash: str | None = None
    manual_fallback_guidance: str | None = None


def _call_native_policy(payload: dict[str, object]) -> _NativePolicyVerdict:
    try:
        import maxfolio_native

        raw = maxfolio_native.evaluate_provider_policy_json(json.dumps(payload))
        decoded = cast(object, json.loads(raw))
    except ImportError as exc:
        raise ProviderPolicyValidationError(
            "native provider policy engine unavailable"
        ) from exc
    except Exception as exc:
        raise ProviderPolicyValidationError(str(exc)) from exc
    if not isinstance(decoded, dict):
        raise ProviderPolicyValidationError(
            "native provider policy evaluator returned non-object JSON"
        )
    try:
        return _NativePolicyVerdict.model_validate(decoded)
    except ValidationError as exc:
        raise ProviderPolicyValidationError(
            f"native provider policy verdict schema invalid: {exc}"
        ) from exc


def replay_contract_fixtures(
    *,
    fixtures_path: Path | None = None,
    provider_id_filter: str | None = None,
) -> ContractReplayReport:
    """Deterministically replay versioned provider contract fixtures through Rust core (Q130, Q134)."""
    target = fixtures_path or CONTRACT_FIXTURES_PATH
    try:
        raw_bytes = target.read_bytes()
    except OSError as exc:
        raise ProviderPolicyValidationError(
            f"cannot read contract fixtures: {exc}"
        ) from exc
    fixture_hash = hashlib.sha256(raw_bytes).hexdigest()
    try:
        decoded_raw = cast(object, json.loads(raw_bytes.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProviderPolicyValidationError(
            f"invalid contract fixture JSON: {exc}"
        ) from exc
    if not isinstance(decoded_raw, dict):
        raise ProviderPolicyValidationError("contract fixture root must be an object")
    data = cast(dict[str, object], decoded_raw)
    missing_root = [k for k in ("fixture_pack_id", "schema_version") if k not in data]
    if missing_root:
        raise ProviderPolicyValidationError(
            f"contract fixture pack missing required keys: {missing_root}"
        )
    raw_scenarios = data.get("scenarios", [])
    if not isinstance(raw_scenarios, list):
        raise ProviderPolicyValidationError(
            "contract fixture 'scenarios' must be a list"
        )
    pack = load_provider_template_pack()

    required_scenario_keys = (
        "scenario_id",
        "provider_id",
        "template_version",
        "account_read_only",
        "account_environment",
        "requested_environment",
        "operation",
        "decision_type",
        "expect_allowed",
        "expect_stale_analytics",
        "expect_refusal_codes",
    )
    outcomes: list[ContractFixtureOutcome] = []
    for raw_scenario in cast(list[object], raw_scenarios):
        if not isinstance(raw_scenario, dict):
            raise ProviderPolicyValidationError(
                "contract fixture scenario must be an object"
            )
        scenario = cast(dict[str, object], raw_scenario)
        missing_scenario = [k for k in required_scenario_keys if k not in scenario]
        if missing_scenario:
            raise ProviderPolicyValidationError(
                f"contract fixture scenario missing required keys: {missing_scenario}"
            )
        pid = str(scenario["provider_id"])
        if provider_id_filter and pid != provider_id_filter:
            continue
        tpl = get_provider_template(pid, pack)
        decision_type = cast(ProviderDecisionTypeName, str(scenario["decision_type"]))
        raw_revoked = scenario.get("revoked_operations", [])
        if not isinstance(raw_revoked, list):
            raise ProviderPolicyValidationError(
                "scenario 'revoked_operations' must be a list"
            )
        raw_rate_used = scenario.get("rate_limit_used", 0)
        if not isinstance(raw_rate_used, int) or isinstance(raw_rate_used, bool):
            raise ProviderPolicyValidationError(
                "scenario 'rate_limit_used' must be an integer"
            )
        payload: dict[str, object] = {
            "provider_id": pid,
            "template_version": str(scenario["template_version"]),
            "pinned_version": scenario.get("pinned_version"),
            "account_read_only": bool(scenario["account_read_only"]),
            "account_environment": str(scenario["account_environment"]),
            "requested_environment": str(scenario["requested_environment"]),
            "operation": str(scenario["operation"]),
            "granted_operations": list(tpl.granted_operations),
            "revoked_operations": [str(op) for op in cast(list[object], raw_revoked)],
            "decision_type": decision_type,
            "lots_age_s": scenario.get("lots_age_s"),
            "max_age_s": tpl.max_age_for_decision(decision_type),
            "rate_limit_used": raw_rate_used,
            "rate_limit_max": tpl.requests_per_minute,
            "rate_limit_critical_reserve": tpl.critical_reserve,
            "priority": str(scenario.get("priority", "normal")),
            "provider_outage": bool(scenario.get("provider_outage", False)),
            "balance_buckets": scenario.get("balance_buckets"),
        }
        verdict = _call_native_policy(payload)
        actual_allowed = verdict.allowed
        actual_stale = verdict.stale_analytics
        actual_codes = sorted(verdict.refusal_codes)
        expected_allowed = bool(scenario["expect_allowed"])
        expected_stale = bool(scenario["expect_stale_analytics"])
        expected_codes = sorted(cast(list[str], scenario["expect_refusal_codes"]))

        passed = (
            actual_allowed == expected_allowed
            and actual_stale == expected_stale
            and actual_codes == expected_codes
        )
        outcomes.append(
            ContractFixtureOutcome(
                scenario_id=str(scenario["scenario_id"]),
                provider_id=pid,
                passed=passed,
                expected_allowed=expected_allowed,
                actual_allowed=actual_allowed,
                expected_stale_analytics=expected_stale,
                actual_stale_analytics=actual_stale,
                expected_refusal_codes=expected_codes,
                actual_refusal_codes=actual_codes,
                manual_fallback_guidance=verdict.manual_fallback_guidance,
            )
        )

    passed_count = sum(1 for o in outcomes if o.passed)
    failed_count = len(outcomes) - passed_count
    return ContractReplayReport(
        fixture_pack_id=str(data["fixture_pack_id"]),
        schema_version=str(data["schema_version"]),
        fixture_hash=fixture_hash,
        total=len(outcomes),
        passed=passed_count,
        failed=failed_count,
        all_passed=(failed_count == 0 and len(outcomes) > 0),
        outcomes=outcomes,
    )


def _to_pin_dto(rec: ProviderAdapterPinRecord) -> AdapterPinDTO:
    return AdapterPinDTO(
        pin_id=rec.pin_id,
        account_id=rec.account_id,
        provider_id=rec.provider_id,
        pinned_version=rec.pinned_version,
        template_pack_hash=rec.template_pack_hash,
        pinned_by=rec.pinned_by,
        fixture_replay_hash=rec.fixture_replay_hash,
        pinned_at=_iso_utc(rec.pinned_at),
    )


def get_adapter_pin(db: Session, account_id: str) -> AdapterPinDTO | None:
    acct = db.get(AccountRecord, account_id)
    if acct is None:
        raise ProviderPolicyNotFoundError(f"account {account_id!r} not found")
    stmt = select(ProviderAdapterPinRecord).where(
        ProviderAdapterPinRecord.account_id == account_id,
        ProviderAdapterPinRecord.provider_id == acct.provider_id,
    )
    rec = db.execute(stmt).scalar_one_or_none()
    return _to_pin_dto(rec) if rec is not None else None


def set_adapter_pin(
    db: Session,
    account_id: str,
    req: AdapterPinRequest,
    *,
    now: datetime | None = None,
    fixtures_path: Path | None = None,
) -> AdapterPinDTO:
    """Gate adapter version pinning on a server-side contract fixture replay (Q130)."""
    acct = db.get(AccountRecord, account_id)
    if acct is None:
        raise ProviderPolicyNotFoundError(f"account {account_id!r} not found")
    if req.provider_id is not None and req.provider_id != acct.provider_id:
        raise ProviderPolicyValidationError(
            f"provider_id {req.provider_id!r} does not match account provider {acct.provider_id!r}"
        )
    provider_id = acct.provider_id
    pack = load_provider_template_pack()
    tpl = get_provider_template(provider_id, pack)

    replay = replay_contract_fixtures(
        fixtures_path=fixtures_path, provider_id_filter=provider_id
    )
    if not replay.all_passed:
        failed_ids = [o.scenario_id for o in replay.outcomes if not o.passed]
        raise ProviderPolicyValidationError(
            f"contract fixture replay failed for {provider_id!r}: {failed_ids}"
        )

    ts = (now or datetime.now(UTC)).astimezone(UTC)
    stmt = select(ProviderAdapterPinRecord).where(
        ProviderAdapterPinRecord.account_id == account_id,
        ProviderAdapterPinRecord.provider_id == provider_id,
    )
    rec = db.execute(stmt).scalar_one_or_none()
    if rec is None:
        try:
            with db.begin_nested():
                rec = ProviderAdapterPinRecord(
                    pin_id=f"pin-{uuid4().hex[:16]}",
                    account_id=account_id,
                    provider_id=provider_id,
                    pinned_version=tpl.adapter_version,
                    template_pack_hash=pack.content_hash,
                    pinned_by=req.pinned_by,
                    fixture_replay_hash=replay.fixture_hash,
                    pinned_at=ts,
                )
                db.add(rec)
                db.flush()
        except IntegrityError:
            rec = db.execute(stmt).scalar_one()
            rec.pinned_version = tpl.adapter_version
            rec.template_pack_hash = pack.content_hash
            rec.pinned_by = req.pinned_by
            rec.fixture_replay_hash = replay.fixture_hash
            rec.pinned_at = ts
    else:
        rec.pinned_version = tpl.adapter_version
        rec.template_pack_hash = pack.content_hash
        rec.pinned_by = req.pinned_by
        rec.fixture_replay_hash = replay.fixture_hash
        rec.pinned_at = ts
    db.commit()
    db.refresh(rec)
    return _to_pin_dto(rec)


def _to_health_dto(
    rec: ProviderAccountHealthRecord, tpl: ProviderTemplateEntry
) -> ProviderHealthDTO:
    return ProviderHealthDTO(
        account_id=rec.account_id,
        provider_id=rec.provider_id,
        outage_active=rec.outage_active,
        outage_reason=rec.outage_reason,
        last_lots_as_of=_iso_utc(rec.last_lots_as_of) if rec.last_lots_as_of else None,
        stale_analytics=rec.stale_analytics,
        revoked_operations=list(rec.revoked_operations_json or []),
        rate_limit_used=rec.rate_limit_used,
        rate_limit_max=tpl.requests_per_minute,
        rate_limit_critical_reserve=tpl.critical_reserve,
        updated_at=_iso_utc(rec.updated_at),
    )


def get_account_provider_health(db: Session, account_id: str) -> ProviderHealthDTO:
    acct = db.get(AccountRecord, account_id)
    if acct is None:
        raise ProviderPolicyNotFoundError(f"account {account_id!r} not found")
    tpl = get_provider_template(acct.provider_id)
    rec = db.get(ProviderAccountHealthRecord, account_id)
    if rec is None:
        return ProviderHealthDTO(
            account_id=account_id,
            provider_id=acct.provider_id,
            outage_active=False,
            outage_reason=None,
            last_lots_as_of=None,
            stale_analytics=False,
            revoked_operations=[],
            rate_limit_used=0,
            rate_limit_max=tpl.requests_per_minute,
            rate_limit_critical_reserve=tpl.critical_reserve,
            updated_at=_iso_utc(acct.created_at),
        )
    return _to_health_dto(rec, tpl)


def update_account_provider_health(
    db: Session,
    account_id: str,
    req: ProviderHealthUpdateRequest,
    *,
    now: datetime | None = None,
) -> ProviderHealthDTO:
    acct = db.get(AccountRecord, account_id)
    if acct is None:
        raise ProviderPolicyNotFoundError(f"account {account_id!r} not found")
    tpl = get_provider_template(acct.provider_id)
    ts = (now or datetime.now(UTC)).astimezone(UTC)
    lots_dt = _parse_iso_utc(req.last_lots_as_of)
    stale_flag = req.outage_active
    if lots_dt is not None:
        age_s = int((ts - lots_dt).total_seconds())
        if age_s < 0 or age_s > tpl.max_age_rebalance_s:
            stale_flag = True

    rec = db.get(ProviderAccountHealthRecord, account_id)
    revoked_sorted = sorted(set(req.revoked_operations))
    if rec is None:
        try:
            with db.begin_nested():
                rec = ProviderAccountHealthRecord(
                    account_id=account_id,
                    provider_id=acct.provider_id,
                    outage_active=req.outage_active,
                    outage_reason=req.outage_reason,
                    last_lots_as_of=lots_dt,
                    stale_analytics=stale_flag,
                    revoked_operations_json=[str(op) for op in revoked_sorted],
                    rate_limit_used=req.rate_limit_used,
                    rate_limit_window_start=ts,
                    updated_at=ts,
                )
                db.add(rec)
                db.flush()
        except IntegrityError:
            rec = db.get(ProviderAccountHealthRecord, account_id)
            if rec is None:
                raise
            rec.provider_id = acct.provider_id
            rec.outage_active = req.outage_active
            rec.outage_reason = req.outage_reason
            rec.last_lots_as_of = lots_dt
            rec.stale_analytics = stale_flag
            rec.revoked_operations_json = [str(op) for op in revoked_sorted]
            rec.rate_limit_used = req.rate_limit_used
            rec.rate_limit_window_start = ts
            rec.updated_at = ts
    else:
        rec.provider_id = acct.provider_id
        rec.outage_active = req.outage_active
        rec.outage_reason = req.outage_reason
        rec.last_lots_as_of = lots_dt
        rec.stale_analytics = stale_flag
        rec.revoked_operations_json = [str(op) for op in revoked_sorted]
        rec.rate_limit_used = req.rate_limit_used
        rec.rate_limit_window_start = ts
        rec.updated_at = ts
    db.commit()
    db.refresh(rec)
    return _to_health_dto(rec, tpl)


def _to_eval_dto(
    rec: ProviderPolicyEvaluationRecord,
    *,
    spendable_cash: str | None = None,
) -> ProviderPolicyEvaluationDTO:
    return ProviderPolicyEvaluationDTO(
        evaluation_id=rec.evaluation_id,
        account_id=rec.account_id,
        provider_id=rec.provider_id,
        template_version=rec.template_version,
        pinned_version=rec.pinned_version,
        operation=rec.operation,
        decision_type=rec.decision_type,
        allowed=rec.allowed,
        stale_analytics=rec.stale_analytics,
        refusal_codes=list(rec.refusal_codes_json or []),
        reasons=[
            PolicyRefusalReasonDTO.model_validate(item)
            for item in (rec.reasons_json or [])
        ],
        spendable_cash=spendable_cash,
        manual_fallback_guidance=rec.manual_fallback_guidance,
        sanitized_payload_hash=rec.sanitized_payload_hash,
        evaluated_at=_iso_utc(rec.evaluated_at),
    )


def evaluate_account_provider_policy(
    db: Session,
    account_id: str,
    req: ProviderPolicyEvaluateRequest,
    *,
    now: datetime | None = None,
) -> ProviderPolicyEvaluationDTO:
    acct = db.get(AccountRecord, account_id)
    if acct is None:
        raise ProviderPolicyNotFoundError(f"account {account_id!r} not found")
    pack = load_provider_template_pack()
    tpl = get_provider_template(acct.provider_id, pack)
    ts = (now or datetime.now(UTC)).astimezone(UTC)

    pin_stmt = select(ProviderAdapterPinRecord).where(
        ProviderAdapterPinRecord.account_id == account_id,
        ProviderAdapterPinRecord.provider_id == acct.provider_id,
    )
    pin = db.execute(pin_stmt).scalar_one_or_none()
    health = db.get(ProviderAccountHealthRecord, account_id)

    lots_age_s = req.lots_age_s
    if lots_age_s is None and health is not None and health.last_lots_as_of is not None:
        last_dt = health.last_lots_as_of
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=UTC)
        lots_age_s = int((ts - last_dt).total_seconds())

    sanitized_hash: str | None = None
    if req.raw_source_record is not None:
        sanitized = sanitize_source_record(req.raw_source_record)
        sanitized_hash = sanitized.content_hash

    buckets_payload: dict[str, object] | None = None
    if req.balance_buckets is not None:
        b = req.balance_buckets
        buckets_payload = {
            "settled_cash": _normalize_decimal_str(b.settled_cash, "settled_cash"),
            "open_order_reserved": _normalize_decimal_str(
                b.open_order_reserved, "open_order_reserved"
            ),
            "margin_debt": _normalize_decimal_str(b.margin_debt, "margin_debt"),
            "cash_reserve": _normalize_decimal_str(b.cash_reserve, "cash_reserve"),
            "native_currency": b.native_currency,
            "base_currency": b.base_currency,
            "native_amount": _normalize_decimal_str(
                b.native_amount if b.native_amount is not None else b.settled_cash,
                "native_amount",
            ),
            "fx_rate_to_base": (
                _normalize_decimal_str(b.fx_rate_to_base, "fx_rate_to_base")
                if b.fx_rate_to_base is not None
                else None
            ),
            "fx_as_of": b.fx_as_of,
        }

    payload: dict[str, object] = {
        "provider_id": acct.provider_id,
        "template_version": tpl.adapter_version,
        "pinned_version": pin.pinned_version if pin is not None else None,
        "account_read_only": acct.read_only,
        "account_environment": acct.environment,
        "requested_environment": req.requested_environment or acct.environment,
        "operation": req.operation,
        "granted_operations": list(tpl.granted_operations),
        "revoked_operations": list(
            health.revoked_operations_json if health is not None else []
        ),
        "decision_type": req.decision_type,
        "lots_age_s": lots_age_s,
        "max_age_s": tpl.max_age_for_decision(req.decision_type),
        "rate_limit_used": health.rate_limit_used if health is not None else 0,
        "rate_limit_max": tpl.requests_per_minute,
        "rate_limit_critical_reserve": tpl.critical_reserve,
        "priority": req.priority,
        "provider_outage": health.outage_active if health is not None else False,
        "balance_buckets": buckets_payload,
    }
    verdict = _call_native_policy(payload)

    rec = ProviderPolicyEvaluationRecord(
        evaluation_id=f"pol-{uuid4().hex[:16]}",
        account_id=account_id,
        provider_id=acct.provider_id,
        template_version=verdict.template_version,
        pinned_version=verdict.pinned_version,
        operation=req.operation,
        decision_type=req.decision_type,
        allowed=verdict.allowed,
        stale_analytics=verdict.stale_analytics,
        refusal_codes_json=verdict.refusal_codes,
        reasons_json=[r.model_dump() for r in verdict.reasons],
        manual_fallback_guidance=verdict.manual_fallback_guidance,
        sanitized_payload_hash=sanitized_hash,
        evaluated_at=ts,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return _to_eval_dto(rec, spendable_cash=verdict.spendable_cash)


def list_policy_evaluations(
    db: Session, account_id: str, *, limit: int = 50
) -> list[ProviderPolicyEvaluationDTO]:
    acct = db.get(AccountRecord, account_id)
    if acct is None:
        raise ProviderPolicyNotFoundError(f"account {account_id!r} not found")
    stmt = (
        select(ProviderPolicyEvaluationRecord)
        .where(ProviderPolicyEvaluationRecord.account_id == account_id)
        .order_by(
            desc(ProviderPolicyEvaluationRecord.evaluated_at),
            desc(ProviderPolicyEvaluationRecord.evaluation_id),
        )
        .limit(max(1, min(limit, 200)))
    )
    rows = db.execute(stmt).scalars().all()
    return [_to_eval_dto(r) for r in rows]
