"""Evaluate Python, Rust, and Web coverage JSON reports against config/coverage_targets.toml."""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SuiteThreshold:
    target_lines: float
    target_branches: float
    enforced_floor_lines: float
    enforced_floor_branches: float


@dataclass(frozen=True)
class CoverageResult:
    suite: str
    lines_pct: float
    branches_pct: float
    floor_lines: float
    floor_branches: float
    target_lines: float
    target_branches: float
    passed: bool
    reason: str


def _expect_float(mapping: dict[str, object], key: str, context: str) -> float:
    raw = mapping.get(key)
    if isinstance(raw, bool) or not isinstance(raw, int | float):
        raise ValueError(f"Expected numeric {key!r} in {context}")
    return float(raw)


def _expect_dict(value: object, context: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"Expected object in {context}")
    out: dict[str, object] = {}
    for k, v in value.items():
        if not isinstance(k, str):
            raise ValueError(f"Expected string key in {context}")
        out[k] = v
    return out


def _load_threshold(config: dict[str, object], suite: str) -> SuiteThreshold:
    section = _expect_dict(config.get(suite), f"config[{suite}]")
    return SuiteThreshold(
        target_lines=_expect_float(section, "target_lines", suite),
        target_branches=_expect_float(section, "target_branches", suite),
        enforced_floor_lines=_expect_float(section, "enforced_floor_lines", suite),
        enforced_floor_branches=_expect_float(
            section, "enforced_floor_branches", suite
        ),
    )


def _pct(covered: float, total: float) -> float:
    if total <= 0.0:
        return 100.0
    return (covered / total) * 100.0


def _parse_python(path: Path) -> tuple[float, float]:
    data = _expect_dict(json.loads(path.read_text()), str(path))
    totals = _expect_dict(data.get("totals"), f"{path}.totals")
    num_statements = _expect_float(totals, "num_statements", "python.totals")
    if num_statements <= 0.0:
        raise ValueError(f"Python coverage report has no measured statements: {path}")
    lines = _pct(
        _expect_float(totals, "covered_lines", "python.totals"), num_statements
    )
    num_branches = _expect_float(totals, "num_branches", "python.totals")
    branches = (
        _pct(_expect_float(totals, "covered_branches", "python.totals"), num_branches)
        if num_branches > 0.0
        else 0.0
    )
    return lines, branches


def _parse_rust(path: Path) -> tuple[float, float]:
    data = _expect_dict(json.loads(path.read_text()), str(path))
    items = data.get("data")
    if not isinstance(items, list) or not items:
        raise ValueError(f"Expected non-empty 'data' array in {path}")
    lines_covered = 0.0
    lines_count = 0.0
    branches_covered = 0.0
    branches_count = 0.0
    for idx, item in enumerate(items):
        entry = _expect_dict(item, f"{path}.data[{idx}]")
        totals = _expect_dict(entry.get("totals"), f"{path}.data[{idx}].totals")
        lines_obj = _expect_dict(totals.get("lines"), f"{path}.data[{idx}].lines")
        lines_covered += _expect_float(lines_obj, "covered", "rust.lines")
        lines_count += _expect_float(lines_obj, "count", "rust.lines")
        raw_branches = totals.get("branches")
        if raw_branches is not None:
            branches_obj = _expect_dict(raw_branches, f"{path}.data[{idx}].branches")
            branches_covered += _expect_float(branches_obj, "covered", "rust.branches")
            branches_count += _expect_float(branches_obj, "count", "rust.branches")
    if lines_count <= 0.0:
        raise ValueError(f"Rust coverage report has no measured lines: {path}")
    lines = _pct(lines_covered, lines_count)
    branches = _pct(branches_covered, branches_count) if branches_count > 0.0 else 0.0
    return lines, branches


def _parse_web(path: Path) -> tuple[float, float]:
    data = _expect_dict(json.loads(path.read_text()), str(path))
    total = _expect_dict(data.get("total"), f"{path}.total")
    lines_obj = _expect_dict(total.get("lines"), f"{path}.lines")
    branches_obj = _expect_dict(total.get("branches"), f"{path}.branches")
    lines = _expect_float(lines_obj, "pct", "web.lines")
    branches = _expect_float(branches_obj, "pct", "web.branches")
    return lines, branches


def _check_suite(
    suite: str, lines_pct: float, branches_pct: float, threshold: SuiteThreshold
) -> CoverageResult:
    failures: list[str] = []
    if lines_pct + 1e-9 < threshold.enforced_floor_lines:
        failures.append(
            f"lines {lines_pct:.1f}% < floor {threshold.enforced_floor_lines:.1f}%"
        )
    if (
        threshold.enforced_floor_branches > 0.0
        and branches_pct + 1e-9 < threshold.enforced_floor_branches
    ):
        failures.append(
            f"branches {branches_pct:.1f}% < floor {threshold.enforced_floor_branches:.1f}%"
        )
    return CoverageResult(
        suite=suite,
        lines_pct=lines_pct,
        branches_pct=branches_pct,
        floor_lines=threshold.enforced_floor_lines,
        floor_branches=threshold.enforced_floor_branches,
        target_lines=threshold.target_lines,
        target_branches=threshold.target_branches,
        passed=not failures,
        reason="; ".join(failures) if failures else "ok",
    )


def evaluate_reports(
    config_path: Path,
    *,
    python_json: Path | None = None,
    rust_json: Path | None = None,
    web_json: Path | None = None,
) -> list[CoverageResult]:
    config = _expect_dict(tomllib.loads(config_path.read_text()), str(config_path))
    results: list[CoverageResult] = []
    if python_json is not None:
        lines, branches = _parse_python(python_json)
        results.append(
            _check_suite("python", lines, branches, _load_threshold(config, "python"))
        )
    if rust_json is not None:
        lines, branches = _parse_rust(rust_json)
        results.append(
            _check_suite("rust", lines, branches, _load_threshold(config, "rust"))
        )
    if web_json is not None:
        lines, branches = _parse_web(web_json)
        results.append(
            _check_suite("web", lines, branches, _load_threshold(config, "web"))
        )
    return results


def render_markdown(results: Sequence[CoverageResult]) -> str:
    lines = [
        "| Suite | Lines | Floor | Target | Branches | Floor | Target | Status |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in results:
        status = "PASS" if r.passed else f"FAIL ({r.reason})"
        lines.append(
            f"| {r.suite} | {r.lines_pct:.1f}% | {r.floor_lines:.1f}% | "
            f"{r.target_lines:.1f}% | {r.branches_pct:.1f}% | "
            f"{r.floor_branches:.1f}% | {r.target_branches:.1f}% | {status} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check coverage against floors.")
    parser.add_argument(
        "--config", type=Path, default=Path("config/coverage_targets.toml")
    )
    parser.add_argument("--python-json", type=Path, default=None)
    parser.add_argument("--rust-json", type=Path, default=None)
    parser.add_argument("--web-json", type=Path, default=None)
    parser.add_argument("--write-markdown", type=Path, default=None)
    args = parser.parse_args(argv)

    results = evaluate_reports(
        args.config,
        python_json=args.python_json,
        rust_json=args.rust_json,
        web_json=args.web_json,
    )
    if not results:
        print("ERROR: at least one coverage report must be supplied", file=sys.stderr)
        return 2

    markdown = render_markdown(results)
    print(markdown, end="")
    if args.write_markdown is not None:
        args.write_markdown.parent.mkdir(parents=True, exist_ok=True)
        args.write_markdown.write_text(markdown)

    if any(not r.passed for r in results):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
