"""Early dependency and clock-isolation checks. Extend as real adapters arrive."""

import ast
import re
import tomllib
from pathlib import Path

_COMMENT_OR_STRING_RE = re.compile(
    r'r(#*)"[\s\S]*?"\1|"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/'
)

_FORBIDDEN_WALL_CLOCK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("std::time", re.compile(r"\bstd::time\b")),
    ("chrono::Utc::now", re.compile(r"\bchrono::Utc::now\b")),
    ("chrono::Local::now", re.compile(r"\bchrono::Local::now\b")),
    ("OffsetDateTime::now_utc", re.compile(r"\bOffsetDateTime::now_utc\b")),
    ("jiff::Timestamp::now", re.compile(r"\bjiff::Timestamp::now\b")),
)

_FORBIDDEN_ALLOW_ATTR_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "allow/expect(unsafe_code)",
        re.compile(
            r"#!?\[(?:\s*cfg_attr\([^]]*,\s*)?\s*(?:allow|expect)\s*\([^]]*\bunsafe_code\b"
        ),
    ),
    (
        "allow/expect(clippy::unwrap_used)",
        re.compile(
            r"#!?\[(?:\s*cfg_attr\([^]]*,\s*)?\s*(?:allow|expect)\s*\([^]]*\bclippy::unwrap_used\b"
        ),
    ),
    (
        "allow/expect(clippy::expect_used)",
        re.compile(
            r"#!?\[(?:\s*cfg_attr\([^]]*,\s*)?\s*(?:allow|expect)\s*\([^]]*\bclippy::expect_used\b"
        ),
    ),
    (
        "allow/expect(clippy::panic)",
        re.compile(
            r"#!?\[(?:\s*cfg_attr\([^]]*,\s*)?\s*(?:allow|expect)\s*\([^]]*\bclippy::panic\b"
        ),
    ),
)


def _strip_rust_comments(source: str) -> str:
    """Strip // line comments and /* ... */ block comments while preserving strings."""

    def _replace(match: re.Match[str]) -> str:
        token = match.group(0)
        if token.startswith('"'):
            return token
        return " "

    return _COMMENT_OR_STRING_RE.sub(_replace, source)


def _strip_rust_comments_and_strings(source: str) -> str:
    """Strip Rust comments and string literals for attribute scanning."""

    def _replace(match: re.Match[str]) -> str:
        return " " * len(match.group(0))

    return _COMMENT_OR_STRING_RE.sub(_replace, source)


def check_wall_clock_in_rust(source: str, path: str) -> list[str]:
    """Return violation messages for forbidden wall-clock imports or calls in Rust source."""
    stripped = _strip_rust_comments(source)
    violations: list[str] = []
    for label, pattern in _FORBIDDEN_WALL_CLOCK_PATTERNS:
        if pattern.search(stripped):
            violations.append(
                f"Forbidden wall-clock usage ({label}) in Rust source: {path}"
            )
    return violations


def _parse_manifest_and_check_lints(
    manifest_text: str, path: str
) -> tuple[dict[str, object] | None, list[str]]:
    """Parse a Cargo.toml once and validate [lints] workspace = true."""
    try:
        manifest = tomllib.loads(manifest_text)
    except tomllib.TOMLDecodeError as exc:
        return None, [f"Failed to parse Cargo.toml {path}: {exc}"]
    lints = manifest.get("lints")
    if isinstance(lints, dict) and lints.get("workspace") is True:
        return manifest, []
    return manifest, [
        f"Financial crate must declare '[lints] workspace = true': {path}"
    ]


def check_crate_lint_inheritance(manifest_text: str, path: str) -> list[str]:
    """Ensure every financial crate inherits [lints] workspace = true."""
    _, violations = _parse_manifest_and_check_lints(manifest_text, path)
    return violations


def check_forbidden_rust_attributes(source: str, path: str) -> list[str]:
    """Reject allow/expect(...) overrides that weaken unsafe/panic/unwrap workspace lints."""
    stripped = _strip_rust_comments_and_strings(source)
    violations: list[str] = []
    for label, pattern in _FORBIDDEN_ALLOW_ATTR_PATTERNS:
        if pattern.search(stripped):
            violations.append(
                f"Forbidden lint override attribute ({label}) in Rust source: {path}"
            )
    return violations


def main() -> None:
    """Run architecture governance checks across backend, crates, and frontend."""
    for p in Path("backend/maxfolio").rglob("*.py"):
        if "providers" in p.parts:
            continue
        for node in ast.walk(ast.parse(p.read_text())):
            modules = []
            if isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            elif isinstance(node, ast.Import):
                modules = [n.name for n in node.names]
            if any(m.split(".")[0] in {"public_api_sdk", "alpaca"} for m in modules):
                raise SystemExit(f"Provider dependency outside adapter: {p}")

    for p in Path("crates").glob("*/Cargo.toml"):
        manifest, lint_violations = _parse_manifest_and_check_lints(
            p.read_text(), str(p)
        )
        if lint_violations or manifest is None:
            raise SystemExit("\n".join(lint_violations))
        deps = manifest.get("dependencies", {})
        if not isinstance(deps, dict):
            raise SystemExit(f"Invalid [dependencies] table in financial crate: {p}")
        if set(deps) & {"sqlx", "reqwest", "pyo3", "tokio-postgres", "postgres"}:
            raise SystemExit(f"External dependency in financial crate: {p}")
        if "chrono" in deps:
            chrono_spec = deps["chrono"]
            if (
                not isinstance(chrono_spec, dict)
                or chrono_spec.get("default-features") is not False
            ):
                raise SystemExit(
                    f"chrono must set default-features = false in financial crate: {p}"
                )
            if "clock" in chrono_spec.get("features", []):
                raise SystemExit(
                    f"chrono 'clock' feature is forbidden in financial crate: {p}"
                )

    for p in Path("crates").rglob("*.rs"):
        source = p.read_text()
        violations = check_wall_clock_in_rust(
            source, str(p)
        ) + check_forbidden_rust_attributes(source, str(p))
        if violations:
            raise SystemExit("\n".join(violations))

    for p in Path("frontend/src").rglob("*.ts*"):
        if "generated" not in p.parts and re.search(r"\bfetch\s*\(", p.read_text()):
            raise SystemExit(f"Use Orval instead of fetch: {p}")


if __name__ == "__main__":
    main()
