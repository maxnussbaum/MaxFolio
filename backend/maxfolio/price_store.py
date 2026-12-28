"""Hive-partitioned Parquet cache/export and read-only DuckDB query layer (M07b, ADR 003, Q180)."""

from __future__ import annotations

import importlib
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, TypedDict, cast

import duckdb
from sqlalchemy import select
from sqlalchemy.orm import Session

from maxfolio.db import PriceBar, PriceDataset


class _ArrowDataType(Protocol):
    pass


class _ArrowSchema(Protocol):
    pass


class _ArrowTable(Protocol):
    pass


class _PyArrowModule(Protocol):
    def string(self) -> _ArrowDataType: ...
    def bool_(self) -> _ArrowDataType: ...
    def int32(self) -> _ArrowDataType: ...
    def schema(self, fields: list[tuple[str, _ArrowDataType]]) -> _ArrowSchema: ...
    def table(
        self, data: dict[str, list[str] | list[bool] | list[int]], schema: _ArrowSchema
    ) -> _ArrowTable: ...


class _PyArrowParquetModule(Protocol):
    def write_table(self, table: _ArrowTable, where: Path) -> None: ...


class DuckDbBarRow(TypedDict):
    bar_id: str
    dataset_id: str
    instrument_id: str
    provider_id: str
    venue_mic: str
    granularity: str
    session_date: str
    open_str: str
    high_str: str
    low_str: str
    close_str: str
    volume_str: str
    currency: str
    effective_at: str
    known_at: str
    is_synthetic: bool
    content_hash: str


def _load_pyarrow() -> tuple[_PyArrowModule, _PyArrowParquetModule]:
    pa_mod = cast(_PyArrowModule, cast(object, importlib.import_module("pyarrow")))
    pq_mod = cast(
        _PyArrowParquetModule,
        cast(object, importlib.import_module("pyarrow.parquet")),
    )
    return pa_mod, pq_mod


def _build_parquet_schema(pa: _PyArrowModule) -> _ArrowSchema:
    return pa.schema(
        [
            ("bar_id", pa.string()),
            ("dataset_id", pa.string()),
            ("instrument_id", pa.string()),
            ("provider_id", pa.string()),
            ("venue_mic", pa.string()),
            ("granularity", pa.string()),
            ("session_date", pa.string()),
            ("open_str", pa.string()),
            ("high_str", pa.string()),
            ("low_str", pa.string()),
            ("close_str", pa.string()),
            ("volume_str", pa.string()),
            ("currency", pa.string()),
            ("effective_at", pa.string()),
            ("known_at", pa.string()),
            ("published_at", pa.string()),
            ("is_synthetic", pa.bool_()),
            ("partition_year", pa.int32()),
            ("content_hash", pa.string()),
        ]
    )


def default_parquet_root() -> Path:
    configured = os.environ.get("MAXFOLIO_PARQUET_DIR")
    if configured:
        return Path(configured)
    return Path(".cache/maxfolio_parquet")


def _fmt_utc(value: datetime) -> str:
    utc = (
        value.astimezone(UTC) if value.tzinfo is not None else value.replace(tzinfo=UTC)
    )
    return utc.isoformat().replace("+00:00", "Z")


