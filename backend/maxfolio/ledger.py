"""Double-entry accounting ledger service, atomic cash projections, and FX quotes (M03a)."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import (
    CashBalanceProjectionRecord,
    JournalEntryRecord,
    JournalLineRecord,
    JournalQuantityRecord,
    LedgerAccountRecord,
    engine,
)

LedgerEnvironment = Literal["research", "simulated", "shadow", "live"]
AccountType = Literal["asset", "liability", "equity", "income", "expense", "clearing"]
EntrySide = Literal["debit", "credit"]
RoundingMode = Literal["half_even", "half_up", "toward_zero", "floor", "ceil"]


class LedgerConflictError(ValueError):
    """Raised when an immutable ledger record or idempotency key conflicts."""


class LedgerNotFoundError(ValueError):
    """Raised when a referenced ledger account or journal entry does not exist."""


class LedgerAccountDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    ledger_account_id: str = Field(min_length=1, max_length=128)
    account_type: AccountType
    currency: str = Field(min_length=3, max_length=3)
    code: str = Field(min_length=1, max_length=64)


class JournalLineDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    account_id: str = Field(min_length=1, max_length=128)
    account_type: AccountType
    side: EntrySide
    amount: str
    currency: str = Field(min_length=3, max_length=3)
    scale: int = Field(ge=0, le=12)
    memo: str | None = Field(default=None, max_length=256)


class QuantityMovementDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    account_id: str = Field(min_length=1, max_length=128)
    instrument_id: str = Field(min_length=1, max_length=128)
    quantity: str
    scale: int = Field(ge=0, le=12)


class PostJournalRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    entry_id: str = Field(min_length=1, max_length=128)
    environment: LedgerEnvironment
    idempotency_key: str = Field(min_length=1, max_length=128)
    external_event_id: str | None = Field(default=None, max_length=128)
    effective_at: str
    recorded_at: str
    description: str = Field(min_length=1, max_length=512)
    lines: list[JournalLineDTO]
    quantities: list[QuantityMovementDTO] = Field(default_factory=list)


class ReverseJournalRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    reversal_id: str = Field(min_length=1, max_length=128)
    idempotency_key: str = Field(min_length=1, max_length=128)
    effective_at: str
    recorded_at: str
    description: str = Field(min_length=1, max_length=512)


class JournalEntryResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    entry_id: str
    environment: LedgerEnvironment
    idempotency_key: str
    external_event_id: str | None
    effective_at: str
    recorded_at: str
    reverses_entry_id: str | None
    description: str
    content_hash: str
    canonical_json: str
    deduplicated: bool


class CashBalanceResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    ledger_account_id: str
    currency: str
    debit_total: str
    credit_total: str
    net_balance: str
    scale: int
    last_entry_id: str


class FxQuoteRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    amount: str
    source_currency: str = Field(min_length=3, max_length=3)
    source_scale: int = Field(ge=0, le=12)
    quote_currency: str = Field(min_length=3, max_length=3)
    rate: str
    rate_scale: int = Field(ge=0, le=12)
    target_scale: int = Field(ge=0, le=12)
    rounding_mode: RoundingMode
    policy_version: str = Field(default="1", min_length=1, max_length=64)


class FxQuoteResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    source_amount: str
    source_currency: str
    target_amount: str
    target_currency: str
    target_scale: int
    residual_quote: str
    residual_scale: int
    rate: str
    policy_version: str
    rounding_mode: str


def _env_lock_id(environment: str) -> int:
    digest = hashlib.sha256(f"maxfolio:ledger:{environment}".encode()).digest()
    return int.from_bytes(digest[:8], byteorder="big", signed=True)


def _acquire_env_lock(db: Session, environment: str, *, exclusive: bool) -> None:
    fn = "pg_advisory_xact_lock" if exclusive else "pg_advisory_xact_lock_shared"
    db.execute(text(f"SELECT {fn}(:lock_id)"), {"lock_id": _env_lock_id(environment)})


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(UTC)


def _format_iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _zero_money_str(scale: int) -> str:
    if scale == 0:
        return "0"
    return "0." + ("0" * scale)


def _require_int(value: object, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be an integer, got {type(value).__name__}")
    return value


def _row_to_entry_response(
    row: JournalEntryRecord, *, deduplicated: bool
) -> JournalEntryResponse:
    return JournalEntryResponse(
        entry_id=row.entry_id,
        environment=cast(LedgerEnvironment, row.environment),
        idempotency_key=row.idempotency_key,
        external_event_id=row.external_event_id,
        effective_at=_format_iso(row.effective_at),
        recorded_at=_format_iso(row.recorded_at),
        reverses_entry_id=row.reverses_entry_id,
        description=row.description,
        content_hash=row.content_hash,
        canonical_json=json.dumps(row.entry_json, separators=(",", ":")),
        deduplicated=deduplicated,
    )


def _apply_line_to_projection(
    db: Session,
    *,
    environment: str,
    entry_id: str,
    recorded_at: datetime,
    account_id: str,
    side: str,
    currency: str,
    amount_str: str,
    scale: int,
) -> None:
    from maxfolio_native import Money

    zero_str = _zero_money_str(scale)
    # Seed projection row idempotently so concurrent first-writes never race on PK insert.
    db.execute(
        pg_insert(CashBalanceProjectionRecord)
        .values(
            environment=environment,
            ledger_account_id=account_id,
            currency=currency,
            debit_total_str=zero_str,
            credit_total_str=zero_str,
            net_balance_str=zero_str,
            scale=scale,
            last_entry_id=entry_id,
            updated_at=recorded_at,
        )
        .on_conflict_do_nothing(
            index_elements=["environment", "ledger_account_id", "currency"]
        )
    )
    proj = db.scalars(
        select(CashBalanceProjectionRecord)
        .where(
            CashBalanceProjectionRecord.environment == environment,
            CashBalanceProjectionRecord.ledger_account_id == account_id,
            CashBalanceProjectionRecord.currency == currency,
        )
        .with_for_update()
    ).one()

    if proj.scale != scale:
        raise ValueError(
            f"scale mismatch for account {account_id!r} ({currency}): "
            f"projection scale {proj.scale} != line scale {scale}"
        )
    line_money = Money(amount_str, currency, scale)
    debit_total = Money(proj.debit_total_str, currency, proj.scale)
    credit_total = Money(proj.credit_total_str, currency, proj.scale)
    if side == "debit":
        debit_total = debit_total.add(line_money)
    else:
        credit_total = credit_total.add(line_money)
    net_balance = debit_total.sub(credit_total)

    proj.debit_total_str = debit_total.amount
    proj.credit_total_str = credit_total.amount
    proj.net_balance_str = net_balance.amount
    proj.last_entry_id = entry_id
    proj.updated_at = recorded_at


def _persist_validated_entry(
    db: Session,
    canonical_json: str,
) -> JournalEntryResponse:
    parsed = cast(dict[str, object], json.loads(canonical_json))
    environment = str(parsed["environment"])
    entry_id = str(parsed["entry_id"])
    idempotency_key = str(parsed["idempotency_key"])
    content_hash = str(parsed["content_hash"])
    recorded_at = _parse_iso(str(parsed["recorded_at"]))
    lines = cast(list[dict[str, object]], parsed["lines"])
    quantities = cast(list[dict[str, object]], parsed.get("quantities", []))

    _acquire_env_lock(db, environment, exclusive=False)

    existing_by_idem = db.scalars(
        select(JournalEntryRecord).where(
            JournalEntryRecord.environment == environment,
            JournalEntryRecord.idempotency_key == idempotency_key,
        )
    ).first()
    if existing_by_idem is not None:
        if existing_by_idem.content_hash != content_hash:
            raise LedgerConflictError(
                f"idempotency_key {idempotency_key!r} in {environment!r} "
                f"conflicts with existing entry {existing_by_idem.entry_id!r}"
            )
        return _row_to_entry_response(existing_by_idem, deduplicated=True)

    reverses_entry_id_raw = parsed.get("reverses_entry_id")
    reverses_entry_id = (
        str(reverses_entry_id_raw) if reverses_entry_id_raw is not None else None
    )
    if reverses_entry_id is not None:
        existing_rev = db.scalars(
            select(JournalEntryRecord).where(
                JournalEntryRecord.environment == environment,
                JournalEntryRecord.reverses_entry_id == reverses_entry_id,
            )
        ).first()
        if existing_rev is not None:
            raise LedgerConflictError(
                f"entry {reverses_entry_id!r} in {environment!r} "
                f"was already reversed by {existing_rev.entry_id!r}"
            )

    for line in lines:
        acct_id = str(line["account_id"])
        acct_row = db.get(LedgerAccountRecord, (environment, acct_id))
        if acct_row is None:
            raise LedgerNotFoundError(
                f"unknown ledger_account {acct_id!r} in environment {environment!r}"
            )
        line_ccy = str(line["currency"])
        if acct_row.currency != line_ccy:
            raise ValueError(
                f"currency mismatch for account {acct_id!r}: "
                f"account currency {acct_row.currency} != line currency {line_ccy}"
            )
        line_type = str(line["account_type"])
        if acct_row.account_type != line_type:
            raise ValueError(
                f"account_type mismatch for account {acct_id!r}: "
                f"account type {acct_row.account_type} != line type {line_type}"
            )

    for mov in quantities:
        acct_id = str(mov["account_id"])
        if db.get(LedgerAccountRecord, (environment, acct_id)) is None:
            raise LedgerNotFoundError(
                f"unknown ledger_account {acct_id!r} in environment {environment!r}"
            )

    external_event_raw = parsed.get("external_event_id")
    record = JournalEntryRecord(
        environment=environment,
        entry_id=entry_id,
        idempotency_key=idempotency_key,
        external_event_id=str(external_event_raw)
        if external_event_raw is not None
        else None,
        effective_at=_parse_iso(str(parsed["effective_at"])),
        recorded_at=recorded_at,
        reverses_entry_id=reverses_entry_id,
        description=str(parsed["description"]),
        content_hash=content_hash,
        entry_json=parsed,
    )
    db.add(record)
    db.flush()

    indexed_lines = list(enumerate(lines))
    for idx, line in indexed_lines:
        memo_raw = line.get("memo")
        db.add(
            JournalLineRecord(
                environment=environment,
                entry_id=entry_id,
                line_index=idx,
                ledger_account_id=str(line["account_id"]),
                side=str(line["side"]),
                currency=str(line["currency"]),
                amount_str=str(line["amount"]),
                scale=_require_int(line["scale"], "scale"),
                memo=str(memo_raw) if memo_raw is not None else None,
            )
        )
    # Lock and update projection rows in deterministic (account_id, currency) order.
    for _idx, line in sorted(
        indexed_lines,
        key=lambda pair: (str(pair[1]["account_id"]), str(pair[1]["currency"])),
    ):
        _apply_line_to_projection(
            db,
            environment=environment,
            entry_id=entry_id,
            recorded_at=recorded_at,
            account_id=str(line["account_id"]),
            side=str(line["side"]),
            currency=str(line["currency"]),
            amount_str=str(line["amount"]),
            scale=_require_int(line["scale"], "scale"),
        )

    for idx, mov in enumerate(quantities):
        db.add(
            JournalQuantityRecord(
                environment=environment,
                entry_id=entry_id,
                movement_index=idx,
                ledger_account_id=str(mov["account_id"]),
                instrument_id=str(mov["instrument_id"]),
                quantity_str=str(mov["quantity"]),
                scale=_require_int(mov["scale"], "scale"),
            )
        )

    db.flush()
    return _row_to_entry_response(record, deduplicated=False)


def _handle_entry_integrity_error(
    db: Session, exc: IntegrityError, canonical_json: str
) -> JournalEntryResponse:
    from .outcomes import constraint_name

    parsed = cast(dict[str, object], json.loads(canonical_json))
    environment = str(parsed["environment"])
    entry_id = str(parsed["entry_id"])
    idempotency_key = str(parsed["idempotency_key"])
    content_hash = str(parsed["content_hash"])
    cname = constraint_name(exc)

    if cname == "uq_journal_entries_idempotency":
        existing = db.scalars(
            select(JournalEntryRecord).where(
                JournalEntryRecord.environment == environment,
                JournalEntryRecord.idempotency_key == idempotency_key,
            )
        ).first()
        if existing is not None:
            if existing.content_hash != content_hash:
                raise LedgerConflictError(
                    f"idempotency_key {idempotency_key!r} in {environment!r} "
                    f"conflicts with existing entry {existing.entry_id!r}"
                ) from None
            return _row_to_entry_response(existing, deduplicated=True)
    if cname == "journal_entries_pkey":
        existing_pk = db.get(JournalEntryRecord, (environment, entry_id))
        if existing_pk is not None:
            if existing_pk.content_hash != content_hash:
                raise LedgerConflictError(
                    f"entry_id {entry_id!r} in {environment!r} "
                    "conflicts with existing entry"
                ) from None
            return _row_to_entry_response(existing_pk, deduplicated=True)
    if cname == "uq_journal_entries_single_reversal":
        reverses_id = parsed.get("reverses_entry_id")
        raise LedgerConflictError(
            f"entry {reverses_id!r} in {environment!r} was already reversed"
        ) from None
    raise exc


def create_ledger_account(req: LedgerAccountDTO) -> LedgerAccountDTO:
    if (
        len(req.currency) != 3
        or not req.currency.isupper()
        or not req.currency.isalpha()
    ):
        raise ValueError(f"invalid currency code: {req.currency!r}")
    code = req.code.strip()
    if not code:
        raise ValueError("code must be non-empty")
    normalized = LedgerAccountDTO(
        environment=req.environment,
        ledger_account_id=req.ledger_account_id,
        account_type=req.account_type,
        currency=req.currency,
        code=code,
    )

    with Session(engine()) as db:
        try:
            with db.begin_nested():
                db.add(
                    LedgerAccountRecord(
                        environment=normalized.environment,
                        ledger_account_id=normalized.ledger_account_id,
                        account_type=normalized.account_type,
                        currency=normalized.currency,
                        code=normalized.code,
                    )
                )
                db.flush()
            db.commit()
            return normalized
        except IntegrityError:
            db.rollback()
            existing = db.get(
                LedgerAccountRecord,
                (normalized.environment, normalized.ledger_account_id),
            )
            if existing is None:
                raise
            if (
                existing.account_type != normalized.account_type
                or existing.currency != normalized.currency
                or existing.code != normalized.code
            ):
                raise LedgerConflictError(
                    f"ledger_account ({normalized.environment!r}, {normalized.ledger_account_id!r}) "
                    "conflicts with existing account"
                ) from None
            return normalized


def post_journal_entry(req: PostJournalRequest) -> JournalEntryResponse:
    from maxfolio_native import validate_and_post_journal_json

    canonical_json = validate_and_post_journal_json(req.model_dump_json())
    with Session(engine()) as db:
        try:
            with db.begin_nested():
                result = _persist_validated_entry(db, canonical_json)
            db.commit()
            return result
        except IntegrityError as exc:
            db.rollback()
            return _handle_entry_integrity_error(db, exc, canonical_json)


def reverse_journal_entry(
    environment: LedgerEnvironment,
    entry_id: str,
    req: ReverseJournalRequest,
) -> JournalEntryResponse:
    from maxfolio_native import build_reversal_journal_json

    with Session(engine()) as db:
        original = db.get(JournalEntryRecord, (environment, entry_id))
        if original is None:
            raise LedgerNotFoundError(
                f"unknown journal entry {entry_id!r} in environment {environment!r}"
            )
        original_json = json.dumps(original.entry_json, separators=(",", ":"))
        rev_json = build_reversal_journal_json(
            original_json,
            req.reversal_id,
            req.idempotency_key,
            req.effective_at,
            req.recorded_at,
            req.description,
        )
        try:
            with db.begin_nested():
                result = _persist_validated_entry(db, rev_json)
            db.commit()
            return result
        except IntegrityError as exc:
            db.rollback()
            return _handle_entry_integrity_error(db, exc, rev_json)


def get_journal_entry(
    environment: LedgerEnvironment, entry_id: str
) -> JournalEntryResponse | None:
    with Session(engine()) as db:
        row = db.get(JournalEntryRecord, (environment, entry_id))
        if row is None:
            return None
        return _row_to_entry_response(row, deduplicated=False)


def _fetch_balance_rows(
    db: Session,
    environment: LedgerEnvironment,
    ledger_account_id: str | None = None,
) -> list[CashBalanceResponse]:
    stmt = select(CashBalanceProjectionRecord).where(
        CashBalanceProjectionRecord.environment == environment
    )
    if ledger_account_id is not None:
        stmt = stmt.where(
            CashBalanceProjectionRecord.ledger_account_id == ledger_account_id
        )
    stmt = stmt.order_by(
        CashBalanceProjectionRecord.ledger_account_id,
        CashBalanceProjectionRecord.currency,
    )
    rows = db.scalars(stmt).all()
    return [
        CashBalanceResponse(
            environment=cast(LedgerEnvironment, r.environment),
            ledger_account_id=r.ledger_account_id,
            currency=r.currency,
            debit_total=r.debit_total_str,
            credit_total=r.credit_total_str,
            net_balance=r.net_balance_str,
            scale=r.scale,
            last_entry_id=r.last_entry_id,
        )
        for r in rows
    ]


def list_cash_balances(
    environment: LedgerEnvironment, ledger_account_id: str | None = None
) -> list[CashBalanceResponse]:
    with Session(engine()) as db:
        return _fetch_balance_rows(db, environment, ledger_account_id=ledger_account_id)


def rebuild_cash_balances(environment: LedgerEnvironment) -> list[CashBalanceResponse]:
    with Session(engine()) as db:
        with db.begin():
            _acquire_env_lock(db, environment, exclusive=True)
            db.execute(
                delete(CashBalanceProjectionRecord).where(
                    CashBalanceProjectionRecord.environment == environment
                )
            )
            rows = db.execute(
                select(JournalLineRecord, JournalEntryRecord.recorded_at)
                .join(
                    JournalEntryRecord,
                    (JournalLineRecord.environment == JournalEntryRecord.environment)
                    & (JournalLineRecord.entry_id == JournalEntryRecord.entry_id),
                )
                .where(JournalLineRecord.environment == environment)
                .order_by(
                    JournalEntryRecord.recorded_at,
                    JournalEntryRecord.entry_id,
                    JournalLineRecord.line_index,
                )
            ).all()
            for line, recorded_at in rows:
                _apply_line_to_projection(
                    db,
                    environment=line.environment,
                    entry_id=line.entry_id,
                    recorded_at=recorded_at,
                    account_id=line.ledger_account_id,
                    side=line.side,
                    currency=line.currency,
                    amount_str=line.amount_str,
                    scale=line.scale,
                )
            return _fetch_balance_rows(db, environment)


def quote_fx(req: FxQuoteRequest) -> FxQuoteResponse:
    from maxfolio_native import convert_fx_quote

    raw = convert_fx_quote(
        req.amount,
        req.source_currency,
        req.source_scale,
        req.quote_currency,
        req.rate,
        req.rate_scale,
        req.target_scale,
        req.rounding_mode,
        req.policy_version,
    )
    return FxQuoteResponse(
        source_amount=str(raw["source_amount"]),
        source_currency=str(raw["source_currency"]),
        target_amount=str(raw["target_amount"]),
        target_currency=str(raw["target_currency"]),
        target_scale=int(str(raw["target_scale"])),
        residual_quote=str(raw["residual_quote"]),
        residual_scale=int(str(raw["residual_scale"])),
        rate=str(raw["rate"]),
        policy_version=str(raw["policy_version"]),
        rounding_mode=str(raw["rounding_mode"]),
    )
