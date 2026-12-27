from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path("scripts").resolve()))
import check_coverage


def _write_config(tmp_path: Path) -> Path:
    cfg = tmp_path / "coverage_targets.toml"
    cfg.write_text(
        """
schema_version = 1

[python]
target_lines = 90.0
target_branches = 85.0
enforced_floor_lines = 75.0
enforced_floor_branches = 60.0

[rust]
target_lines = 98.0
target_branches = 95.0
enforced_floor_lines = 80.0
enforced_floor_branches = 0.0

[web]
target_lines = 85.0
target_branches = 80.0
enforced_floor_lines = 70.0
enforced_floor_branches = 50.0
"""
    )
    return cfg


def test_python_coverage_passes_above_floor(tmp_path: Path) -> None:
    cfg = _write_config(tmp_path)
    py_report = tmp_path / "py.json"
    py_report.write_text(
        json.dumps(
            {
                "totals": {
                    "covered_lines": 80,
                    "num_statements": 100,
                    "covered_branches": 14,
                    "num_branches": 20,
                }
            }
        )
    )
    results = check_coverage.evaluate_reports(cfg, python_json=py_report)
    assert len(results) == 1
    assert results[0].passed
    assert results[0].lines_pct == pytest.approx(80.0)
    assert results[0].branches_pct == pytest.approx(70.0)


def test_python_coverage_fails_below_line_floor(tmp_path: Path) -> None:
    cfg = _write_config(tmp_path)
    py_report = tmp_path / "py.json"
    py_report.write_text(
        json.dumps(
            {
                "totals": {
                    "covered_lines": 50,
                    "num_statements": 100,
                    "covered_branches": 16,
                    "num_branches": 20,
                }
            }
        )
    )
    results = check_coverage.evaluate_reports(cfg, python_json=py_report)
    assert not results[0].passed
    assert "lines" in results[0].reason.lower()


def test_python_coverage_fails_below_branch_floor(tmp_path: Path) -> None:
    cfg = _write_config(tmp_path)
    py_report = tmp_path / "py.json"
    py_report.write_text(
        json.dumps(
            {
                "totals": {
                    "covered_lines": 90,
                    "num_statements": 100,
                    "covered_branches": 8,
                    "num_branches": 20,
                }
            }
        )
    )
    results = check_coverage.evaluate_reports(cfg, python_json=py_report)
    assert not results[0].passed
    assert "branch" in results[0].reason.lower()


def test_rust_coverage_parses_llvm_cov_json(tmp_path: Path) -> None:
    cfg = _write_config(tmp_path)
    rs_report = tmp_path / "rs.json"
    rs_report.write_text(
        json.dumps(
            {
                "data": [
                    {
                        "totals": {
                            "lines": {"covered": 85, "count": 100, "percent": 85.0},
                            "branches": {"covered": 0, "count": 0, "percent": 0.0},
                        }
                    }
                ]
            }
        )
    )
    results = check_coverage.evaluate_reports(cfg, rust_json=rs_report)
    assert len(results) == 1
    assert results[0].passed
    assert results[0].lines_pct == pytest.approx(85.0)


def test_web_coverage_parses_vitest_summary_json(tmp_path: Path) -> None:
    cfg = _write_config(tmp_path)
    web_report = tmp_path / "web.json"
    web_report.write_text(
        json.dumps(
            {
                "total": {
                    "lines": {"total": 100, "covered": 78, "pct": 78.0},
                    "branches": {"total": 20, "covered": 12, "pct": 60.0},
                }
            }
        )
    )
    results = check_coverage.evaluate_reports(cfg, web_json=web_report)
    assert len(results) == 1
    assert results[0].passed
    assert results[0].lines_pct == pytest.approx(78.0)
    assert results[0].branches_pct == pytest.approx(60.0)


def test_render_markdown_includes_area_and_status(tmp_path: Path) -> None:
    cfg = _write_config(tmp_path)
    py_report = tmp_path / "py.json"
    py_report.write_text(
        json.dumps(
            {
                "totals": {
                    "covered_lines": 82,
                    "num_statements": 100,
                    "covered_branches": 14,
                    "num_branches": 20,
                }
            }
        )
    )
    results = check_coverage.evaluate_reports(cfg, python_json=py_report)
    md = check_coverage.render_markdown(results)
    assert "python" in md
    assert "82.0%" in md
    assert "PASS" in md


def test_cli_exits_nonzero_when_no_reports_supplied(tmp_path: Path) -> None:
    cfg = _write_config(tmp_path)
    assert check_coverage.main(["--config", str(cfg)]) != 0


def test_empty_python_report_fails_closed(tmp_path: Path) -> None:
    cfg = _write_config(tmp_path)
    py_report = tmp_path / "py_empty.json"
    py_report.write_text(
        json.dumps(
            {
                "totals": {
                    "covered_lines": 0,
                    "num_statements": 0,
                    "covered_branches": 0,
                    "num_branches": 0,
                }
            }
        )
    )
    with pytest.raises(ValueError, match="no measured"):
        check_coverage.evaluate_reports(cfg, python_json=py_report)


def test_empty_rust_report_fails_closed(tmp_path: Path) -> None:
    cfg = _write_config(tmp_path)
    rs_report = tmp_path / "rs_empty.json"
    rs_report.write_text(
        json.dumps(
            {
                "data": [
                    {
                        "totals": {
                            "lines": {"covered": 0, "count": 0, "percent": 0.0},
                            "branches": {"covered": 0, "count": 0, "percent": 0.0},
                        }
                    }
                ]
            }
        )
    )
    with pytest.raises(ValueError, match="no measured"):
        check_coverage.evaluate_reports(cfg, rust_json=rs_report)


def test_rust_coverage_aggregates_all_data_entries_and_handles_missing_branches(
    tmp_path: Path,
) -> None:
    cfg = _write_config(tmp_path)
    rs_report = tmp_path / "rs_multi.json"
    rs_report.write_text(
        json.dumps(
            {
                "data": [
                    {
                        "totals": {
                            "lines": {"covered": 90, "count": 100, "percent": 90.0},
                        }
                    },
                    {
                        "totals": {
                            "lines": {"covered": 10, "count": 100, "percent": 10.0},
                        }
                    },
                ]
            }
        )
    )
    results = check_coverage.evaluate_reports(cfg, rust_json=rs_report)
    assert len(results) == 1
    assert results[0].lines_pct == pytest.approx(50.0)
    assert results[0].branches_pct == pytest.approx(0.0)
    assert not results[0].passed
