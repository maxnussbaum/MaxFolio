"""Hive-partitioned Parquet cache/export and read-only DuckDB query layer (M07c, ADR 003)."""

from __future__ import annotations

import importlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol, TypedDict, cast

import duckdb
from sqlalchemy import select
from sqlalchemy.orm import Session

from maxfolio.db import HoldingsEntry, HoldingsSnapshot, MacroObservation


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


class DuckDbHoldingsRow(TypedDict):
    entry_id: str
    snapshot_id: str
    parent_instrument_id: str
    provider_id: str
    as_of_date: str
    child_instrument_id: str
    child_is_registered: bool
    weight_str: str
    asset_class: str
    sector: str
    region: str
    known_at: str
    is_synthetic: bool
    content_hash: str


class DuckDbMacroRow(TypedDict):
    observation_id: str
    series_id: str
    provider_id: str
    observation_period: str
    value_str: str
    revision_number: int
    release_kind: str
    effective_at: str
    published_at: str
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


def _to_iso_utc(dt: datetime) -> str:
    utc = dt.astimezone(UTC) if dt.tzinfo is not None else dt.replace(tzinfo=UTC)
    return utc.isoformat().replace("+00:00", "Z")


def _build_holdings_schema(pa: _PyArrowModule) -> _ArrowSchema:
    return pa.schema(
        [
            ("entry_id", pa.string()),
            ("snapshot_id", pa.string()),
            ("parent_instrument_id", pa.string()),
            ("provider_id", pa.string()),
            ("as_of_date", pa.string()),
            ("child_instrument_id", pa.string()),
            ("child_is_registered", pa.bool_()),
            ("weight_str", pa.string()),
            ("asset_class", pa.string()),
            ("sector", pa.string()),
            ("region", pa.string()),
            ("known_at", pa.string()),
            ("is_synthetic", pa.bool_()),
            ("content_hash", pa.string()),
        ]
    )


def _build_macro_schema(pa: _PyArrowModule) -> _ArrowSchema:
    return pa.schema(
        [
            ("observation_id", pa.string()),
            ("series_id", pa.string()),
            ("provider_id", pa.string()),
            ("observation_period", pa.string()),
            ("value_str", pa.string()),
            ("revision_number", pa.int32()),
            ("release_kind", pa.string()),
            ("effective_at", pa.string()),
            ("published_at", pa.string()),
            ("known_at", pa.string()),
            ("is_synthetic", pa.bool_()),
            ("content_hash", pa.string()),
        ]
    )


def export_holdings_to_parquet(
    session: Session,
    output_dir: Path,
    parent_instrument_id: str | None = None,
) -> list[Path]:
    """Export holdings entries joined with snapshot headers into Hive-partitioned Parquet."""
    stmt = (
        select(HoldingsEntry, HoldingsSnapshot)
        .join(
            HoldingsSnapshot, HoldingsEntry.snapshot_id == HoldingsSnapshot.snapshot_id
        )
        .order_by(
            HoldingsSnapshot.as_of_date,
            HoldingsSnapshot.snapshot_id,
            HoldingsEntry.entry_id,
        )
    )
    if parent_instrument_id is not None:
        stmt = stmt.where(HoldingsSnapshot.parent_instrument_id == parent_instrument_id)

    rows = session.execute(stmt).all()
    if not rows:
        return []

    by_year: dict[int, list[tuple[HoldingsEntry, HoldingsSnapshot]]] = {}
    for entry, snap in rows:
        year = int(snap.as_of_date[:4])
        by_year.setdefault(year, []).append((entry, snap))

    pa, pq = _load_pyarrow()
    schema = _build_holdings_schema(pa)
    written: list[Path] = []
    for year, bucket in sorted(by_year.items()):
        part_dir = output_dir / f"year={year}"
        part_dir.mkdir(parents=True, exist_ok=True)
        dest = part_dir / "holdings.parquet"
        table = pa.table(
            {
                "entry_id": [e.entry_id for e, _ in bucket],
                "snapshot_id": [s.snapshot_id for _, s in bucket],
                "parent_instrument_id": [s.parent_instrument_id for _, s in bucket],
                "provider_id": [s.provider_id for _, s in bucket],
                "as_of_date": [s.as_of_date for _, s in bucket],
                "child_instrument_id": [e.child_instrument_id for e, _ in bucket],
                "child_is_registered": [e.child_is_registered for e, _ in bucket],
                "weight_str": [e.weight_str for e, _ in bucket],
                "asset_class": [e.asset_class or "" for e, _ in bucket],
                "sector": [e.sector or "" for e, _ in bucket],
                "region": [e.region or "" for e, _ in bucket],
                "known_at": [_to_iso_utc(s.known_at) for _, s in bucket],
                "is_synthetic": [s.is_synthetic for _, s in bucket],
                "content_hash": [s.content_hash for _, s in bucket],
            },
            schema=schema,
        )
        pq.write_table(table, dest)
        written.append(dest)
    return written


