from __future__ import annotations

import hashlib
import json
import re
from typing import cast

import pytest
from fastapi.testclient import TestClient
from maxfolio.api import app
from maxfolio.config_catalog import (
    ConfigSchemaDescriptor,
    get_config_schema,
    list_config_schemas,
    list_config_templates,
)
from pydantic import ValidationError


def _canonical_hash_without_field(model_dict: dict[str, object]) -> str:
    payload: dict[str, object] = {
        k: v for k, v in model_dict.items() if k != "content_hash"
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def test_list_config_schemas_returns_strategy_and_onboarding_schemas() -> None:
    resp = list_config_schemas()
    ids = [s.schema_id for s in resp.schemas]
    assert "strategy_allocation" in ids
    assert "account_onboarding" in ids
    assert len(resp.schemas) == 2


def test_schema_content_hashes_are_deterministic_sha256() -> None:
    for schema in list_config_schemas().schemas:
        assert re.fullmatch(r"[0-9a-f]{64}", schema.content_hash)
        expected = _canonical_hash_without_field(schema.model_dump(mode="json"))
        assert schema.content_hash == expected

    for template in list_config_templates().templates:
        assert re.fullmatch(r"[0-9a-f]{64}", template.content_hash)
        expected = _canonical_hash_without_field(template.model_dump(mode="json"))
        assert template.content_hash == expected


def test_schema_references_glossary_formulas_and_sections_cleanly() -> None:
    for schema in list_config_schemas().schemas:
        section_ids = {s.id for s in schema.sections}
        glossary_ids = {g.id for g in schema.glossary}
        formula_ids = {f.id for f in schema.formulas}

        assert len(section_ids) == len(schema.sections)
        assert len(glossary_ids) == len(schema.glossary)
        assert len(formula_ids) == len(schema.formulas)

        for field in schema.fields:
            assert field.section_id in section_ids
            for gid in field.glossary_ids:
                assert gid in glossary_ids
            if field.formula_id is not None:
                assert field.formula_id in formula_ids

        for example in schema.risk_examples:
            assert example.formula_id in formula_ids


def test_all_templates_validate_against_target_schema_fields() -> None:
    for template in list_config_templates().templates:
        schema = get_config_schema(template.schema_id)
        assert schema is not None
        assert template.schema_version == schema.version

        field_map = {f.key: f for f in schema.fields}
        for key, value in template.values.items():
            assert key in field_map, (
                f"unknown key {key} in template {template.template_id}"
            )
            field = field_map[key]
            if field.field_type in ("number", "integer", "percent_bps"):
                assert isinstance(value, (int, float)) and not isinstance(value, bool)
                if field.field_type in ("integer", "percent_bps"):
                    assert isinstance(value, int)
                if field.min_value is not None:
                    assert value >= field.min_value
                if field.max_value is not None:
                    assert value <= field.max_value
            elif field.field_type == "boolean":
                assert isinstance(value, bool)
            elif field.field_type == "select":
                allowed = {opt.value for opt in field.options}
                assert value in allowed
            elif field.field_type == "text":
                assert isinstance(value, str)
                if field.min_length is not None:
                    assert len(value) >= field.min_length
                if field.max_length is not None:
                    assert len(value) <= field.max_length
            elif field.field_type == "symbol_list":
                assert isinstance(value, list)
                assert all(isinstance(item, str) for item in value)

        for field in schema.fields:
            if field.required:
                assert field.key in template.values


def test_schema_models_forbid_extra_fields() -> None:
    schema = get_config_schema("strategy_allocation")
    assert schema is not None
    raw = schema.model_dump(mode="json")
    raw["unexpected_script"] = "alert(1)"
    with pytest.raises(ValidationError):
        ConfigSchemaDescriptor.model_validate(raw)


def test_get_config_schema_unknown_returns_none() -> None:
    assert get_config_schema("does_not_exist") is None


def test_list_config_templates_filters_by_schema_id() -> None:
    all_templates = list_config_templates().templates
    assert len(all_templates) >= 3
    strategy_templates = list_config_templates(
        schema_id="strategy_allocation"
    ).templates
    assert len(strategy_templates) >= 2
    assert all(t.schema_id == "strategy_allocation" for t in strategy_templates)
    empty = list_config_templates(schema_id="nonexistent_schema").templates
    assert empty == []


def test_config_catalog_api_endpoints() -> None:
    client = TestClient(app)

    schemas_resp = client.get("/api/v1/config-schemas")
    assert schemas_resp.status_code == 200
    schemas_body = cast(dict[str, object], schemas_resp.json())
    schemas_list = cast(list[object], schemas_body["schemas"])
    assert len(schemas_list) == 2

    one_resp = client.get("/api/v1/config-schemas/strategy_allocation")
    assert one_resp.status_code == 200
    one_body = cast(dict[str, object], one_resp.json())
    assert one_body["schema_id"] == "strategy_allocation"
    assert one_body["version"] == "1.0.0"

    missing_resp = client.get("/api/v1/config-schemas/unknown-schema")
    assert missing_resp.status_code == 404

    tpl_all = client.get("/api/v1/config-templates")
    assert tpl_all.status_code == 200
    tpl_all_body = cast(dict[str, object], tpl_all.json())
    tpl_all_list = cast(list[object], tpl_all_body["templates"])
    assert len(tpl_all_list) >= 3

    tpl_filtered = client.get(
        "/api/v1/config-templates", params={"schema_id": "strategy_allocation"}
    )
    assert tpl_filtered.status_code == 200
    tpl_filtered_body = cast(dict[str, object], tpl_filtered.json())
    filtered = cast(list[dict[str, object]], tpl_filtered_body["templates"])
    assert len(filtered) >= 2
    assert all(t["schema_id"] == "strategy_allocation" for t in filtered)
