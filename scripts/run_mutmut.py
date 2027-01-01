"""Run bounded, optionally sharded mutmut mutation testing against MaxFolio backend modules (M00f, Q670).

mutmut 3.x only maps source paths under '.', 'src/', or 'source/' to importable package names,
whereas MaxFolio keeps its Python package under 'backend/maxfolio/'. This wrapper stages an
ephemeral workspace under '.cache/mutmut-work/' with 'src/maxfolio/' so trampoline keys match
runtime imports exactly, supports deterministic 'shard/total' sharding, and exports survivor
reports into 'mutmut-out/'.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parent.parent
WORK_DIR = ROOT / ".cache" / "mutmut-work"
OUT_DIR = ROOT / "mutmut-out"

MODULE_TESTS: dict[str, tuple[str, ...]] = {
    "ledger": ("tests/test_ledger.py",),
    "outcomes": ("tests/test_outcomes.py",),
    "virtual_ownership": ("tests/test_virtual_ownership.py",),
    "sleeves": (
        "tests/test_sleeves_and_decisions.py",
        "tests/test_capability_gate.py",
        "tests/test_api_fuzz.py",
    ),
    "execution_modes": ("tests/test_execution_modes.py",),
    "reconciliation": ("tests/test_reconciliation.py",),
    "projections": ("tests/test_projections.py",),
    "degradation": ("tests/test_degradation.py",),
}


def _find_mutmut() -> str | None:
    venv_bin = ROOT / ".venv" / "bin" / "mutmut"
    if venv_bin.is_file():
        return str(venv_bin)
    return shutil.which("mutmut")


def parse_target(raw_target: str) -> list[str]:
    if not raw_target:
        return list(MODULE_TESTS.keys())
    path = Path(raw_target)
    name = path.stem if path.suffix == ".py" else path.name
    if name not in MODULE_TESTS:
        raise SystemExit(
            f"Unknown MUTMUT_TARGET={raw_target!r}; expected one of: {', '.join(MODULE_TESTS)}"
        )
    return [name]


def parse_shard(raw_shard: str) -> tuple[int, int] | None:
    if not raw_shard:
        return None
    parts = raw_shard.split("/")
    if len(parts) != 2:
        raise SystemExit(f"Invalid MUTMUT_SHARD={raw_shard!r}; expected 'index/total'")
    try:
        index, total = int(parts[0]), int(parts[1])
    except ValueError as exc:
        raise SystemExit(
            f"Invalid MUTMUT_SHARD={raw_shard!r}; expected integer 'index/total'"
        ) from exc
    if total <= 0 or index < 0 or index >= total:
        raise SystemExit(
            f"Invalid MUTMUT_SHARD={raw_shard!r}; require 0 <= index < total"
        )
    return index, total


def stage_workspace(modules: list[str], extra_tests: list[str] | None = None) -> None:
    if WORK_DIR.exists():
        shutil.rmtree(WORK_DIR)
    WORK_DIR.mkdir(parents=True)

    shutil.copytree(ROOT / "backend" / "maxfolio", WORK_DIR / "src" / "maxfolio")
    shutil.copytree(ROOT / "tests", WORK_DIR / "tests")
    shutil.copytree(ROOT / "migrations", WORK_DIR / "migrations")
    shutil.copytree(ROOT / "config", WORK_DIR / "config")
    shutil.copy2(ROOT / "alembic.ini", WORK_DIR / "alembic.ini")

    source_paths = [f"src/maxfolio/{mod}.py" for mod in modules]
    tests_selected: list[str] = []
    for mod in modules:
        for t in MODULE_TESTS[mod]:
            if t not in tests_selected:
                tests_selected.append(t)
    if extra_tests:
        for t in extra_tests:
            if t not in tests_selected:
                tests_selected.append(t)

    source_toml = ",\n    ".join(f'"{p}"' for p in source_paths)
    tests_toml = ",\n    ".join(f'"{t}"' for t in tests_selected)

    pyproject_content = f"""[project]
name = "maxfolio-mutmut-stage"
version = "0.0.0"

[tool.pytest.ini_options]
asyncio_default_fixture_loop_scope = "function"
testpaths = ["tests"]

