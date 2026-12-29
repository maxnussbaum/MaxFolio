"""Accounts, household owners, account groups, onboarding drafts, manual positions,
read-only aggregation, and order eligibility service (M08a).
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal, cast
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .account_imports import CompletenessFlag
from .config_catalog import get_config_schema
from .db import (
    AccountGroupRecord,
    AccountPositionRecord,
    AccountRecord,
    AccountTransactionRecord,
    HouseholdOwnerRecord,
    OnboardingDraftRecord,
)
from .providers.alpaca import ProviderDescriptor
from .providers.manual import list_provider_descriptors

OwnerVisibility = Literal["visible", "masked", "hidden"]
AccountPermissionLevel = Literal["read_only", "observation_only", "paper_simulation"]
EnvironmentName = Literal["research", "simulated", "shadow", "live"]
DraftStatus = Literal["in_progress", "completed", "discarded"]

_TAX_TYPES_PACK_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "accounts"
    / "account_types_v1.toml"
)


class AccountServiceError(ValueError):
    """Base error for account service operations."""


class AccountNotFoundError(AccountServiceError):
    """Raised when a referenced account, owner, group, or draft does not exist."""


class AccountValidationError(AccountServiceError):
    """Raised when account configuration violates read-only, schema, or rule-pack invariants."""


class TaxTypeDescriptor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tax_type_id: str
    label: str
    tax_advantaged: bool
    default_read_only: bool
    allows_paper_simulation: bool
    allows_tax_lots: bool
    description: str


class TaxTypePackResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    pack_id: str
    version: str
    effective_date: str
    provenance_source: str
    content_hash: str
    is_synthetic: bool
    tax_types: list[TaxTypeDescriptor]


def load_tax_type_pack() -> TaxTypePackResponse:
    try:
        raw_bytes = _TAX_TYPES_PACK_PATH.read_bytes()
        content_hash = hashlib.sha256(raw_bytes).hexdigest()
        parsed = cast(dict[str, object], tomllib.loads(raw_bytes.decode("utf-8")))
        raw_types = cast(list[dict[str, object]], parsed["tax_types"])
        tax_types = [TaxTypeDescriptor.model_validate(item) for item in raw_types]
        return TaxTypePackResponse(
            pack_id=str(parsed["pack_id"]),
            version=str(parsed["version"]),
            effective_date=str(parsed["effective_date"]),
            provenance_source=str(parsed["provenance_source"]),
            content_hash=content_hash,
            is_synthetic=bool(parsed["is_synthetic"]),
            tax_types=tax_types,
        )
    except (
        OSError,
        UnicodeDecodeError,
        tomllib.TOMLDecodeError,
        KeyError,
        ValueError,
    ) as exc:
        raise AccountValidationError(f"failed to load tax type pack: {exc}") from exc


def get_account_providers() -> list[ProviderDescriptor]:
    return list_provider_descriptors()


# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------


class HouseholdOwnerCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    owner_id: str = Field(min_length=1, max_length=128)
    display_label: str = Field(min_length=1, max_length=128)
    relationship: str = Field(min_length=1, max_length=64, default="self")
    visibility: OwnerVisibility = "visible"
    is_primary: bool = False


class HouseholdOwnerDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    owner_id: str
    display_label: str
    relationship: str
    visibility: OwnerVisibility
    is_primary: bool
    created_at: str


class AccountGroupCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    group_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=128)
    read_only_constraint: bool = True
    default_environment: EnvironmentName = "shadow"
    description: str = Field(default="", max_length=512)


class AccountGroupDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    group_id: str
    name: str
    read_only_constraint: bool
    default_environment: EnvironmentName
    description: str
    created_at: str


class AccountCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    account_id: str = Field(min_length=1, max_length=128)
    owner_id: str = Field(min_length=1, max_length=128)
    group_id: str | None = None
    provider_id: str = "manual_direct_v1"
    label: str = Field(min_length=1, max_length=128)
    tax_type_id: str = "manual_tracking"
    permission_level: AccountPermissionLevel = "read_only"
    environment: EnvironmentName = "shadow"
    base_currency: str = Field(default="USD", min_length=3, max_length=8)
    history_completeness: CompletenessFlag = "unverified"


class AccountDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    account_id: str
    owner_id: str
    group_id: str | None
    provider_id: str
    label: str
    tax_type_id: str
    permission_level: AccountPermissionLevel
    read_only: bool
    environment: EnvironmentName
    base_currency: str
    history_completeness: CompletenessFlag
    last_synced_at: str | None
    created_at: str


class OnboardingDraftCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_id: str = "account_onboarding"
    current_step_id: str = "identity"
    completed_step_ids: list[str] = Field(default_factory=list)
    draft_values: dict[str, object] = Field(default_factory=dict)


class OnboardingDraftUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_content_hash: str = Field(min_length=64, max_length=64)
    current_step_id: str = Field(min_length=1, max_length=64)
    completed_step_ids: list[str] = Field(default_factory=list)
    draft_values: dict[str, object] = Field(default_factory=dict)


class OnboardingDraftDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    draft_id: str
    schema_id: str
    schema_version: str
    schema_content_hash: str
    current_step_id: str
    completed_step_ids: list[str]
    draft_values: dict[str, object]
    status: DraftStatus
    updated_at: str
    created_at: str


class PositionUpsertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    symbol: str = Field(min_length=1, max_length=32)
    quantity: str
    cost_basis: str | None = None
    market_value: str | None = None
    currency: str = Field(default="USD", min_length=3, max_length=8)
    as_of_date: str = Field(min_length=1, max_length=32)
    freshness_status: str = "fresh"


class PositionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    position_id: str
    account_id: str
    symbol: str
    quantity: str
    cost_basis: str | None
    market_value: str | None
    currency: str
    as_of_date: str
    source_import_id: str | None
    freshness_status: str
    updated_at: str


class TransactionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    transaction_id: str
    account_id: str
    fingerprint: str
    tx_kind: str
    symbol: str | None
    quantity: str
    price: str | None
    amount: str
    currency: str
    trade_date: str
    external_tx_id: str | None
    source_import_id: str | None
    completeness_flag: CompletenessFlag
    recorded_at: str


class CashBalanceItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    account_id: str
    amount: str
    currency: str = "USD"


class AggregateAccountsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    account_ids: list[str] = Field(default_factory=list)
    group_id: str | None = None
    base_currency: str = "USD"
    cash_balances: list[CashBalanceItem] = Field(default_factory=list)


class AggregatedSymbolDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    symbol: str
    total_quantity: str
    total_market_value: str
    account_ids: list[str]


class AggregateAccountsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    base_currency: str
    included_account_ids: list[str]
    eligible_for_orders: list[str]
    excluded_from_orders: list[str]
    total_positions_value: str
    total_cash_value: str
    total_value: str
    by_symbol: dict[str, AggregatedSymbolDTO]
    completeness_warnings: list[str]
    proposed_orders_count: int


class AccountEligibilityCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider_id: str | None = None
    symbol: str = "EQ_CORE"
    quantity: str = "1"
    expected_price: str = "100"
    order_type: Literal["market", "limit"] = "market"
    limit_price: str | None = None
    execution_mode: str = "local_simulation"


class AccountEligibilityCheckResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    account_id: str
    eligible: bool
    provider_id: str
    template_version: str
    reasons: list[str]
    manual_fallback_guidance: str | None = None


# ---------------------------------------------------------------------------
# Service Operations
# ---------------------------------------------------------------------------


def create_household_owner(
    db: Session, req: HouseholdOwnerCreateRequest, *, now: datetime | None = None
) -> HouseholdOwnerDTO:
    created_at = (now or datetime.now(UTC)).astimezone(UTC)
    existing = db.get(HouseholdOwnerRecord, req.owner_id)
    if existing is not None:
        raise AccountValidationError(f"owner {req.owner_id!r} already exists")
    rec = HouseholdOwnerRecord(
        owner_id=req.owner_id,
        display_label=req.display_label,
        relationship=req.relationship,
        visibility=req.visibility,
        is_primary=req.is_primary,
        created_at=created_at,
    )
    db.add(rec)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AccountValidationError(f"owner {req.owner_id!r} already exists") from exc
    return HouseholdOwnerDTO(
        owner_id=rec.owner_id,
        display_label=rec.display_label,
        relationship=rec.relationship,
        visibility=cast(OwnerVisibility, rec.visibility),
        is_primary=rec.is_primary,
        created_at=rec.created_at.isoformat(),
    )


def _mask_owner_label(label: str, visibility: str) -> str:
    if visibility == "hidden":
        return "Hidden"
    if visibility == "masked":
        return "••••"
    return label


def list_household_owners(db: Session) -> list[HouseholdOwnerDTO]:
    rows = db.scalars(
        select(HouseholdOwnerRecord).order_by(HouseholdOwnerRecord.created_at.asc())
    ).all()
    return [
        HouseholdOwnerDTO(
            owner_id=r.owner_id,
            display_label=_mask_owner_label(r.display_label, r.visibility),
            relationship=r.relationship,
            visibility=cast(OwnerVisibility, r.visibility),
            is_primary=r.is_primary,
            created_at=r.created_at.isoformat(),
        )
        for r in rows
    ]


def create_account_group(
    db: Session, req: AccountGroupCreateRequest, *, now: datetime | None = None
) -> AccountGroupDTO:
    created_at = (now or datetime.now(UTC)).astimezone(UTC)
    if db.get(AccountGroupRecord, req.group_id) is not None:
        raise AccountValidationError(f"group {req.group_id!r} already exists")
    rec = AccountGroupRecord(
        group_id=req.group_id,
        name=req.name,
        read_only_constraint=req.read_only_constraint,
        default_environment=req.default_environment,
        description=req.description,
        created_at=created_at,
    )
    db.add(rec)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AccountValidationError(f"group {req.group_id!r} already exists") from exc
    return AccountGroupDTO(
        group_id=rec.group_id,
        name=rec.name,
        read_only_constraint=rec.read_only_constraint,
        default_environment=cast(EnvironmentName, rec.default_environment),
        description=rec.description,
        created_at=rec.created_at.isoformat(),
    )


def list_account_groups(db: Session) -> list[AccountGroupDTO]:
    rows = db.scalars(
        select(AccountGroupRecord).order_by(AccountGroupRecord.created_at.asc())
    ).all()
    return [
        AccountGroupDTO(
            group_id=r.group_id,
            name=r.name,
            read_only_constraint=r.read_only_constraint,
            default_environment=cast(EnvironmentName, r.default_environment),
            description=r.description,
            created_at=r.created_at.isoformat(),
        )
        for r in rows
    ]


def _to_account_dto(rec: AccountRecord) -> AccountDTO:
    return AccountDTO(
        account_id=rec.account_id,
        owner_id=rec.owner_id,
        group_id=rec.group_id,
        provider_id=rec.provider_id,
        label=rec.label,
        tax_type_id=rec.tax_type_id,
        permission_level=cast(AccountPermissionLevel, rec.permission_level),
        read_only=rec.read_only,
        environment=cast(EnvironmentName, rec.environment),
        base_currency=rec.base_currency,
        history_completeness=cast(CompletenessFlag, rec.history_completeness),
        last_synced_at=rec.last_synced_at.isoformat() if rec.last_synced_at else None,
        created_at=rec.created_at.isoformat(),
    )


def create_account(
    db: Session, req: AccountCreateRequest, *, now: datetime | None = None
) -> AccountDTO:
    if db.get(AccountRecord, req.account_id) is not None:
        raise AccountValidationError(f"account {req.account_id!r} already exists")
    if db.get(HouseholdOwnerRecord, req.owner_id) is None:
        raise AccountNotFoundError(f"owner {req.owner_id!r} not found")

    group: AccountGroupRecord | None = None
    if req.group_id is not None:
        group = db.get(AccountGroupRecord, req.group_id)
        if group is None:
            raise AccountNotFoundError(f"group {req.group_id!r} not found")

    pack = load_tax_type_pack()
    tax_map = {t.tax_type_id: t for t in pack.tax_types}
    tax_type = tax_map.get(req.tax_type_id)
    if tax_type is None:
        raise AccountValidationError(f"unknown tax_type_id {req.tax_type_id!r}")

    providers = {p.provider_id: p for p in get_account_providers()}
    provider = providers.get(req.provider_id)
    if provider is None and req.provider_id != "local_sim_v1":
        raise AccountValidationError(f"unknown provider_id {req.provider_id!r}")

    allowed_envs = (
        set(provider.allowed_environments) if provider is not None else {"simulated"}
    )
    if req.environment not in allowed_envs:
        raise AccountValidationError(
            f"environment {req.environment!r} is not allowed for provider {req.provider_id!r} "
            f"(allowed: {sorted(allowed_envs)})"
        )

    # Enforce read-only fail-closed across permission, group, provider, and tax type.
    provider_read_only = provider.read_only if provider is not None else False
    if req.permission_level == "paper_simulation":
        if group is not None and group.read_only_constraint:
            raise AccountValidationError(
                f"group {group.group_id!r} enforces read_only_constraint; cannot create paper_simulation account"
            )
        if provider_read_only:
            raise AccountValidationError(
                f"provider {req.provider_id!r} is read-only; cannot grant paper_simulation permission"
            )
        if not tax_type.allows_paper_simulation:
            raise AccountValidationError(
                f"tax_type_id {req.tax_type_id!r} does not allow paper_simulation"
            )

    read_only = req.permission_level != "paper_simulation" or provider_read_only
    created_at = (now or datetime.now(UTC)).astimezone(UTC)
    rec = AccountRecord(
        account_id=req.account_id,
        owner_id=req.owner_id,
        group_id=req.group_id,
        provider_id=req.provider_id,
        label=req.label,
        tax_type_id=req.tax_type_id,
        permission_level=req.permission_level,
        read_only=read_only,
        environment=req.environment,
        base_currency=req.base_currency.upper(),
        history_completeness=req.history_completeness,
        last_synced_at=None,
        created_at=created_at,
    )
    db.add(rec)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AccountValidationError(
            f"account {req.account_id!r} could not be created due to constraint conflict"
        ) from exc
    return _to_account_dto(rec)


def list_accounts(db: Session) -> list[AccountDTO]:
    rows = db.scalars(
        select(AccountRecord).order_by(AccountRecord.created_at.asc())
    ).all()
    return [_to_account_dto(r) for r in rows]


def get_account(db: Session, account_id: str) -> AccountDTO:
    rec = db.get(AccountRecord, account_id)
    if rec is None:
        raise AccountNotFoundError(f"account {account_id!r} not found")
    return _to_account_dto(rec)


# ---------------------------------------------------------------------------
# Onboarding drafts
# ---------------------------------------------------------------------------


def _to_draft_dto(rec: OnboardingDraftRecord) -> OnboardingDraftDTO:
    return OnboardingDraftDTO(
        draft_id=rec.draft_id,
        schema_id=rec.schema_id,
        schema_version=rec.schema_version,
        schema_content_hash=rec.schema_content_hash,
        current_step_id=rec.current_step_id,
        completed_step_ids=list(rec.completed_step_ids_json),
        draft_values=dict(rec.draft_values_json),
        status=cast(DraftStatus, rec.status),
        updated_at=rec.updated_at.isoformat(),
        created_at=rec.created_at.isoformat(),
    )


def create_onboarding_draft(
    db: Session, req: OnboardingDraftCreateRequest, *, now: datetime | None = None
) -> OnboardingDraftDTO:
    schema = get_config_schema(req.schema_id)
    if schema is None:
        raise AccountValidationError(f"unknown onboarding schema {req.schema_id!r}")
    stamp = (now or datetime.now(UTC)).astimezone(UTC)
    rec = OnboardingDraftRecord(
        draft_id=f"drf-{uuid4().hex[:16]}",
        schema_id=schema.schema_id,
        schema_version=schema.version,
        schema_content_hash=schema.content_hash,
        current_step_id=req.current_step_id,
        completed_step_ids_json=list(req.completed_step_ids),
        draft_values_json=dict(req.draft_values),
        status="in_progress",
        updated_at=stamp,
        created_at=stamp,
    )
    db.add(rec)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AccountValidationError(
            f"draft {rec.draft_id!r} could not be created due to constraint conflict"
        ) from exc
    return _to_draft_dto(rec)


def update_onboarding_draft(
    db: Session,
    draft_id: str,
    req: OnboardingDraftUpdateRequest,
    *,
    now: datetime | None = None,
) -> OnboardingDraftDTO:
    rec = db.get(OnboardingDraftRecord, draft_id)
    if rec is None:
        raise AccountNotFoundError(f"draft {draft_id!r} not found")
    schema = get_config_schema(rec.schema_id)
    if schema is None or req.schema_content_hash != schema.content_hash:
        raise AccountValidationError(
            "schema_content_hash mismatch; start a fresh draft from the latest schema"
        )
    rec.current_step_id = req.current_step_id
    rec.completed_step_ids_json = list(req.completed_step_ids)
    rec.draft_values_json = dict(req.draft_values)
    rec.updated_at = (now or datetime.now(UTC)).astimezone(UTC)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AccountValidationError(
            f"draft {draft_id!r} could not be updated due to constraint conflict"
        ) from exc
    return _to_draft_dto(rec)


def complete_onboarding_draft(
    db: Session, draft_id: str, *, now: datetime | None = None
) -> OnboardingDraftDTO:
    rec = db.get(OnboardingDraftRecord, draft_id)
    if rec is None:
        raise AccountNotFoundError(f"draft {draft_id!r} not found")
    rec.status = "completed"
    rec.updated_at = (now or datetime.now(UTC)).astimezone(UTC)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AccountValidationError(
            f"draft {draft_id!r} could not be completed due to constraint conflict"
        ) from exc
    return _to_draft_dto(rec)


def list_onboarding_drafts(db: Session) -> list[OnboardingDraftDTO]:
    rows = db.scalars(
        select(OnboardingDraftRecord).order_by(OnboardingDraftRecord.updated_at.desc())
    ).all()
    return [_to_draft_dto(r) for r in rows]


# ---------------------------------------------------------------------------
# Manual positions & transactions
# ---------------------------------------------------------------------------


def _validate_finite_decimal(raw: str, field_name: str) -> str:
    try:
        dec = Decimal(raw.strip())
    except InvalidOperation as exc:
        raise AccountValidationError(
            f"invalid decimal for {field_name}: {raw!r}"
        ) from exc
    if not dec.is_finite():
        raise AccountValidationError(f"non-finite decimal for {field_name}: {raw!r}")
    return str(dec)


def upsert_position(
    db: Session,
    account_id: str,
    req: PositionUpsertRequest,
    *,
    now: datetime | None = None,
) -> PositionDTO:
    if db.get(AccountRecord, account_id) is None:
        raise AccountNotFoundError(f"account {account_id!r} not found")
    quantity = _validate_finite_decimal(req.quantity, "quantity")
    cost_basis = (
        _validate_finite_decimal(req.cost_basis, "cost_basis")
        if req.cost_basis is not None
        else None
    )
    market_value = (
        _validate_finite_decimal(req.market_value, "market_value")
        if req.market_value is not None
        else None
    )

    stamp = (now or datetime.now(UTC)).astimezone(UTC)
    sym = req.symbol.strip().upper()
    existing = db.scalar(
        select(AccountPositionRecord).where(
            AccountPositionRecord.account_id == account_id,
            AccountPositionRecord.symbol == sym,
        )
    )
    if existing is not None:
        existing.quantity = quantity
        existing.cost_basis = cost_basis
        existing.market_value = market_value
        existing.currency = req.currency.upper()
        existing.as_of_date = req.as_of_date
        existing.freshness_status = req.freshness_status
        existing.updated_at = stamp
        rec = existing
    else:
        rec = AccountPositionRecord(
            position_id=f"pos-{uuid4().hex[:16]}",
            account_id=account_id,
            symbol=sym,
            quantity=quantity,
            cost_basis=cost_basis,
            market_value=market_value,
            currency=req.currency.upper(),
            as_of_date=req.as_of_date,
            source_import_id=None,
            freshness_status=req.freshness_status,
            updated_at=stamp,
        )
        db.add(rec)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AccountValidationError(
            f"position for {sym!r} in account {account_id!r} conflicts with an existing record"
        ) from exc
    return PositionDTO(
        position_id=rec.position_id,
        account_id=rec.account_id,
        symbol=rec.symbol,
        quantity=rec.quantity,
        cost_basis=rec.cost_basis,
        market_value=rec.market_value,
        currency=rec.currency,
        as_of_date=rec.as_of_date,
        source_import_id=rec.source_import_id,
        freshness_status=rec.freshness_status,
        updated_at=rec.updated_at.isoformat(),
    )


def list_positions(db: Session, account_id: str) -> list[PositionDTO]:
    if db.get(AccountRecord, account_id) is None:
        raise AccountNotFoundError(f"account {account_id!r} not found")
    rows = db.scalars(
        select(AccountPositionRecord)
        .where(AccountPositionRecord.account_id == account_id)
        .order_by(AccountPositionRecord.symbol.asc())
    ).all()
    return [
        PositionDTO(
            position_id=r.position_id,
            account_id=r.account_id,
            symbol=r.symbol,
            quantity=r.quantity,
            cost_basis=r.cost_basis,
            market_value=r.market_value,
            currency=r.currency,
            as_of_date=r.as_of_date,
            source_import_id=r.source_import_id,
            freshness_status=r.freshness_status,
            updated_at=r.updated_at.isoformat(),
        )
        for r in rows
    ]


def list_transactions(db: Session, account_id: str) -> list[TransactionDTO]:
    if db.get(AccountRecord, account_id) is None:
        raise AccountNotFoundError(f"account {account_id!r} not found")
    rows = db.scalars(
        select(AccountTransactionRecord)
        .where(AccountTransactionRecord.account_id == account_id)
        .order_by(AccountTransactionRecord.trade_date.desc())
    ).all()
    return [
        TransactionDTO(
            transaction_id=r.transaction_id,
            account_id=r.account_id,
            fingerprint=r.fingerprint,
            tx_kind=r.tx_kind,
            symbol=r.symbol,
            quantity=r.quantity,
            price=r.price,
            amount=r.amount,
            currency=r.currency,
            trade_date=r.trade_date,
            external_tx_id=r.external_tx_id,
            source_import_id=r.source_import_id,
            completeness_flag=cast(CompletenessFlag, r.completeness_flag),
            recorded_at=r.recorded_at.isoformat(),
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Read-only aggregation & fail-closed eligibility checks
# ---------------------------------------------------------------------------


def aggregate_accounts(
    db: Session, req: AggregateAccountsRequest
) -> AggregateAccountsResponse:
    stmt = select(AccountRecord)
    if req.account_ids:
        stmt = stmt.where(AccountRecord.account_id.in_(req.account_ids))
    if req.group_id is not None:
        stmt = stmt.where(AccountRecord.group_id == req.group_id)
    accts = list(db.scalars(stmt).all())
    acct_ids = [a.account_id for a in accts]

    positions = (
        list(
            db.scalars(
                select(AccountPositionRecord).where(
                    AccountPositionRecord.account_id.in_(acct_ids)
                )
            ).all()
        )
        if acct_ids
        else []
    )

    payload = json.dumps(
        {
            "accounts": [
                {
                    "account_id": a.account_id,
                    "group_id": a.group_id,
                    "provider_id": a.provider_id,
                    "permission": a.permission_level,
                    "environment": a.environment,
                    "read_only": a.read_only,
                    "tax_type_id": a.tax_type_id,
                    "completeness_flag": a.history_completeness,
                }
                for a in accts
            ],
            "positions": [
                {
                    "account_id": p.account_id,
                    "symbol": p.symbol,
                    "quantity": p.quantity,
                    "market_value": p.market_value or "0",
                    "currency": p.currency,
                }
                for p in positions
            ],
            "cash_balances": [c.model_dump(mode="json") for c in req.cash_balances],
            "base_currency": req.base_currency,
        }
    )
    try:
        import maxfolio_native

        decoded_agg = cast(
            object, json.loads(maxfolio_native.account_aggregate_json(payload))
        )
    except ImportError as exc:
        raise AccountValidationError("native aggregation engine unavailable") from exc
    except Exception as exc:
        raise AccountValidationError(str(exc)) from exc
    if not isinstance(decoded_agg, dict):
        raise AccountValidationError("native aggregation returned non-object JSON")
    try:
        return AggregateAccountsResponse.model_validate(decoded_agg)
    except Exception as exc:
        raise AccountValidationError(
            f"native aggregation returned invalid schema: {exc}"
        ) from exc


def check_account_order_eligibility(
    db: Session,
    account_id: str,
    req: AccountEligibilityCheckRequest,
    *,
    now: datetime | None = None,
) -> AccountEligibilityCheckResponse:
    acct = db.get(AccountRecord, account_id)
    if acct is None:
        raise AccountNotFoundError(f"account {account_id!r} not found")

    provider_id = req.provider_id or acct.provider_id
    # Map manual_direct_v1 to public_shadow_v1 template for read-only eligibility evaluation
    template_id = (
        "public_shadow_v1" if provider_id == "manual_direct_v1" else provider_id
    )
    submitted_at = (
        (now or datetime.now(UTC)).astimezone(UTC).isoformat().replace("+00:00", "Z")
    )

    payload = json.dumps(
        {
            "account": {
                "account_id": acct.account_id,
                "group_id": acct.group_id,
                "provider_id": acct.provider_id,
                "permission": acct.permission_level,
                "environment": acct.environment,
                "read_only": acct.read_only,
                "tax_type_id": acct.tax_type_id,
                "completeness_flag": acct.history_completeness,
            },
            "order": {
                "client_order_id": f"chk-{uuid4().hex[:12]}",
                "environment": acct.environment,
                "account_id": acct.account_id,
                "sleeve_id": "slv-default",
                "decision_id": f"dec-{uuid4().hex[:12]}",
                "instrument_id": "inst-check",
                "symbol": req.symbol,
                "instrument_class": "etf",
                "side": "buy",
                "order_type": req.order_type,
                "quantity": req.quantity,
                "limit_price": req.limit_price,
                "currency": acct.base_currency,
                "time_in_force": "day",
                "expected_price": req.expected_price,
                "max_slippage_bps": 25,
                "depends_on": [],
                "submitted_at": submitted_at,
            },
            "provider_id": template_id,
            "mode": req.execution_mode,
        }
    )
    try:
        import maxfolio_native

        decoded_elig = cast(
            object,
            json.loads(
                maxfolio_native.account_evaluate_order_eligibility_json(payload)
            ),
        )
    except ImportError as exc:
        raise AccountValidationError("native eligibility engine unavailable") from exc
    except Exception as exc:
        raise AccountValidationError(str(exc)) from exc
    if not isinstance(decoded_elig, dict):
        raise AccountValidationError(
            "native eligibility check returned non-object JSON"
        )
    raw = cast(dict[str, object], decoded_elig)
    required_keys = {"eligible", "provider_id", "template_version", "reasons"}
    if not required_keys.issubset(raw.keys()):
        raise AccountValidationError(
            "native eligibility check missing required response keys"
        )
    return AccountEligibilityCheckResponse(
        account_id=acct.account_id,
        eligible=bool(raw["eligible"]),
        provider_id=str(raw["provider_id"]),
        template_version=str(raw["template_version"]),
        reasons=cast(list[str], raw["reasons"]),
        manual_fallback_guidance=cast(str | None, raw.get("manual_fallback_guidance")),
    )
