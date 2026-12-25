"""Early dependency and clock-isolation checks. Extend as real adapters arrive."""

import ast
import re
import tomllib
from pathlib import Path

_COMMENT_OR_STRING_RE = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/')

_FORBIDDEN_WALL_CLOCK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("std::time", re.compile(r"\bstd::time\b")),
    ("chrono::Utc::now", re.compile(r"\bchrono::Utc::now\b")),
    ("chrono::Local::now", re.compile(r"\bchrono::Local::now\b")),
    ("OffsetDateTime::now_utc", re.compile(r"\bOffsetDateTime::now_utc\b")),
    ("jiff::Timestamp::now", re.compile(r"\bjiff::Timestamp::now\b")),
)


def _strip_rust_comments(source: str) -> str:
    """Strip // line comments and /* ... */ block comments while preserving strings."""

    def _replace(match: re.Match[str]) -> str:
        token = match.group(0)
        if token.startswith('"'):
            return token
        return " "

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
        deps = tomllib.loads(p.read_text()).get("dependencies", {})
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
        violations = check_wall_clock_in_rust(p.read_text(), str(p))
        if violations:
            raise SystemExit("\n".join(violations))

    for p in Path("frontend/src").rglob("*.ts*"):
        if "generated" not in p.parts and re.search(r"\bfetch\s*\(", p.read_text()):
            raise SystemExit(f"Use Orval instead of fetch: {p}")


if __name__ == "__main__":
    main()
