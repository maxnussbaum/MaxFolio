from __future__ import annotations

import base64
import io
import json
from datetime import UTC, datetime

import pytest
from maxfolio.account_imports import (
    ImportFormatError,
    ImportPreviewRequest,
    commit_account_import,
    list_account_imports,
    preview_account_import,
)
from maxfolio.accounts import (
    AccountCreateRequest,
    HouseholdOwnerCreateRequest,
    create_account,
    create_household_owner,
    list_transactions,
)
from maxfolio.db import Base
from openpyxl import Workbook  # type: ignore[import-untyped]
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

_FIXED_NOW = datetime(2026, 1, 15, 16, 0, tzinfo=UTC)


def _make_session() -> Session:
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    session = Session(eng)
    create_household_owner(
        session,
        HouseholdOwnerCreateRequest(
            owner_id="owner-1", display_label="Primary Operator", is_primary=True
        ),
        now=_FIXED_NOW,
    )
    create_account(
        session,
        AccountCreateRequest(
            account_id="acct-ro-1",
            owner_id="owner-1",
            provider_id="manual_direct_v1",
            label="External Tracking",
            tax_type_id="manual_tracking",
            permission_level="read_only",
            environment="shadow",
        ),
        now=_FIXED_NOW,
    )
    return session


def test_csv_preview_dedup_and_idempotent_commit() -> None:
    session = _make_session()
    csv_text = (
        "tx_kind,symbol,quantity,price,amount,currency,trade_date,external_tx_id\n"
        "buy,EQ_CORE,10,100,1000,USD,2026-01-10,TX-1\n"
        "buy,eq_core,10.00,100.0,1000.00,usd,2026-01-10,TX-1\n"
        "bad_kind,EQ_CORE,1,100,100,USD,2026-01-11,TX-2\n"
    )
    preview = preview_account_import(
        session,
        "acct-ro-1",
        ImportPreviewRequest(format="csv", filename="sample.csv", content=csv_text),
        now=_FIXED_NOW,
    )
    assert preview.total_rows == 3
    assert preview.new_rows == 1
    assert preview.duplicate_in_batch_rows == 1
    assert preview.invalid_rows == 1

    committed = commit_account_import(
        session, "acct-ro-1", preview.import_id, now=_FIXED_NOW
    )
    assert committed.committed_rows == 1
    assert committed.skipped_duplicate_rows == 1

    # Re-committing same batch is idempotent
    recommitted = commit_account_import(
        session, "acct-ro-1", preview.import_id, now=_FIXED_NOW
    )
    assert recommitted.committed_rows == 0

    # Re-previewing identical JSON flags duplicate_existing across formats!
    json_payload = json.dumps(
        [
            {
                "tx_kind": "buy",
                "symbol": "EQ_CORE",
                "quantity": "10",
                "price": "100",
                "amount": "1000",
                "currency": "USD",
                "trade_date": "2026-01-10",
                "external_tx_id": "TX-1",
            },
            {
                "tx_kind": "dividend",
                "symbol": "EQ_CORE",
                "quantity": "0",
                "amount": "25.50",
                "currency": "USD",
                "trade_date": "2026-01-12",
                "external_tx_id": "TX-3",
            },
        ]
    )
    preview2 = preview_account_import(
        session,
        "acct-ro-1",
        ImportPreviewRequest(
            format="json",
            filename="sample.json",
            content=json_payload,
            completeness_flag="partial",
        ),
        now=_FIXED_NOW,
    )
    assert preview2.duplicate_existing_rows == 1
    assert preview2.new_rows == 1

    commit_account_import(session, "acct-ro-1", preview2.import_id, now=_FIXED_NOW)
    assert len(list_transactions(session, "acct-ro-1")) == 2
    assert len(list_account_imports(session, "acct-ro-1")) == 2


