from __future__ import annotations

import json
from datetime import datetime
from typing import cast

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import (
    DecisionEnvelopeRecord,
    PortfolioConfigRecord,
    RulePackRecord,
    StrategyDslRecord,
    engine,
)
from .sleeves import (
    CanonicalPortfolioResponse,
    CompiledStrategyIrResponse,
    DecisionEnvelopeResponse,
    ExecutionMode,
    ValidatedRulePackResponse,
)


class ConflictError(ValueError):
    """Raised when an immutable record ID already exists with conflicting metadata or content."""


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _format_iso(dt: datetime) -> str:
    return dt.isoformat().replace("+00:00", "Z")


def store_portfolio_config(
    result: CanonicalPortfolioResponse,
) -> CanonicalPortfolioResponse:
    parsed = cast(dict[str, object], json.loads(result.canonical_json))
    portfolio_id = str(parsed["portfolio_id"])
    owner_id = str(parsed["owner_id"])
    base_currency = str(parsed["base_currency"])
    hidden_default_mode = bool(parsed["hidden_default_mode"])

    with Session(engine()) as db:
        try:
            with db.begin_nested():
                db.add(
                    PortfolioConfigRecord(
                        portfolio_id=portfolio_id,
                        content_hash=result.content_hash,
                        owner_id=owner_id,
                        base_currency=base_currency,
                        hidden_default_mode=hidden_default_mode,
                        config_json=parsed,
                    )
                )
            db.commit()
            return result
        except IntegrityError:
            existing = db.get(
                PortfolioConfigRecord, (portfolio_id, result.content_hash)
            )
            if existing is None:
                raise
            if (
                existing.owner_id != owner_id
                or existing.base_currency != base_currency
                or existing.hidden_default_mode != hidden_default_mode
                or existing.config_json != parsed
            ):
                raise ConflictError(
                    f"portfolio_config ({portfolio_id!r}, {result.content_hash!r}) conflicts with existing record"
                ) from None
            return result


def get_portfolio_config(
    portfolio_id: str, content_hash: str
) -> CanonicalPortfolioResponse | None:
    with Session(engine()) as db:
        row = db.get(PortfolioConfigRecord, (portfolio_id, content_hash))
        if row is None:
            return None
        return CanonicalPortfolioResponse(
            canonical_json=json.dumps(row.config_json, separators=(",", ":")),
            content_hash=row.content_hash,
        )


def store_rule_pack(result: ValidatedRulePackResponse) -> ValidatedRulePackResponse:
    effective_from = _parse_iso(result.effective_from)
    effective_until = (
        _parse_iso(result.effective_until)
        if result.effective_until is not None
        else None
    )

    with Session(engine()) as db:
        try:
            with db.begin_nested():
                db.add(
                    RulePackRecord(
                        pack_id=result.pack_id,
                        content_hash=result.content_hash,
                        kind=result.kind,
                        effective_from=effective_from,
                        effective_until=effective_until,
                        provenance_source=result.provenance_source,
                        is_synthetic_template=result.is_synthetic_template,
                        pack_json=result.pack,
                    )
                )
            db.commit()
            return result
        except IntegrityError:
            existing = db.get(RulePackRecord, (result.pack_id, result.content_hash))
            if existing is None:
                raise
            if (
                existing.kind != result.kind
                or existing.effective_from != effective_from
                or existing.effective_until != effective_until
                or existing.provenance_source != result.provenance_source
                or existing.is_synthetic_template != result.is_synthetic_template
                or existing.pack_json != result.pack
            ):
                raise ConflictError(
                    f"rule_pack ({result.pack_id!r}, {result.content_hash!r}) conflicts with existing record"
                ) from None
            return result


def get_rule_pack(pack_id: str, content_hash: str) -> ValidatedRulePackResponse | None:
    with Session(engine()) as db:
        row = db.get(RulePackRecord, (pack_id, content_hash))
        if row is None:
            return None
        return ValidatedRulePackResponse(
            pack_id=row.pack_id,
            kind=row.kind,
            content_hash=row.content_hash,
            effective_from=_format_iso(row.effective_from),
            effective_until=(
                _format_iso(row.effective_until)
                if row.effective_until is not None
                else None
            ),
            provenance_source=row.provenance_source,
            is_synthetic_template=row.is_synthetic_template,
            pack=row.pack_json,
        )