def export_dataset_to_parquet(
    session: Session,
    dataset_id: str,
    root_dir: Path | None = None,
) -> list[str]:
    """Write an immutable dataset's bars to Hive-partitioned Parquet files.

    Caller MUST enforce `price_retention_policies` (`export_allowed`) fail-closed
    before invoking this helper.
    """
    pa, pq = _load_pyarrow()
    schema = _build_parquet_schema(pa)
    dataset = session.get(PriceDataset, dataset_id)
    if dataset is None:
        raise ValueError(f"dataset not found: {dataset_id}")

    bars = list(
        session.scalars(
            select(PriceBar)
            .where(PriceBar.dataset_id == dataset_id)
            .order_by(PriceBar.instrument_id, PriceBar.session_date, PriceBar.bar_id)
        )
    )
    target_root = root_dir if root_dir is not None else default_parquet_root()
    grouped: dict[tuple[str, int], list[PriceBar]] = {}
    for bar in bars:
        grouped.setdefault((bar.instrument_id, bar.partition_year), []).append(bar)

    written_paths: list[str] = []
    short_hash = dataset.content_hash[:12]
    for (inst_id, year), group in sorted(grouped.items()):
        part_dir = target_root / f"instrument_id={inst_id}" / f"year={year}"
        part_dir.mkdir(parents=True, exist_ok=True)
        out_file = part_dir / f"dataset_{short_hash}.parquet"
        table = pa.table(
            {
                "bar_id": [b.bar_id for b in group],
                "dataset_id": [b.dataset_id for b in group],
                "instrument_id": [b.instrument_id for b in group],
                "provider_id": [b.provider_id for b in group],
                "venue_mic": [b.venue_mic for b in group],
                "granularity": [b.granularity for b in group],
                "session_date": [b.session_date for b in group],
                "open_str": [b.open_str for b in group],
                "high_str": [b.high_str for b in group],
                "low_str": [b.low_str for b in group],
                "close_str": [b.close_str for b in group],
                "volume_str": [b.volume_str for b in group],
                "currency": [b.currency for b in group],
                "effective_at": [_fmt_utc(b.effective_at) for b in group],
                "known_at": [_fmt_utc(b.known_at) for b in group],
                "published_at": [
                    _fmt_utc(b.published_at) if b.published_at is not None else ""
                    for b in group
                ],
                "is_synthetic": [b.is_synthetic for b in group],
                "partition_year": [b.partition_year for b in group],
                "content_hash": [b.content_hash for b in group],
            },
            schema=schema,
        )
        pq.write_table(table, out_file)
        written_paths.append(str(out_file))

    return written_paths


def query_prices_duckdb(
    root_dir: Path,
    *,
    instrument_id: str | None = None,
    granularity: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    as_of_known_at: str | None = None,
) -> list[DuckDbBarRow]:
    """Read-only analytical query over Hive-partitioned Parquet price files via DuckDB."""
    glob_pattern = str(root_dir / "**" / "*.parquet")
    if next(root_dir.rglob("*.parquet"), None) is None:
        return []

    clauses: list[str] = ["1 = 1"]
    params: list[str] = []
    if instrument_id is not None:
        clauses.append("instrument_id = ?")
        params.append(instrument_id)
    if granularity is not None:
        clauses.append("granularity = ?")
        params.append(granularity)
    if start_date is not None:
        clauses.append("session_date >= ?")
        params.append(start_date)
    if end_date is not None:
        clauses.append("session_date <= ?")
        params.append(end_date)
    if as_of_known_at is not None:
        clauses.append("CAST(known_at AS TIMESTAMPTZ) <= CAST(? AS TIMESTAMPTZ)")
        params.append(as_of_known_at)
        clauses.append("CAST(effective_at AS TIMESTAMPTZ) <= CAST(? AS TIMESTAMPTZ)")
        params.append(as_of_known_at)
        clauses.append(
            "(published_at = '' OR published_at IS NULL OR CAST(published_at AS TIMESTAMPTZ) <= CAST(? AS TIMESTAMPTZ))"
        )
        params.append(as_of_known_at)

    where_sql = " AND ".join(clauses)
    sql = (
        "SELECT bar_id, dataset_id, instrument_id, provider_id, venue_mic, "
        "granularity, session_date, open_str, high_str, low_str, close_str, "
        "volume_str, currency, effective_at, known_at, is_synthetic, content_hash "
        f"FROM read_parquet(?, hive_partitioning=true) WHERE {where_sql} "
        "ORDER BY instrument_id, session_date, known_at, bar_id"
    )

    con = duckdb.connect(":memory:")
    try:
        rows = con.execute(sql, [glob_pattern, *params]).fetchall()
    finally:
        con.close()

    results: list[DuckDbBarRow] = []
    for row in rows:
        results.append(
            {
                "bar_id": cast(str, row[0]),
                "dataset_id": cast(str, row[1]),
                "instrument_id": cast(str, row[2]),
                "provider_id": cast(str, row[3]),
                "venue_mic": cast(str, row[4]),
                "granularity": cast(str, row[5]),
                "session_date": cast(str, row[6]),
                "open_str": cast(str, row[7]),
                "high_str": cast(str, row[8]),
                "low_str": cast(str, row[9]),
                "close_str": cast(str, row[10]),
                "volume_str": cast(str, row[11]),
                "currency": cast(str, row[12]),
                "effective_at": cast(str, row[13]),
                "known_at": cast(str, row[14]),
                "is_synthetic": cast(bool, row[15]),
                "content_hash": cast(str, row[16]),
            }
        )
    return results
