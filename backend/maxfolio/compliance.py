"""Compliance rule-pack loading (caller-supplied or external private file) and
audit persistence for the 7-dimension Capability & Compliance Gate (`M28a`).
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Literal, cast
from uuid import uuid4

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from .db import CapabilityGateEvaluationRecord

COMPLIANCE_POLICY_ENV_VAR = "MAXFOLIO_COMPLIANCE_POLICY_PATH"
MAX_COMPLIANCE_POLICY_BYTES = 1_048_576
REPO_ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC_COMPLIANCE_POLICY_PATH = (
    REPO_ROOT / "config" / "compliance" / "synthetic_compliance_policy_v1.toml"
)

RulePackFormat = Literal["toml", "json"]


class CompliancePolicyLoadError(ValueError):
    """Raised when a configured compliance rule-pack file fails closed on load."""


class CapabilityGateRefusalModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    dimension: str
    code: str
    message: str
    requirement_id: str


class LoadedCompliancePolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    pack_id: str
    policy_version: str
    policy_hash: str
    blocked_symbols: list[str]
    blocked_instrument_classes: list[str]
    restricted_wrapper_traits: list[str]
    preclearance_required: bool
    attestation_max_age_s: int | None
    require_verified_etf_wrappers: bool
    is_synthetic_template: bool
    effective_from: str
    effective_until: str | None


def _detect_format(path: Path) -> RulePackFormat:
    suffix = path.suffix.lower()
    if suffix == ".toml":
        return "toml"
    if suffix == ".json":
        return "json"
    raise CompliancePolicyLoadError(
        f"unsupported compliance rule-pack extension {suffix!r}: expected .toml or .json"
    )


def parse_compliance_rule_pack(raw: str, fmt: RulePackFormat) -> LoadedCompliancePolicy:
    """Parse and validate a declarative ADR 016 compliance rule pack via Rust."""
    import maxfolio_native

    try:
        parsed = cast(
            dict[str, object],
            json.loads(maxfolio_native.parse_rule_pack(raw, fmt)),
        )
        envelope = cast(dict[str, object], parsed["envelope"])
        if envelope.get("kind") != "compliance_policy":
            raise CompliancePolicyLoadError(
                f"expected rule pack kind 'compliance_policy', got {envelope.get('kind')!r}"
            )
        payload = cast(dict[str, object], envelope["payload"])
        raw_max_age = payload.get("attestation_max_age_s")
        max_age = (
            raw_max_age
            if isinstance(raw_max_age, int) and not isinstance(raw_max_age, bool)
            else None
        )
        raw_until = envelope.get("effective_until")
        return LoadedCompliancePolicy(
            pack_id=str(envelope["pack_id"]),
            policy_version=str(envelope["schema_version"]),
            policy_hash=str(parsed["content_hash"]),
            blocked_symbols=[
                str(s) for s in cast(list[object], payload.get("blocked_symbols", []))
            ],
            blocked_instrument_classes=[
                str(c)
                for c in cast(
                    list[object], payload.get("blocked_instrument_classes", [])
                )
            ],
            restricted_wrapper_traits=[
                str(t)
                for t in cast(
                    list[object], payload.get("restricted_wrapper_traits", [])
                )
            ],
            preclearance_required=bool(payload.get("preclearance_required", True)),
            attestation_max_age_s=max_age,
            require_verified_etf_wrappers=bool(
                payload.get("require_verified_etf_wrappers", True)
            ),
            is_synthetic_template=bool(envelope.get("is_synthetic_template", False)),
            effective_from=str(envelope["effective_from"]),
            effective_until=str(raw_until) if raw_until is not None else None,
        )
    except CompliancePolicyLoadError:
        raise
    except (ValueError, KeyError, TypeError) as exc:
        raise CompliancePolicyLoadError(
            f"invalid compliance rule pack payload: {exc}"
        ) from exc


def load_external_compliance_policy_from_env() -> LoadedCompliancePolicy | None:
    """Load an external private compliance policy when MAXFOLIO_COMPLIANCE_POLICY_PATH is set.

    Fails closed if the env var is set to a missing, oversized, unreadable, or invalid
    rule pack file. Returns ``None`` when the env var is unset or empty.
    """
    raw_path = os.environ.get(COMPLIANCE_POLICY_ENV_VAR, "").strip()
    if not raw_path:
        return None
    path = Path(raw_path).expanduser()
    if not path.is_file():
        raise CompliancePolicyLoadError(
            f"{COMPLIANCE_POLICY_ENV_VAR} points to missing file: {raw_path}"
        )
    fmt = _detect_format(path)
    try:
        file_size = path.stat().st_size
        if file_size > MAX_COMPLIANCE_POLICY_BYTES:
            raise CompliancePolicyLoadError(
                f"compliance rule pack at {raw_path} exceeds max size "
                f"{MAX_COMPLIANCE_POLICY_BYTES} bytes ({file_size} bytes)"
            )
        content = path.read_text(encoding="utf-8")
    except CompliancePolicyLoadError:
        raise
    except (OSError, UnicodeDecodeError) as exc:
        raise CompliancePolicyLoadError(
            f"failed to read compliance rule pack at {raw_path}: {exc}"
        ) from exc
    return parse_compliance_rule_pack(content, fmt)


def record_capability_gate_evaluation(
    session: Session,
    *,
    verdict: dict[str, object],
    evaluated_at: datetime,
    decision_id: str | None = None,
) -> str:
    """Persist an audit row in ``capability_gate_evaluations`` using an explicit timestamp."""
    evaluation_id = f"cge-{uuid4().hex}"
    refusal_codes = [
        str(c) for c in cast(list[object], verdict.get("refusal_codes", []))
    ]
    reasons = [
        cast(dict[str, str], r) for r in cast(list[object], verdict.get("reasons", []))
    ]
    raw_policy_version = verdict.get("compliance_policy_version")
    raw_policy_hash = verdict.get("compliance_policy_hash")
    session.add(
        CapabilityGateEvaluationRecord(
            evaluation_id=evaluation_id,
            decision_id=decision_id,
            execution_mode=str(verdict["execution_mode"]),
            manifest_version=str(verdict["manifest_version"]),
            compliance_policy_version=(
                str(raw_policy_version) if raw_policy_version is not None else None
            ),
            compliance_policy_hash=(
                str(raw_policy_hash) if raw_policy_hash is not None else None
            ),
            allowed=bool(verdict["allowed"]),
            refusal_codes_json=refusal_codes,
            reasons_json=reasons,
            evaluated_at=evaluated_at,
        )
    )
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise
    return evaluation_id
