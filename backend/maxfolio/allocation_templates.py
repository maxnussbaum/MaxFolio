"""Allocation tree template compilation, cloning, and append-only storage (M09a)."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import RowMapping, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

TemplateFormat = Literal["toml", "json", "yaml"]

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CANONICAL_THREE_FUND_PATH = (
    _REPO_ROOT / "config" / "allocation_templates" / "three_fund_passive_v1.toml"
)


class WeightInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    value: str
    scale: int


class RoleBindingInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    symbol: str
    instrument_class: str


class TreeRoundingPolicyInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    kind: Literal["exact", "largest_remainder"] = "exact"
    target_scale: int | None = Field(default=None, ge=0, le=12)

    @model_validator(mode="after")
    def _validate_coupled_fields(self) -> TreeRoundingPolicyInput:
        if self.kind == "exact" and self.target_scale is not None:
            raise ValueError("target_scale must be omitted when kind is 'exact'")
        if self.kind == "largest_remainder" and self.target_scale is None:
            raise ValueError(
                "target_scale is required when kind is 'largest_remainder'"
            )
        return self


class TargetExposureResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    key: str
    kind: Literal["instrument", "cash_reserve", "role"]
    weight: WeightInput
    source_node_ids: list[str]
    role: str | None = None
    instrument_class: str | None = None


class AllocationTreeCompileRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    raw: str
    format: TemplateFormat = "toml"
    role_bindings: dict[str, RoleBindingInput] | None = None
    rounding: TreeRoundingPolicyInput | None = None
    max_depth: int = Field(default=8, ge=1, le=65535)
    look_through: dict[str, list[tuple[str, WeightInput]]] | None = None
    persist: bool = False


class AllocationTreeCloneRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    source_raw: str | None = None
    source_format: TemplateFormat = "toml"
    source_template_id: str | None = None
    source_version: str | None = None
    new_template_id: str
    new_version: str
    new_name: str | None = None
    override_children: list[dict[str, object]] | None = None
    persist: bool = True


class CompiledAllocationTreeResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    template_id: str
    version: str
    content_hash: str
    sleeve_default: bool
    is_synthetic_template: bool
    effective_scale: int
    rounding_policy: dict[str, object]
    max_depth: int
    exposures: list[TargetExposureResponse]
    look_through_exposures: list[TargetExposureResponse] | None = None
    cash_buffer_weight: WeightInput | None = None
    unbound_roles: list[str]
    cloned_from_template_id: str | None = None
    cloned_from_version: str | None = None
    cloned_from_hash: str | None = None


class AllocationTemplateRecordResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    id: str
    template_id: str
    version: str
    name: str
    format: TemplateFormat
    content_hash: str
    is_synthetic_template: bool
    provenance_source: str
    cloned_from_template_id: str | None = None
    cloned_from_version: str | None = None
    cloned_from_hash: str | None = None
    created_at: str
    compiled: CompiledAllocationTreeResponse


def load_canonical_three_fund_raw() -> str:
    """Loads the canonical purely role-based three-fund passive TOML template."""
    return _CANONICAL_THREE_FUND_PATH.read_text(encoding="utf-8")


def _parse_exposure(raw: dict[str, object]) -> TargetExposureResponse:
    w_raw = cast(dict[str, object], raw["weight"])
    return TargetExposureResponse(
        key=str(raw["key"]),
        kind=cast(Literal["instrument", "cash_reserve", "role"], raw["kind"]),
        weight=WeightInput(
            value=str(w_raw["value"]), scale=int(cast(int, w_raw["scale"]))
        ),
        source_node_ids=[str(x) for x in cast(list[object], raw["source_node_ids"])],
        role=str(raw["role"]) if raw.get("role") is not None else None,
        instrument_class=(
            str(raw["instrument_class"])
            if raw.get("instrument_class") is not None
            else None
        ),
    )


def _parse_compiled(data: dict[str, object]) -> CompiledAllocationTreeResponse:
    cash_raw = data.get("cash_buffer_weight")
    cash_w = (
        WeightInput(
            value=str(cast(dict[str, object], cash_raw)["value"]),
            scale=int(cast(int, cast(dict[str, object], cash_raw)["scale"])),
        )
        if cash_raw is not None
        else None
    )
    lt_raw = data.get("look_through_exposures")
    lt_parsed = (
        [
            _parse_exposure(cast(dict[str, object], item))
            for item in cast(list[object], lt_raw)
        ]
        if lt_raw is not None
        else None
    )
    return CompiledAllocationTreeResponse(
        template_id=str(data["template_id"]),
        version=str(data["version"]),
        content_hash=str(data["content_hash"]),
        sleeve_default=bool(data["sleeve_default"]),
        is_synthetic_template=bool(data["is_synthetic_template"]),
        effective_scale=int(cast(int, data["effective_scale"])),
        rounding_policy=cast(dict[str, object], data["rounding_policy"]),
        max_depth=int(cast(int, data["max_depth"])),
        exposures=[
            _parse_exposure(cast(dict[str, object], item))
            for item in cast(list[object], data["exposures"])
        ],
        look_through_exposures=lt_parsed,
        cash_buffer_weight=cash_w,
        unbound_roles=[
            str(x) for x in cast(list[object], data.get("unbound_roles", []))
        ],
        cloned_from_template_id=(
            str(data["cloned_from_template_id"])
            if data.get("cloned_from_template_id") is not None
            else None
        ),
        cloned_from_version=(
            str(data["cloned_from_version"])
            if data.get("cloned_from_version") is not None
            else None
        ),
        cloned_from_hash=(
            str(data["cloned_from_hash"])
            if data.get("cloned_from_hash") is not None
            else None
        ),
    )


def compile_allocation_tree_payload(
    req: AllocationTreeCompileRequest,
) -> CompiledAllocationTreeResponse:
    """Validates and compiles an allocation tree template via the Rust core."""
    import maxfolio_native

    role_bindings_json = (
        json.dumps(
            {k: v.model_dump() for k, v in req.role_bindings.items()}, sort_keys=True
        )
        if req.role_bindings is not None
        else None
    )
    rounding_json = (
        json.dumps(
            {"kind": "exact"}
            if req.rounding.kind == "exact"
            else {
                "kind": "largest_remainder",
                "target_scale": req.rounding.target_scale,
            },
            sort_keys=True,
        )
        if req.rounding is not None
        else None
    )
    look_through_json = (
        json.dumps(
            {
                sym: [[c_key, c_w.model_dump()] for c_key, c_w in items]
                for sym, items in req.look_through.items()
            },
            sort_keys=True,
        )
        if req.look_through is not None
        else None
    )
    raw_out = maxfolio_native.compile_allocation_tree_json(
        req.raw,
        req.format,
        role_bindings_json,
        rounding_json,
        req.max_depth,
        look_through_json,
    )
    try:
        return CompiledAllocationTreeResponse.model_validate_json(raw_out)
    except ValidationError as exc:
        raise ValueError(f"invalid compiled allocation tree payload: {exc}") from exc


def store_allocation_template(
    session: Session,
    *,
    raw_source: str,
    fmt: TemplateFormat,
    name: str,
    provenance_source: str,
    compiled: CompiledAllocationTreeResponse,
    commit: bool = True,
) -> AllocationTemplateRecordResponse:
    """Inserts an immutable allocation template version row (append-only)."""
    row_id = f"atpl-{uuid.uuid4().hex[:16]}"
    now = datetime.now(UTC)
    compiled_json = json.dumps(compiled.model_dump(), sort_keys=True)
    session.execute(
        text(
            """
            INSERT INTO allocation_templates (
                id, template_id, version, name, format, raw_source, compiled_json,
                content_hash, cloned_from_template_id, cloned_from_version, cloned_from_hash,
                is_synthetic_template, provenance_source, created_at
            ) VALUES (
                :id, :template_id, :version, :name, :format, :raw_source, :compiled_json,
                :content_hash, :cloned_from_template_id, :cloned_from_version, :cloned_from_hash,
                :is_synthetic_template, :provenance_source, :created_at
            )
            """
        ),
        {
            "id": row_id,
            "template_id": compiled.template_id,
            "version": compiled.version,
            "name": name,
            "format": fmt,
            "raw_source": raw_source,
            "compiled_json": compiled_json,
            "content_hash": compiled.content_hash,
            "cloned_from_template_id": compiled.cloned_from_template_id,
            "cloned_from_version": compiled.cloned_from_version,
            "cloned_from_hash": compiled.cloned_from_hash,
            "is_synthetic_template": compiled.is_synthetic_template,
            "provenance_source": provenance_source,
            "created_at": now,
        },
    )
    if commit:
        session.commit()
    else:
        session.flush()
    return AllocationTemplateRecordResponse(
        id=row_id,
        template_id=compiled.template_id,
        version=compiled.version,
        name=name,
        format=fmt,
        content_hash=compiled.content_hash,
        is_synthetic_template=compiled.is_synthetic_template,
        provenance_source=provenance_source,
        cloned_from_template_id=compiled.cloned_from_template_id,
        cloned_from_version=compiled.cloned_from_version,
        cloned_from_hash=compiled.cloned_from_hash,
        created_at=now.isoformat(),
        compiled=compiled,
    )


def _row_to_record(row: RowMapping) -> AllocationTemplateRecordResponse:
    m = cast(dict[str, object], dict(row))
    compiled_raw = m["compiled_json"]
    compiled_dict = (
        cast(dict[str, object], json.loads(compiled_raw))
        if isinstance(compiled_raw, str)
        else cast(dict[str, object], compiled_raw)
    )
    created_at_raw = m["created_at"]
    created_at = (
        created_at_raw.isoformat()
        if isinstance(created_at_raw, datetime)
        else str(created_at_raw)
    )
    return AllocationTemplateRecordResponse(
        id=str(m["id"]),
        template_id=str(m["template_id"]),
        version=str(m["version"]),
        name=str(m["name"]),
        format=cast(TemplateFormat, m["format"]),
        content_hash=str(m["content_hash"]),
        is_synthetic_template=bool(m["is_synthetic_template"]),
        provenance_source=str(m["provenance_source"]),
        cloned_from_template_id=(
            str(m["cloned_from_template_id"])
            if m["cloned_from_template_id"] is not None
            else None
        ),
        cloned_from_version=(
            str(m["cloned_from_version"])
            if m["cloned_from_version"] is not None
            else None
        ),
        cloned_from_hash=(
            str(m["cloned_from_hash"]) if m["cloned_from_hash"] is not None else None
        ),
        created_at=created_at,
        compiled=_parse_compiled(compiled_dict),
    )


def list_allocation_templates(
    session: Session,
) -> list[AllocationTemplateRecordResponse]:
    """Lists all stored immutable allocation template versions, ensuring canonical seed is present."""
    rows: list[RowMapping] = list(
        session.execute(
            text(
                """
                SELECT * FROM allocation_templates
                ORDER BY created_at DESC, template_id ASC, version DESC
                """
            )
        )
        .mappings()
        .all()
    )
    if rows:
        return [_row_to_record(r) for r in rows]

    # Seed the canonical purely role-based three-fund template cleanly on first read.
    raw = load_canonical_three_fund_raw()
    compiled = compile_allocation_tree_payload(
        AllocationTreeCompileRequest(raw=raw, format="toml")
    )
    try:
        with session.begin_nested():
            seeded = store_allocation_template(
                session,
                raw_source=raw,
                fmt="toml",
                name="Three-Fund Passive (Role-Based)",
                provenance_source="maxfolio-canonical-three-fund-reference",
                compiled=compiled,
                commit=False,
            )
        session.commit()
        return [seeded]
    except IntegrityError:
        rows = list(
            session.execute(
                text(
                    """
                    SELECT * FROM allocation_templates
                    ORDER BY created_at DESC, template_id ASC, version DESC
                    """
                )
            )
            .mappings()
            .all()
        )
        return [_row_to_record(r) for r in rows]


def get_allocation_template(
    session: Session, template_id: str, version: str
) -> AllocationTemplateRecordResponse | None:
    """Fetches a specific immutable allocation template version."""
    row = (
        session.execute(
            text(
                """
                SELECT * FROM allocation_templates
                WHERE template_id = :template_id AND version = :version
                """
            ),
            {"template_id": template_id, "version": version},
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    return _row_to_record(row)


def clone_allocation_template_payload(
    session: Session | None,
    req: AllocationTreeCloneRequest,
) -> AllocationTemplateRecordResponse:
    """Clones an allocation template into a new immutable version with pinned source hash."""
    import maxfolio_native

    if req.persist and session is None:
        raise ValueError("session is required when persist=True")
    source_raw = req.source_raw
    source_fmt = req.source_format
    if source_raw is None:
        if (
            req.source_template_id is None
            or req.source_version is None
            or session is None
        ):
            raise ValueError(
                "provide either source_raw or (source_template_id, source_version)"
            )
        row = (
            session.execute(
                text(
                    """
                    SELECT raw_source, format FROM allocation_templates
                    WHERE template_id = :template_id AND version = :version
                    """
                ),
                {
                    "template_id": req.source_template_id,
                    "version": req.source_version,
                },
            )
            .mappings()
            .first()
        )
        if row is None:
            raise ValueError(
                f"source template {req.source_template_id}@{req.source_version} not found"
            )
        row_dict = cast(dict[str, object], dict(row))
        source_raw = str(row_dict["raw_source"])
        source_fmt = cast(TemplateFormat, row_dict["format"])

    override_json = (
        json.dumps(req.override_children, sort_keys=True)
        if req.override_children is not None
        else None
    )
    cloned_raw = maxfolio_native.clone_allocation_template_json(
        source_raw,
        source_fmt,
        req.new_template_id,
        req.new_version,
        req.new_name,
        override_json,
    )
    cloned_doc = cast(dict[str, object], json.loads(cloned_raw))
    compiled = compile_allocation_tree_payload(
        AllocationTreeCompileRequest(raw=cloned_raw, format="json")
    )
    if req.persist and session is not None:
        return store_allocation_template(
            session,
            raw_source=cloned_raw,
            fmt="json",
            name=str(cloned_doc["name"]),
            provenance_source=str(cloned_doc["provenance_source"]),
            compiled=compiled,
        )
    return AllocationTemplateRecordResponse(
        id=f"preview-{uuid.uuid4().hex[:16]}",
        template_id=compiled.template_id,
        version=compiled.version,
        name=str(cloned_doc["name"]),
        format="json",
        content_hash=compiled.content_hash,
        is_synthetic_template=compiled.is_synthetic_template,
        provenance_source=str(cloned_doc["provenance_source"]),
        cloned_from_template_id=compiled.cloned_from_template_id,
        cloned_from_version=compiled.cloned_from_version,
        cloned_from_hash=compiled.cloned_from_hash,
        created_at=datetime.now(UTC).isoformat(),
        compiled=compiled,
    )
