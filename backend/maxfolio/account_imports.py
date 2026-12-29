"""Multi-format account transaction import parsers (CSV, XLSX, JSON, OFX),
canonical Rust-backed deduplication preview, and idempotent commit (M08a, Q117, Q118).
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal, cast
from uuid import uuid4

from ofxtools.Parser import OFXTree  # type: ignore[import-untyped]
from openpyxl import load_workbook  # type: ignore[import-untyped]
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import AccountImportBatchRecord, AccountRecord, AccountTransactionRecord

ImportFormat = Literal["csv", "xlsx", "json", "ofx"]
ImportStatus = Literal["previewed", "committed", "discarded"]
DedupClass = Literal["new", "duplicate_in_batch", "duplicate_existing", "invalid"]
TxKind = Literal[
    "buy", "sell", "dividend", "deposit", "withdrawal", "fee", "adjustment"
]
CompletenessFlag = Literal["complete", "partial", "missing_gap", "unverified"]

MAX_IMPORT_BYTES = 5 * 1024 * 1024  # 5 MiB cap
MAX_IMPORT_ROWS = 5_000
_VALID_TX_KINDS: frozenset[str] = frozenset(
    {"buy", "sell", "dividend", "deposit", "withdrawal", "fee", "adjustment"}
)


class ImportErrorBase(ValueError):
    """Base error for account import operations."""


class ImportFormatError(ImportErrorBase):
    """Raised when an import payload is malformed, oversized, or unsupported."""


class ImportNotFoundError(ImportErrorBase):
    """Raised when an import batch or target account is missing."""


class ImportCandidateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    row_index: int
    account_id: str
    tx_kind: str
    symbol: str | None = None
    quantity: str
    price: str | None = None
    amount: str
    currency: str
    trade_date: str
    external_tx_id: str | None = None
    raw_error: str | None = None


class ClassifiedImportRowDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    row_index: int
    fingerprint: str
    classification: DedupClass
    reason: str | None = None
    candidate: ImportCandidateDTO


class ImportPreviewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    import_id: str
    account_id: str
    format: ImportFormat
    filename: str
    file_sha256: str
    status: ImportStatus
    total_rows: int
    new_rows: int
    duplicate_in_batch_rows: int
    duplicate_existing_rows: int
    invalid_rows: int
    rows: list[ClassifiedImportRowDTO]
    created_at: str
    committed_at: str | None = None


class ImportPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    format: ImportFormat
    filename: str = Field(min_length=1, max_length=256)
    content: str = Field(min_length=1)
    content_encoding: Literal["utf8", "base64"] = "utf8"
    completeness_flag: CompletenessFlag = "unverified"


class ImportCommitResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    import_id: str
    account_id: str
    status: ImportStatus
    committed_rows: int
    skipped_duplicate_rows: int
    invalid_rows: int
    committed_at: str


def _parse_decimal_str(raw: object, *, allow_none: bool = False) -> str | None:
    if raw is None:
        return None if allow_none else "0"
    text = str(raw).strip()
    if not text:
        return None if allow_none else "0"
    try:
        dec = Decimal(text)
    except InvalidOperation as exc:
        raise ImportFormatError(f"invalid decimal value: {text!r}") from exc
    if not dec.is_finite():
        raise ImportFormatError(f"non-finite decimal value: {text!r}")
    return str(dec)


def _normalize_row(
    row_index: int, account_id: str, raw: dict[str, object]
) -> ImportCandidateDTO:
    norm = {str(k).strip().lower(): v for k, v in raw.items()}
    try:
        tx_kind = (
            str(norm.get("tx_kind") or norm.get("kind") or norm.get("type") or "")
            .strip()
            .lower()
        )
        if tx_kind not in _VALID_TX_KINDS:
            raise ImportFormatError(f"unsupported tx_kind {tx_kind!r}")

        symbol_raw = norm.get("symbol")
        symbol = (
            str(symbol_raw).strip().upper()
            if symbol_raw is not None and str(symbol_raw).strip()
            else None
        )

        quantity = _parse_decimal_str(norm.get("quantity", "0")) or "0"
        price = _parse_decimal_str(norm.get("price"), allow_none=True)
        amount = _parse_decimal_str(norm.get("amount", "0")) or "0"
        currency = str(norm.get("currency") or "USD").strip().upper()
        trade_date = str(norm.get("trade_date") or norm.get("date") or "").strip()
        if not trade_date:
            raise ImportFormatError("missing trade_date")
        try:
            datetime.strptime(trade_date, "%Y-%m-%d")
        except ValueError as exc:
            raise ImportFormatError(
                f"invalid trade_date format {trade_date!r}; expected YYYY-MM-DD"
            ) from exc

        ext_raw = norm.get("external_tx_id") or norm.get("fitid") or norm.get("tx_id")
        ext_id = (
            str(ext_raw).strip()
            if ext_raw is not None and str(ext_raw).strip()
            else None
        )

        return ImportCandidateDTO(
            row_index=row_index,
            account_id=account_id,
            tx_kind=tx_kind,
            symbol=symbol,
            quantity=quantity,
            price=price,
            amount=amount,
            currency=currency,
            trade_date=trade_date,
            external_tx_id=ext_id,
            raw_error=None,
        )
    except ImportFormatError as exc:
        return ImportCandidateDTO(
            row_index=row_index,
            account_id=account_id,
            tx_kind=str(norm.get("tx_kind") or "adjustment").strip().lower(),
            symbol=None,
            quantity="0",
            price=None,
            amount="0",
            currency=str(norm.get("currency") or "USD").strip().upper() or "USD",
            trade_date=str(norm.get("trade_date") or norm.get("date") or "").strip(),
            external_tx_id=None,
            raw_error=str(exc),
        )


def _decode_bytes(req: ImportPreviewRequest) -> bytes:
    if req.content_encoding == "base64":
        try:
            data = base64.b64decode(req.content, validate=True)
        except Exception as exc:
            raise ImportFormatError("invalid base64 payload") from exc
    else:
        data = req.content.encode("utf-8")
    if len(data) > MAX_IMPORT_BYTES:
        raise ImportFormatError(
            f"import payload exceeds maximum size of {MAX_IMPORT_BYTES} bytes"
        )
    return data


def _parse_csv(account_id: str, data: bytes) -> list[ImportCandidateDTO]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportFormatError("CSV must be valid UTF-8") from exc
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ImportFormatError("CSV is missing header row")
    rows: list[ImportCandidateDTO] = []
    for idx, row in enumerate(reader):
        if idx >= MAX_IMPORT_ROWS:
            raise ImportFormatError(f"import exceeds maximum of {MAX_IMPORT_ROWS} rows")
        rows.append(_normalize_row(idx, account_id, dict(row)))
    return rows


def _parse_json(account_id: str, data: bytes) -> list[ImportCandidateDTO]:
    try:
        parsed: object = cast(object, json.loads(data.decode("utf-8")))
    except Exception as exc:
        raise ImportFormatError("JSON payload is malformed") from exc

    raw_rows: list[object]
    if isinstance(parsed, list):
        raw_rows = cast(list[object], parsed)
    elif isinstance(parsed, dict):
        parsed_dict = cast(dict[str, object], parsed)
        inner = parsed_dict.get("transactions")
        if not isinstance(inner, list):
            raise ImportFormatError("JSON object must contain a 'transactions' list")
        raw_rows = cast(list[object], inner)
    else:
        raise ImportFormatError(
            "JSON payload must be a list or {'transactions': [...]}"
        )

    if len(raw_rows) > MAX_IMPORT_ROWS:
        raise ImportFormatError(f"import exceeds maximum of {MAX_IMPORT_ROWS} rows")

    rows: list[ImportCandidateDTO] = []
    for idx, item in enumerate(raw_rows):
        if not isinstance(item, dict):
            rows.append(
                ImportCandidateDTO(
                    row_index=idx,
                    account_id=account_id,
                    tx_kind="adjustment",
                    quantity="0",
                    amount="0",
                    currency="USD",
                    trade_date="",
                    raw_error="row is not a JSON object",
                )
            )
            continue
        rows.append(_normalize_row(idx, account_id, cast(dict[str, object], item)))
    return rows


def _parse_xlsx(account_id: str, data: bytes) -> list[ImportCandidateDTO]:
    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:
        raise ImportFormatError(f"failed to parse XLSX workbook: {exc}") from exc
    try:
        sheet = wb.active
        if sheet is None:
            raise ImportFormatError("XLSX workbook has no active sheet")
        iterator = sheet.iter_rows(values_only=True)
        header_row = next(iterator, None)
        if not header_row:
            raise ImportFormatError("XLSX sheet is missing header row")
        headers = [
            str(cell).strip().lower() if cell is not None else "" for cell in header_row
        ]
        rows: list[ImportCandidateDTO] = []
        for values in iterator:
            if all(v is None for v in values):
                continue
            if len(rows) >= MAX_IMPORT_ROWS:
                raise ImportFormatError(
                    f"import exceeds maximum of {MAX_IMPORT_ROWS} rows"
                )
            row_dict: dict[str, object] = {
                headers[col_i]: values[col_i]
                for col_i in range(min(len(headers), len(values)))
                if headers[col_i]
            }
            rows.append(_normalize_row(len(rows), account_id, row_dict))
        return rows
    finally:
        wb.close()


def _ofx_attr(obj: object, name: str, default: object = None) -> object:
    return cast(object, getattr(obj, name, default))


def _ofx_date(value: object) -> str:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    return ""


def _parse_ofx(account_id: str, data: bytes) -> list[ImportCandidateDTO]:
    parser = OFXTree()
    try:
        parser.parse(io.BytesIO(data))
        ofx: object = cast(object, parser.convert())
    except Exception as exc:
        raise ImportFormatError(f"failed to parse OFX document: {exc}") from exc

    rows: list[ImportCandidateDTO] = []
    idx = 0
    statements = cast(
        tuple[object, ...] | list[object], _ofx_attr(ofx, "statements", ())
    )
    for stmt in statements:
        currency = str(_ofx_attr(stmt, "currency") or "USD").strip().upper()
        # Bank / checking transactions
        bank_txs = cast(
            tuple[object, ...] | list[object], _ofx_attr(stmt, "transactions", ())
        )
        for tx in bank_txs:
            if idx >= MAX_IMPORT_ROWS:
                raise ImportFormatError(
                    f"import exceeds maximum of {MAX_IMPORT_ROWS} rows"
                )
            raw_amt = _ofx_attr(tx, "trnamt")
            amt_str = str(raw_amt) if raw_amt is not None else "0"
            trntype = str(_ofx_attr(tx, "trntype") or "").upper()
            if trntype in {"CREDIT", "DEP", "DIRECTDEP"}:
                tx_kind = "deposit"
            elif trntype in {"DEBIT", "CHECK", "ATM", "PAYMENT"}:
                tx_kind = "withdrawal"
            elif trntype == "DIV":
                tx_kind = "dividend"
            elif trntype == "FEE":
                tx_kind = "fee"
            else:
                tx_kind = "adjustment"
            trade_date = _ofx_date(_ofx_attr(tx, "dtposted"))
            rows.append(
                _normalize_row(
                    idx,
                    account_id,
                    {
                        "tx_kind": tx_kind,
                        "symbol": None,
                        "quantity": "0",
                        "price": None,
                        "amount": amt_str,
                        "currency": currency,
                        "trade_date": trade_date,
                        "external_tx_id": _ofx_attr(tx, "fitid"),
                    },
                )
            )
            idx += 1
        # Investment transactions (invstmt)
        inv_txs = cast(
            tuple[object, ...] | list[object], _ofx_attr(stmt, "invtranlist") or ()
        )
        for tx in inv_txs:
            if idx >= MAX_IMPORT_ROWS:
                raise ImportFormatError(
                    f"import exceeds maximum of {MAX_IMPORT_ROWS} rows"
                )
            cls_name = type(tx).__name__.lower()
            tx_kind = (
                "buy"
                if "buy" in cls_name
                else "sell"
                if "sell" in cls_name
                else "adjustment"
            )
            if "income" in cls_name:
                tx_kind = "dividend"
            units = _ofx_attr(tx, "units")
            unitprice = _ofx_attr(tx, "unitprice")
            total = _ofx_attr(tx, "total")
            secid = _ofx_attr(tx, "secid")
            symbol = _ofx_attr(secid, "uniqueid") if secid is not None else None
            rows.append(
                _normalize_row(
                    idx,
                    account_id,
                    {
                        "tx_kind": tx_kind,
                        "symbol": symbol,
                        "quantity": str(units) if units is not None else "0",
                        "price": str(unitprice) if unitprice is not None else None,
                        "amount": str(total) if total is not None else "0",
                        "currency": currency,
                        "trade_date": _ofx_date(_ofx_attr(tx, "dttrade")),
                        "external_tx_id": _ofx_attr(tx, "fitid"),
                    },
                )
            )
            idx += 1
    return rows


def parse_import_candidates(
    account_id: str, req: ImportPreviewRequest
) -> tuple[list[ImportCandidateDTO], str]:
    data = _decode_bytes(req)
    file_sha256 = hashlib.sha256(data).hexdigest()
    if req.format == "csv":
        return _parse_csv(account_id, data), file_sha256
    if req.format == "json":
        return _parse_json(account_id, data), file_sha256
    if req.format == "xlsx":
        return _parse_xlsx(account_id, data), file_sha256
    if req.format == "ofx":
        return _parse_ofx(account_id, data), file_sha256
    raise ImportFormatError(f"unsupported import format: {req.format!r}")


def preview_account_import(
    db: Session,
    account_id: str,
    req: ImportPreviewRequest,
    *,
    now: datetime | None = None,
) -> ImportPreviewResponse:
    if db.get(AccountRecord, account_id) is None:
        raise ImportNotFoundError(f"account {account_id!r} not found")

    candidates, file_sha256 = parse_import_candidates(account_id, req)
    existing_fps = set(
        db.scalars(
            select(AccountTransactionRecord.fingerprint).where(
                AccountTransactionRecord.account_id == account_id
            )
        ).all()
    )

    payload = json.dumps(
        {
            "candidates": [c.model_dump(mode="json") for c in candidates],
            "existing_fingerprints": sorted(existing_fps),
        }
    )
    try:
        import maxfolio_native

        decoded_raw = cast(
            object, json.loads(maxfolio_native.account_classify_import_json(payload))
        )
    except ImportError as exc:
        raise ImportFormatError("native import engine unavailable") from exc
    except Exception as exc:
        raise ImportFormatError(f"native import classification failed: {exc}") from exc
    if not isinstance(decoded_raw, dict):
        raise ImportFormatError("native import classification returned non-object JSON")
    rust_summary = cast(dict[str, object], decoded_raw)
    required_keys = {
        "rows",
        "total",
        "new_count",
        "duplicate_in_batch_count",
        "duplicate_existing_count",
        "invalid_count",
    }
    if not required_keys.issubset(rust_summary.keys()):
        raise ImportFormatError(
            "native import classification missing required summary keys"
        )
    rows_obj = rust_summary["rows"]
    if not isinstance(rows_obj, list):
        raise ImportFormatError("native import classification 'rows' must be a list")
    try:
        classified_rows = [
            ClassifiedImportRowDTO.model_validate(r)
            for r in cast(list[object], rows_obj)
        ]
    except Exception as exc:
        raise ImportFormatError(
            f"native import classification returned invalid row schema: {exc}"
        ) from exc

    created_at = (now or datetime.now(UTC)).astimezone(UTC)
    import_id = f"imp-{uuid4().hex[:16]}"

    record = AccountImportBatchRecord(
        import_id=import_id,
        account_id=account_id,
        format=req.format,
        filename=req.filename,
        file_sha256=file_sha256,
        status="previewed",
        total_rows=int(cast(int, rust_summary["total"])),
        new_rows=int(cast(int, rust_summary["new_count"])),
        duplicate_in_batch_rows=int(
            cast(int, rust_summary["duplicate_in_batch_count"])
        ),
        duplicate_existing_rows=int(
            cast(int, rust_summary["duplicate_existing_count"])
        ),
        invalid_rows=int(cast(int, rust_summary["invalid_count"])),
        preview_json={
            "completeness_flag": req.completeness_flag,
            "rows": [r.model_dump(mode="json") for r in classified_rows],
        },
        created_at=created_at,
        committed_at=None,
    )
    db.add(record)
    db.commit()

    return ImportPreviewResponse(
        import_id=import_id,
        account_id=account_id,
        format=req.format,
        filename=req.filename,
        file_sha256=file_sha256,
        status="previewed",
        total_rows=record.total_rows,
        new_rows=record.new_rows,
        duplicate_in_batch_rows=record.duplicate_in_batch_rows,
        duplicate_existing_rows=record.duplicate_existing_rows,
        invalid_rows=record.invalid_rows,
        rows=classified_rows,
        created_at=created_at.isoformat(),
        committed_at=None,
    )


def commit_account_import(
    db: Session,
    account_id: str,
    import_id: str,
    *,
    now: datetime | None = None,
) -> ImportCommitResponse:
    batch = db.scalar(
        select(AccountImportBatchRecord)
        .where(
            AccountImportBatchRecord.import_id == import_id,
            AccountImportBatchRecord.account_id == account_id,
        )
        .with_for_update()
    )
    if batch is None:
        raise ImportNotFoundError(
            f"import batch {import_id!r} not found for account {account_id!r}"
        )
    if batch.status == "discarded":
        raise ImportFormatError(
            f"import batch {import_id!r} is discarded and cannot be committed"
        )
    committed_at = (now or datetime.now(UTC)).astimezone(UTC)
    if batch.status == "committed":
        return ImportCommitResponse(
            import_id=batch.import_id,
            account_id=batch.account_id,
            status="committed",
            committed_rows=0,
            skipped_duplicate_rows=batch.duplicate_in_batch_rows
            + batch.duplicate_existing_rows,
            invalid_rows=batch.invalid_rows,
            committed_at=(batch.committed_at or committed_at).isoformat(),
        )

    completeness = str(batch.preview_json.get("completeness_flag") or "unverified")
    rows_raw = cast(list[dict[str, object]], batch.preview_json.get("rows") or [])
    committed = 0
    skipped = 0
    for row_obj in rows_raw:
        row = ClassifiedImportRowDTO.model_validate(row_obj)
        if row.classification != "new":
            if row.classification in {"duplicate_in_batch", "duplicate_existing"}:
                skipped += 1
            continue
        tx = AccountTransactionRecord(
            transaction_id=f"tx-{uuid4().hex[:16]}",
            account_id=account_id,
            fingerprint=row.fingerprint,
            tx_kind=row.candidate.tx_kind,
            symbol=row.candidate.symbol,
            quantity=row.candidate.quantity,
            price=row.candidate.price,
            amount=row.candidate.amount,
            currency=row.candidate.currency,
            trade_date=row.candidate.trade_date,
            external_tx_id=row.candidate.external_tx_id,
            source_import_id=import_id,
            completeness_flag=completeness,
            recorded_at=committed_at,
        )
        try:
            with db.begin_nested():
                db.add(tx)
                db.flush()
            committed += 1
        except IntegrityError:
            skipped += 1

    batch.status = "committed"
    batch.committed_at = committed_at
    acct = db.get(AccountRecord, account_id)
    if acct is not None:
        acct.last_synced_at = committed_at
        if completeness in {"complete", "partial", "missing_gap", "unverified"}:
            acct.history_completeness = completeness
    db.commit()

    return ImportCommitResponse(
        import_id=batch.import_id,
        account_id=batch.account_id,
        status="committed",
        committed_rows=committed,
        skipped_duplicate_rows=skipped,
        invalid_rows=batch.invalid_rows,
        committed_at=committed_at.isoformat(),
    )


def list_account_imports(db: Session, account_id: str) -> list[ImportPreviewResponse]:
    if db.get(AccountRecord, account_id) is None:
        raise ImportNotFoundError(f"account {account_id!r} not found")
    batches = db.scalars(
        select(AccountImportBatchRecord)
        .where(AccountImportBatchRecord.account_id == account_id)
        .order_by(AccountImportBatchRecord.created_at.desc())
    ).all()
    out: list[ImportPreviewResponse] = []
    for b in batches:
        rows_raw = cast(list[dict[str, object]], b.preview_json.get("rows") or [])
        out.append(
            ImportPreviewResponse(
                import_id=b.import_id,
                account_id=b.account_id,
                format=cast(ImportFormat, b.format),
                filename=b.filename,
                file_sha256=b.file_sha256,
                status=cast(ImportStatus, b.status),
                total_rows=b.total_rows,
                new_rows=b.new_rows,
                duplicate_in_batch_rows=b.duplicate_in_batch_rows,
                duplicate_existing_rows=b.duplicate_existing_rows,
                invalid_rows=b.invalid_rows,
                rows=[ClassifiedImportRowDTO.model_validate(r) for r in rows_raw],
                created_at=b.created_at.isoformat(),
                committed_at=b.committed_at.isoformat() if b.committed_at else None,
            )
        )
    return out