def query_holdings_parquet(
    parquet_dir: Path,
    parent_instrument_id: str | None = None,
    as_of_known_at: str | None = None,
) -> list[DuckDbHoldingsRow]:
    """Run a read-only DuckDB analytical query over exported holdings Parquet files."""
    files = sorted(parquet_dir.rglob("*.parquet"))
    if not files:
        return []
    glob_pattern = str(parquet_dir / "**" / "*.parquet")
    clauses: list[str] = []
    params: list[str] = []
    if parent_instrument_id is not None:
        clauses.append("parent_instrument_id = ?")
        params.append(parent_instrument_id)
    if as_of_known_at is not None:
        clauses.append("CAST(known_at AS TIMESTAMPTZ) <= CAST(? AS TIMESTAMPTZ)")
        params.append(as_of_known_at)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = (
        "SELECT entry_id, snapshot_id, parent_instrument_id, provider_id, as_of_date, "
        "child_instrument_id, child_is_registered, weight_str, asset_class, sector, region, "
        "known_at, is_synthetic, content_hash "
        "FROM read_parquet(?, hive_partitioning=true) "
        f"{where_sql} "
        "ORDER BY as_of_date, snapshot_id, child_instrument_id"
    )
    con = duckdb.connect(database=":memory:", read_only=False)
    try:
        raw_rows = cast(
            list[tuple[object, ...]],
            con.execute(sql, [glob_pattern, *params]).fetchall(),
        )
    finally:
        con.close()
    return [
        DuckDbHoldingsRow(
            entry_id=str(r[0]),
            snapshot_id=str(r[1]),
            parent_instrument_id=str(r[2]),
            provider_id=str(r[3]),
            as_of_date=str(r[4]),
            child_instrument_id=str(r[5]),
            child_is_registered=bool(r[6]),
            weight_str=str(r[7]),
            asset_class=str(r[8]),
            sector=str(r[9]),
            region=str(r[10]),
            known_at=str(r[11]),
            is_synthetic=bool(r[12]),
            content_hash=str(r[13]),
        )
        for r in raw_rows
    ]


def export_macro_to_parquet(
    session: Session,
    output_dir: Path,
    series_id: str | None = None,
) -> list[Path]:
    """Export macro observations into Hive-partitioned Parquet (`partition_year=YYYY`)."""
    stmt = select(MacroObservation).order_by(
        MacroObservation.partition_year,
        MacroObservation.series_id,
        MacroObservation.observation_period,
        MacroObservation.revision_number,
    )
    if series_id is not None:
        stmt = stmt.where(MacroObservation.series_id == series_id)
    rows = list(session.scalars(stmt).all())
    if not rows:
        return []

    by_year: dict[int, list[MacroObservation]] = {}
    for obs in rows:
        by_year.setdefault(obs.partition_year, []).append(obs)

    pa, pq = _load_pyarrow()
    schema = _build_macro_schema(pa)
    written: list[Path] = []
    for year, bucket in sorted(by_year.items()):
        part_dir = output_dir / f"partition_year={year}"
        part_dir.mkdir(parents=True, exist_ok=True)
        dest = part_dir / "macro_observations.parquet"
        table = pa.table(
            {
                "observation_id": [o.observation_id for o in bucket],
                "series_id": [o.series_id for o in bucket],
                "provider_id": [o.provider_id for o in bucket],
                "observation_period": [o.observation_period for o in bucket],
                "value_str": [o.value_str for o in bucket],
                "revision_number": [o.revision_number for o in bucket],
                "release_kind": [o.release_kind for o in bucket],
                "effective_at": [_to_iso_utc(o.effective_at) for o in bucket],
                "published_at": [_to_iso_utc(o.published_at) for o in bucket],
                "known_at": [_to_iso_utc(o.known_at) for o in bucket],
                "is_synthetic": [o.is_synthetic for o in bucket],
                "content_hash": [o.content_hash for o in bucket],
            },
            schema=schema,
        )
        pq.write_table(table, dest)
        written.append(dest)
    return written


def query_macro_parquet(
    parquet_dir: Path,
    series_id: str | None = None,
    as_of_known_at: str | None = None,
) -> list[DuckDbMacroRow]:
    """Run a read-only DuckDB analytical query over exported macro Parquet files."""
    files = sorted(parquet_dir.rglob("*.parquet"))
    if not files:
        return []
    glob_pattern = str(parquet_dir / "**" / "*.parquet")
    clauses: list[str] = []
    params: list[str] = []
    if series_id is not None:
        clauses.append("series_id = ?")
        params.append(series_id)
    if as_of_known_at is not None:
        clauses.append("CAST(known_at AS TIMESTAMPTZ) <= CAST(? AS TIMESTAMPTZ)")
        params.append(as_of_known_at)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = (
        "SELECT observation_id, series_id, provider_id, observation_period, value_str, "
        "revision_number, release_kind, effective_at, published_at, known_at, is_synthetic, "
        "content_hash "
        "FROM read_parquet(?, hive_partitioning=true) "
        f"{where_sql} "
        "ORDER BY series_id, observation_period, revision_number"
    )
    con = duckdb.connect(database=":memory:", read_only=False)
    try:
        raw_rows = cast(
            list[tuple[object, ...]],
            con.execute(sql, [glob_pattern, *params]).fetchall(),
        )
    finally:
        con.close()
    return [
        DuckDbMacroRow(
            observation_id=str(r[0]),
            series_id=str(r[1]),
            provider_id=str(r[2]),
            observation_period=str(r[3]),
            value_str=str(r[4]),
            revision_number=int(str(r[5])),
            release_kind=str(r[6]),
            effective_at=str(r[7]),
            published_at=str(r[8]),
            known_at=str(r[9]),
            is_synthetic=bool(r[10]),
            content_hash=str(r[11]),
        )
        for r in raw_rows
    ]
