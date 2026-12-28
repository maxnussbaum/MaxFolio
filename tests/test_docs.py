"""Guard tests for contributor-facing docs, links, targets, and public boundary (M00e)."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_FILES = (
    "README.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "DISCLAIMER.md",
    "LICENSE",
    "NOTICE",
    "AGENTS.md",
    "PROJECT_CONTEXT.md",
    "docs/PROMPTS.md",
    "docs/OPERATIONS.md",
    "docs/ARCHITECTURE.md",
    "docs/DATA_MODEL.md",
    "docs/DECISIONS.md",
    "docs/TESTING.md",
    "docs/VALIDATION.md",
    "ROADMAP.md",
    "REQUIREMENTS.md",
    "FEATURES.md",
    ".github/ISSUE_TEMPLATE/Defect.yml",
    ".github/ISSUE_TEMPLATE/Enhancement.yml",
    ".github/pull_request_template.md",
)

MARKDOWN_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
MAKE_TARGET_DEF_RE = re.compile(r"^([A-Za-z0-9_.-]+)\s*:(?!=)", re.MULTILINE)
MAKE_CMD_RE = re.compile(r"\bmake\s+([a-z][a-z0-9_-]*)")


def _as_mapping(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError(f"Expected mapping, got {type(value).__name__}")
    return cast(dict[str, object], value)


def _makefile_targets() -> set[str]:
    text = (ROOT / "Makefile").read_text()
    targets: set[str] = set()
    for match in MAKE_TARGET_DEF_RE.finditer(text):
        name = match.group(1)
        if not name.startswith("."):
            targets.add(name)
    for line in text.splitlines():
        if line.startswith(".PHONY:"):
            targets.update(line.removeprefix(".PHONY:").split())
    return targets


def _markdown_doc_files() -> list[Path]:
    files = [
        ROOT / name
        for name in (
            "README.md",
            "PROJECT_CONTEXT.md",
            "CONTRIBUTING.md",
            "SECURITY.md",
            "DISCLAIMER.md",
            "AGENTS.md",
        )
    ]
    files.extend(sorted((ROOT / "docs").rglob("*.md")))
    return files


def test_required_contributor_files_exist() -> None:
    missing = [
        rel
        for rel in REQUIRED_FILES
        if not (ROOT / rel).is_file() or not (ROOT / rel).read_text().strip()
    ]
    assert not missing, f"Missing or empty required contributor files: {missing}"


def test_licensing_and_attribution_invariants() -> None:
    license_text = (ROOT / "LICENSE").read_text()
    notice_text = (ROOT / "NOTICE").read_text()
    readme_text = (ROOT / "README.md").read_text()

    assert "PolyForm Noncommercial License 1.0.0" in license_text
    assert "Copyright 2026 Max Nussbaum" in notice_text
    assert "Maxfolio" in readme_text
    assert "PolyForm Noncommercial 1.0.0" in readme_text
    assert "NOTICE" in readme_text


def test_version_parity_across_manifests() -> None:
    cargo = _as_mapping(tomllib.loads((ROOT / "Cargo.toml").read_text()))
    cargo_workspace = _as_mapping(cargo["workspace"])
    cargo_package = _as_mapping(cargo_workspace["package"])

    pyproject = _as_mapping(tomllib.loads((ROOT / "pyproject.toml").read_text()))
    pyproject_project = _as_mapping(pyproject["project"])

    package_json = _as_mapping(
        cast(object, json.loads((ROOT / "frontend/package.json").read_text()))
    )

    assert cargo_package["version"] == "0.1.0"
    assert pyproject_project["version"] == "0.1.0"
    assert package_json["version"] == "0.1.0"


def test_internal_markdown_links_resolve() -> None:
    broken: list[str] = []
    for doc in _markdown_doc_files():
        text = doc.read_text()
        for match in MARKDOWN_LINK_RE.finditer(text):
            raw_target = match.group(1).strip()
            if raw_target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path_part = raw_target.split("#", 1)[0]
            if not path_part:
                continue
            resolved = (doc.parent / path_part).resolve()
            if not resolved.exists():
                rel_doc = doc.relative_to(ROOT).as_posix()
                broken.append(f"{rel_doc} -> {raw_target}")
    assert not broken, f"Broken internal markdown links: {broken}"


def test_documented_make_targets_exist() -> None:
    targets = _makefile_targets()
    docs_to_check = (
        "README.md",
        "PROJECT_CONTEXT.md",
        "CONTRIBUTING.md",
        "SECURITY.md",
        "docs/OPERATIONS.md",
        "docs/PROMPTS.md",
    )
    missing: list[str] = []
    for rel in docs_to_check:
        text = (ROOT / rel).read_text()
        for match in MAKE_CMD_RE.finditer(text):
            target = match.group(1)
            if target not in targets:
                missing.append(f"{rel}: make {target}")
    assert not missing, f"Documented make targets missing from Makefile: {missing}"


def test_pr_template_requires_issue_link_and_terms() -> None:
    text = (ROOT / ".github/pull_request_template.md").read_text()
    assert "Closes #<issue>" in text
    assert "contributor terms" in text.lower()


def test_no_stale_foundation_claims() -> None:
    project_context = (ROOT / "PROJECT_CONTEXT.md").read_text()
    readme = (ROOT / "README.md").read_text()
    prompts = (ROOT / "docs/PROMPTS.md").read_text()
    architecture = (ROOT / "docs/ARCHITECTURE.md").read_text()
    data_model = (ROOT / "docs/DATA_MODEL.md").read_text()

    assert "M00c and M00d remain open" not in project_context
    assert "twelve intentionally disabled sections" not in readme
    assert (
        "The only persisted application object is a verification receipt" not in readme
    )
    assert "Inspect M00c" not in prompts
    assert "two FastAPI GET routes" not in architecture
    assert "PyO3 extension exposes only the Rust release version" not in architecture

    for table in (
        "workflow_checkpoints",
        "unresolved_failures",
        "capability_health_states",
        "degradation_events",
        "strategy_execution_configs",
        "execution_mode_audit_events",
        "experiment_cache_entries",
        "emergency_stops",
        "emergency_stop_events",
        "incidents",
        "alert_policies",
        "heartbeats",
        "operational_events",
    ):
        assert table in data_model, f"Missing table {table} in docs/DATA_MODEL.md"