def test_xlsx_import_preview_parses_workbook() -> None:
    session = _make_session()
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(
        [
            "tx_kind",
            "symbol",
            "quantity",
            "price",
            "amount",
            "currency",
            "trade_date",
            "external_tx_id",
        ]
    )
    ws.append(["buy", "BOND_CORE", 5, 100, 500, "USD", "2026-01-14", "XLSX-1"])
    ws.append(["buy", "BOND_CORE", 5, 100, 500, "USD", "2026-01-14", "XLSX-1"])
    buf = io.BytesIO()
    wb.save(buf)
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")

    preview = preview_account_import(
        session,
        "acct-ro-1",
        ImportPreviewRequest(
            format="xlsx",
            filename="stmt.xlsx",
            content=encoded,
            content_encoding="base64",
        ),
        now=_FIXED_NOW,
    )
    assert preview.total_rows == 2
    assert preview.new_rows == 1
    assert preview.duplicate_in_batch_rows == 1


def test_ofx_import_preview_parses_bank_statement() -> None:
    session = _make_session()
    ofx_xml = """OFXHEADER:100
DATA:OFXSGML
VERSION:102
SECURITY:NONE
ENCODING:USASCII
CHARSET:1252
COMPRESSION:NONE
OLDFILEUID:NONE
NEWFILEUID:NONE

<OFX>
  <SIGNONMSGSRSV1>
    <SONRS>
      <STATUS><CODE>0<SEVERITY>INFO</STATUS>
      <DTSERVER>20260115120000
      <LANGUAGE>ENG
    </SONRS>
  </SIGNONMSGSRSV1>
  <BANKMSGSRSV1>
    <STMTTRNRS>
      <TRNUID>1001
      <STATUS><CODE>0<SEVERITY>INFO</STATUS>
      <STMTRS>
        <CURDEF>USD
        <BANKACCTFROM>
          <BANKID>123456789
          <ACCTID>000111222
          <ACCTTYPE>CHECKING
        </BANKACCTFROM>
        <BANKTRANLIST>
          <DTSTART>20260101000000
          <DTEND>20260115000000
          <STMTTRN>
            <TRNTYPE>CREDIT
            <DTPOSTED>20260105120000
            <TRNAMT>1000.00
            <FITID>OFX-FIT-1
            <NAME>DEPOSIT
          </STMTTRN>
          <STMTTRN>
            <TRNTYPE>CREDIT
            <DTPOSTED>20260105120000
            <TRNAMT>1000.00
            <FITID>OFX-FIT-1
            <NAME>DEPOSIT
          </STMTTRN>
        </BANKTRANLIST>
        <LEDGERBAL>
          <BALAMT>2000.00
          <DTASOF>20260115120000
        </LEDGERBAL>
      </STMTRS>
    </STMTTRNRS>
  </BANKMSGSRSV1>
</OFX>
"""
    preview = preview_account_import(
        session,
        "acct-ro-1",
        ImportPreviewRequest(format="ofx", filename="bank.ofx", content=ofx_xml),
        now=_FIXED_NOW,
    )
    assert preview.total_rows == 2
    assert preview.new_rows == 1
    assert preview.duplicate_in_batch_rows == 1


def test_malformed_imports_fail_closed() -> None:
    session = _make_session()
    with pytest.raises(ImportFormatError):
        preview_account_import(
            session,
            "acct-ro-1",
            ImportPreviewRequest(
                format="json", filename="bad.json", content="{not-json"
            ),
            now=_FIXED_NOW,
        )
    with pytest.raises(ImportFormatError):
        preview_account_import(
            session,
            "acct-ro-1",
            ImportPreviewRequest(
                format="xlsx",
                filename="bad.xlsx",
                content=base64.b64encode(b"not a zip").decode("ascii"),
                content_encoding="base64",
            ),
            now=_FIXED_NOW,
        )
    with pytest.raises(ImportFormatError):
        preview_account_import(
            session,
            "acct-ro-1",
            ImportPreviewRequest(format="ofx", filename="bad.ofx", content="<not-ofx>"),
            now=_FIXED_NOW,
        )
