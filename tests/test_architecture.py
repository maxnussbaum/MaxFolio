from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path("scripts").resolve()))
from architecture import (
    check_crate_lint_inheritance,
    check_forbidden_rust_attributes,
    check_wall_clock_in_rust,
)


@pytest.mark.parametrize(
    "snippet",
    [
        "use std::time::SystemTime;",
        "use std::time::Instant;",
        "use std::time;",
        "let t = std::time::UNIX_EPOCH;",
        "let now = chrono::Utc::now();",
        "let now = chrono::Local::now();",
        "let now = OffsetDateTime::now_utc();",
        "let now = jiff::Timestamp::now();",
    ],
)
def test_check_wall_clock_in_rust_flags_forbidden_patterns(snippet: str) -> None:
    violations = check_wall_clock_in_rust(snippet, "crates/domain/src/lib.rs")
    assert violations, f"Expected violation for: {snippet}"


@pytest.mark.parametrize(
    "snippet",
    [
        "// std::time::SystemTime::now()",
        "/* chrono::Utc::now() */",
        "pub struct Stamp { pub at: chrono::DateTime<chrono::Utc> }",
    ],
)
def test_check_wall_clock_in_rust_allows_comments_and_pure_types(snippet: str) -> None:
    violations = check_wall_clock_in_rust(snippet, "crates/domain/src/lib.rs")
    assert violations == []


def test_check_crate_lint_inheritance_passes_when_workspace_true() -> None:
    manifest = """
[package]
name = "maxfolio-domain"
version.workspace = true

[lints]
workspace = true
"""
    assert check_crate_lint_inheritance(manifest, "crates/domain/Cargo.toml") == []


@pytest.mark.parametrize(
    "manifest",
    [
        '[package]\nname = "maxfolio-bad"\n',
        '[package]\nname = "maxfolio-bad"\n[lints]\nworkspace = false\n',
        '[package]\nname = "maxfolio-bad"\n[lints.rust]\nunsafe_code = "allow"\n',
    ],
)
def test_check_crate_lint_inheritance_rejects_missing_or_false(manifest: str) -> None:
    violations = check_crate_lint_inheritance(manifest, "crates/bad/Cargo.toml")
    assert violations, f"Expected violation for manifest:\n{manifest}"


@pytest.mark.parametrize(
    "snippet",
    [
        "#[allow(unsafe_code)]\npub fn f() {}",
        "#![allow(unsafe_code)]",
        "#[allow(clippy::unwrap_used)]\npub fn f() {}",
        "#[allow(clippy::expect_used)]\npub fn f() {}",
        "#[allow(clippy::panic)]\npub fn f() {}",
        "#[expect(clippy::unwrap_used)]\npub fn f() {}",
        "#[cfg_attr(not(test), allow(clippy::unwrap_used))]\npub fn f() {}",
        '#[cfg_attr(feature = "x", expect(unsafe_code))]\npub fn f() {}',
        '#[cfg_attr(all(feature = "x", feature = "y"), allow(unsafe_code))]\npub fn f() {}',
        '#[cfg_attr(all(not(test), feature = "x"), allow(clippy::unwrap_used))]\npub fn f() {}',
    ],
)
def test_check_forbidden_rust_attributes_flags_allow_overrides(snippet: str) -> None:
    violations = check_forbidden_rust_attributes(snippet, "crates/domain/src/lib.rs")
    assert violations, f"Expected violation for: {snippet}"


@pytest.mark.parametrize(
    "snippet",
    [
        "// #[allow(unsafe_code)]",
        "/* #[allow(clippy::unwrap_used)] */",
        "#![forbid(unsafe_code)]",
        'let msg = "#[allow(unsafe_code)]";',
        'let raw = r#"#[allow(unsafe_code)]"#;',
    ],
)
def test_check_forbidden_rust_attributes_allows_comments_strings_and_forbid(
    snippet: str,
) -> None:
    violations = check_forbidden_rust_attributes(snippet, "crates/domain/src/lib.rs")
    assert violations == []


def test_check_crate_lint_inheritance_reports_malformed_toml() -> None:
    violations = check_crate_lint_inheritance(
        "[package\nname = broken", "crates/bad/Cargo.toml"
    )
    assert violations
    assert "Failed to parse Cargo.toml" in violations[0]
