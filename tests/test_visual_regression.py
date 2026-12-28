from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path("scripts").resolve()))
import visual_regression


def test_parse_args_defaults() -> None:
    args = visual_regression.parse_args([])
    assert args.url == "http://127.0.0.1:4173"
    assert args.baselines_dir == Path("tests/visual/baselines")
    assert args.update_baselines is False
    assert args.artifacts_dir is None


def test_baseline_filename_deterministic() -> None:
    assert (
        visual_regression.baseline_filename("contrast", "mobile")
        == "overview-contrast-mobile.png"
    )


def test_sha256_bytes_changes_on_diff() -> None:
    assert visual_regression.sha256_bytes(b"a") != visual_regression.sha256_bytes(b"b")