[tool.mutmut]
source_paths = [
    {source_toml},
]
pytest_add_cli_args_test_selection = [
    {tests_toml},
]
also_copy = ["src/maxfolio/", "config/"]
"""
    (WORK_DIR / "pyproject.toml").write_text(pyproject_content)


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    return env


def _collect_mutant_keys(modules: list[str]) -> list[str]:
    keys: list[str] = []
    for mod in modules:
        meta_path = WORK_DIR / "mutants" / "src" / "maxfolio" / f"{mod}.py.meta"
        if not meta_path.is_file():
            continue
        raw = cast(dict[str, object], json.loads(meta_path.read_text()))
        exit_map = cast(dict[str, object], raw.get("exit_code_by_key", {}))
        keys.extend(sorted(exit_map.keys()))
    return keys


def _generate_mutants_only(mutmut_bin: str, env: dict[str, str]) -> None:
    """Invoke mutmut mutation generation without running every mutant."""
    python_bin = str(Path(mutmut_bin).parent / "python")
    if not Path(python_bin).is_file():
        python_bin = sys.executable
    code = (
        "from mutmut.__main__ import copy_also_copy_files, create_mutants; "
        "from mutmut.configuration import get_mutants_dir; "
        "get_mutants_dir().mkdir(parents=True, exist_ok=True); "
        "copy_also_copy_files(); "
        "create_mutants(max_children=1)"
    )
    proc = subprocess.run([python_bin, "-c", code], cwd=WORK_DIR, env=env, check=False)
    if proc.returncode != 0:
        raise SystemExit(
            f"mutmut mutant generation failed with exit code {proc.returncode}"
        )


def export_reports(
    mutmut_bin: str,
    env: dict[str, str],
    modules: list[str],
    shard: tuple[int, int] | None,
) -> dict[str, int]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    export_proc = subprocess.run(
        [mutmut_bin, "export-cicd-stats"],
        cwd=WORK_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if export_proc.returncode != 0:
        raise SystemExit(
            f"mutmut export-cicd-stats failed with exit code {export_proc.returncode}: "
            f"{(export_proc.stderr or export_proc.stdout).strip()}"
        )
    stats_src = WORK_DIR / "mutants" / "mutmut-cicd-stats.json"
    if not stats_src.is_file():
        raise SystemExit(f"mutmut-cicd-stats.json missing after export: {stats_src}")
    stats: dict[str, int] = {}
    shutil.copy2(stats_src, OUT_DIR / "stats.json")
    parsed = cast(dict[str, object], json.loads(stats_src.read_text()))
    for key, value in parsed.items():
        if isinstance(value, int) and not isinstance(value, bool):
            stats[key] = value
    if stats.get("total", 0) == 0:
        raise SystemExit(f"mutmut-cicd-stats.json reported zero mutants for {modules}")

    results_proc = subprocess.run(
        [mutmut_bin, "results"],
        cwd=WORK_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    (OUT_DIR / "results.txt").write_text(results_proc.stdout + results_proc.stderr)

    shard_label = f"{shard[0]}/{shard[1]}" if shard is not None else "all"
    survived = stats.get("survived", 0)
    timeout = stats.get("timeout", 0)
    suspicious = stats.get("suspicious", 0)
    no_tests = stats.get("no_tests", 0)
    segfault = stats.get("segfault", 0)
    killed = stats.get("killed", 0)
    total = stats.get("total", 0)

    lines = [
        f"### Python Mutation Testing Summary (`{','.join(modules)}`, shard `{shard_label}`)",
        f"- Killed: `{killed}`",
        f"- Survived: `{survived}`",
        f"- Timeout: `{timeout}`",
        f"- Suspicious: `{suspicious}`",
        f"- No tests: `{no_tests}`",
        f"- Segfault: `{segfault}`",
        f"- Total: `{total}`",
    ]
    bad_lines = [
        line
        for line in results_proc.stdout.splitlines()
        if any(
            marker in line
            for marker in (
                "🙁",
                "⏰",
                "🤔",
                "🫥",
                ": survived",
                ": timeout",
                ": suspicious",
                ": no tests",
                ": segfault",
            )
        )
    ]
    if bad_lines:
        lines.append("")
        lines.append("<details><summary>Non-killed mutants (first 60)</summary>")
        lines.append("")
        lines.append("```")
        lines.extend(bad_lines[:60])
        lines.append("```")
        lines.append("</details>")
    (OUT_DIR / "summary.md").write_text("\n".join(lines) + "\n")
    return stats


def main() -> int:
    mutmut_bin = _find_mutmut()
    if mutmut_bin is None:
        if os.environ.get("CI_REQUIRE_TOOLS", "0") == "1":
            print(
                "ERROR: mutmut is required when CI_REQUIRE_TOOLS=1",
                file=sys.stderr,
            )
            return 1
        print("SKIP mutate-python: install mutmut (pinned in nightly.yml)")
        return 0

    modules = parse_target(os.environ.get("MUTMUT_TARGET", ""))
    shard = parse_shard(os.environ.get("MUTMUT_SHARD", ""))
    max_children = os.environ.get("MUTMUT_MAX_CHILDREN", "2")
    advisory = os.environ.get("MUTMUT_ADVISORY", "0") == "1"

    stage_workspace(modules)
    env = _clean_env()

    selected_mutants: list[str] = []
    if shard is not None:
        _generate_mutants_only(mutmut_bin, env)
        all_keys = _collect_mutant_keys(modules)
        if not all_keys:
            print(
                f"ERROR: no mutants discovered for {modules} during sharded run",
                file=sys.stderr,
            )
            return 1
        idx, total = shard
        selected_mutants = [key for i, key in enumerate(all_keys) if i % total == idx]
        if not selected_mutants:
            print(f"No mutants assigned to shard {idx}/{total} for {modules}")
            return 0
        print(
            f"Running shard {idx}/{total}: {len(selected_mutants)}/{len(all_keys)} mutants for {modules}"
        )

    cmd = [mutmut_bin, "run", "--max-children", max_children, *selected_mutants]
    run_proc = subprocess.run(cmd, cwd=WORK_DIR, env=env, check=False)

    stats = export_reports(mutmut_bin, env, modules, shard)
    print((OUT_DIR / "summary.md").read_text(), end="")

    bad_count = (
        stats.get("survived", 0)
        + stats.get("timeout", 0)
        + stats.get("suspicious", 0)
        + stats.get("no_tests", 0)
        + stats.get("segfault", 0)
    )
    if run_proc.returncode != 0 or bad_count > 0:
        if advisory:
            print(
                f"WARN mutate-python: {bad_count} non-killed mutant(s) recorded in mutmut-out/ (advisory)"
            )
            return 0
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
