"""Unit tests for scripts/run_mutmut.py target/shard parsing and fail-closed tool checks (M00f)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path("scripts").resolve()))
import run_mutmut


def test_parse_target_accepts_path_stem_and_empty() -> None:
    assert run_mutmut.parse_target("backend/maxfolio/sleeves.py") == ["sleeves"]
    assert run_mutmut.parse_target("ledger") == ["ledger"]
    all_mods = run_mutmut.parse_target("")
    assert "sleeves" in all_mods
    assert "tests/test_capability_gate.py" in run_mutmut.MODULE_TESTS["sleeves"]
    assert "reconciliation" in all_mods
    assert len(all_mods) == 8


def test_parse_target_rejects_unknown_module() -> None:
    with pytest.raises(SystemExit, match="Unknown MUTMUT_TARGET"):
        run_mutmut.parse_target("backend/maxfolio/does_not_exist.py")


def test_parse_shard_validates_bounds_and_format() -> None:
    assert run_mutmut.parse_shard("") is None
    assert run_mutmut.parse_shard("0/3") == (0, 3)
    assert run_mutmut.parse_shard("2/3") == (2, 3)

    for bad in ("0", "0/0", "-1/2", "2/2", "1/2/3", "a/b"):
        with pytest.raises(SystemExit):
            run_mutmut.parse_shard(bad)


def test_stage_workspace_copies_config_assets_for_mutated_tests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work_dir = tmp_path / "mutmut-work"
    monkeypatch.setattr(run_mutmut, "WORK_DIR", work_dir)

    run_mutmut.stage_workspace(["sleeves"])

    assert (
        work_dir / "config" / "compliance" / "synthetic_compliance_policy_v1.toml"
    ).is_file()
    pyproject = (work_dir / "pyproject.toml").read_text(encoding="utf-8")
    assert 'also_copy = ["src/maxfolio/", "config/"]' in pyproject


def test_main_fails_closed_when_ci_requires_missing_mutmut(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(run_mutmut, "_find_mutmut", lambda: None)
    monkeypatch.setenv("CI_REQUIRE_TOOLS", "1")
    assert run_mutmut.main() == 1


def test_main_skips_locally_when_mutmut_missing(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(run_mutmut, "_find_mutmut", lambda: None)
    monkeypatch.setenv("CI_REQUIRE_TOOLS", "0")
    assert run_mutmut.main() == 0
    assert "SKIP mutate-python" in capsys.readouterr().out


def test_export_reports_fails_closed_on_missing_or_zero_stats(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import subprocess

    monkeypatch.setattr(run_mutmut, "WORK_DIR", tmp_path / "work")
    monkeypatch.setattr(run_mutmut, "OUT_DIR", tmp_path / "out")
    run_mutmut.WORK_DIR.mkdir(parents=True)

    def _fake_ok(*_args: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", _fake_ok)
    with pytest.raises(SystemExit, match="mutmut-cicd-stats.json"):
        run_mutmut.export_reports("mutmut", {}, ["sleeves"], None)

    stats_dir = run_mutmut.WORK_DIR / "mutants"
    stats_dir.mkdir(parents=True)
    (stats_dir / "mutmut-cicd-stats.json").write_text(
        '{"killed": 0, "survived": 0, "total": 0, "check_was_interrupted_by_user": false}'
    )
    with pytest.raises(SystemExit, match="zero mutants"):
        run_mutmut.export_reports("mutmut", {}, ["sleeves"], None)


def test_export_reports_fails_closed_on_nonzero_export_exit(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    import subprocess

    monkeypatch.setattr(run_mutmut, "WORK_DIR", tmp_path / "work")
    monkeypatch.setattr(run_mutmut, "OUT_DIR", tmp_path / "out")
    run_mutmut.WORK_DIR.mkdir(parents=True)

    def _fake_fail(
        *_args: object, **_kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=[], returncode=2, stdout="", stderr="boom"
        )

    monkeypatch.setattr(subprocess, "run", _fake_fail)
    with pytest.raises(SystemExit, match="export-cicd-stats failed"):
        run_mutmut.export_reports("mutmut", {}, ["sleeves"], None)
