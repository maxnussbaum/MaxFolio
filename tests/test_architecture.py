from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path("scripts").resolve()))
from architecture import check_wall_clock_in_rust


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