def store_strategy_dsl(
    result: CompiledStrategyIrResponse, dsl_format: str
) -> CompiledStrategyIrResponse:
    with Session(engine()) as db:
        try:
            with db.begin_nested():
                db.add(
                    StrategyDslRecord(
                        strategy_id=result.strategy_id,
                        content_hash=result.content_hash,
                        version=result.version,
                        dsl_format=dsl_format,
                        ir_json=result.ir,
                    )
                )
            db.commit()
            return result
        except IntegrityError:
            existing = db.get(
                StrategyDslRecord, (result.strategy_id, result.content_hash)
            )
            if existing is None:
                raise
            if (
                existing.version != result.version
                or existing.dsl_format != dsl_format
                or existing.ir_json != result.ir
            ):
                raise ConflictError(
                    f"strategy_dsl ({result.strategy_id!r}, {result.content_hash!r}) conflicts with existing record"
                ) from None
            return result


def store_decision_envelope(
    result: DecisionEnvelopeResponse,
) -> DecisionEnvelopeResponse:
    with Session(engine()) as db:
        try:
            with db.begin_nested():
                db.add(
                    DecisionEnvelopeRecord(
                        decision_id=result.decision_id,
                        execution_mode=result.execution_mode,
                        portfolio_id=result.portfolio_id,
                        sleeve_id=result.sleeve_id,
                        instance_id=result.instance_id,
                        strategy_id=result.strategy_id,
                        input_snapshot_id=result.input_snapshot_id,
                        input_snapshot_hash=result.input_snapshot_hash,
                        strategy_dsl_hash=result.strategy_dsl_hash,
                        decision_kind=result.decision_kind,
                        content_hash=result.content_hash,
                        envelope_json=result.envelope,
                        capability_manifest_version=result.capability_manifest_version,
                        compliance_policy_version=result.compliance_policy_version,
                        compliance_policy_hash=result.compliance_policy_hash,
                        gate_refusal_codes_json=result.gate_refusal_codes,
                    )
                )
            db.commit()
            return result
        except IntegrityError:
            existing = db.get(DecisionEnvelopeRecord, result.decision_id)
            if existing is None:
                raise
            if (
                existing.content_hash != result.content_hash
                or existing.execution_mode != result.execution_mode
                or existing.portfolio_id != result.portfolio_id
                or existing.sleeve_id != result.sleeve_id
                or existing.instance_id != result.instance_id
                or existing.strategy_id != result.strategy_id
                or existing.input_snapshot_id != result.input_snapshot_id
                or existing.input_snapshot_hash != result.input_snapshot_hash
                or existing.strategy_dsl_hash != result.strategy_dsl_hash
                or existing.decision_kind != result.decision_kind
                or existing.envelope_json != result.envelope
                or existing.capability_manifest_version
                != result.capability_manifest_version
                or existing.compliance_policy_version
                != result.compliance_policy_version
                or existing.compliance_policy_hash != result.compliance_policy_hash
                or existing.gate_refusal_codes_json != result.gate_refusal_codes
            ):
                raise ConflictError(
                    f"decision_id {result.decision_id!r} already exists with conflicting metadata or content"
                ) from None
            return result


def get_decision_envelope(decision_id: str) -> DecisionEnvelopeResponse | None:
    with Session(engine()) as db:
        row = db.get(DecisionEnvelopeRecord, decision_id)
        if row is None:
            return None
        return DecisionEnvelopeResponse(
            decision_id=row.decision_id,
            execution_mode=cast(ExecutionMode, row.execution_mode),
            portfolio_id=row.portfolio_id,
            sleeve_id=row.sleeve_id,
            instance_id=row.instance_id,
            strategy_id=row.strategy_id,
            input_snapshot_id=row.input_snapshot_id,
            input_snapshot_hash=row.input_snapshot_hash,
            strategy_dsl_hash=row.strategy_dsl_hash,
            decision_kind=row.decision_kind,
            content_hash=row.content_hash,
            envelope=row.envelope_json,
            capability_manifest_version=row.capability_manifest_version,
            compliance_policy_version=row.compliance_policy_version,
            compliance_policy_hash=row.compliance_policy_hash,
            gate_refusal_codes=row.gate_refusal_codes_json,
        )
