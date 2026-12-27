from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path("scripts").resolve()))
import browser_smoke


def test_validate_status_text_accepts_healthy_status() -> None:
    browser_smoke.validate_status_text("API ready · Database connected")


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "API error",
        "Service unavailable",
        "Worker offline",
        "Health check failed",
    ],
)
def test_validate_status_text_rejects_empty_or_error_tokens(text: str) -> None:
    with pytest.raises(ValueError):
        browser_smoke.validate_status_text(text)


def test_parse_args_defaults() -> None:
    args = browser_smoke.parse_args([])
    assert args.url == "http://127.0.0.1:8080"
    assert args.artifacts_dir is None


def test_parse_args_custom_url_and_artifacts(tmp_path: Path) -> None:
    args = browser_smoke.parse_args(
        ["--url", "http://127.0.0.1:9090", "--artifacts-dir", str(tmp_path)]
    )
    assert args.url == "http://127.0.0.1:9090"
    assert args.artifacts_dir == tmp_path


def test_write_failure_artifacts_writes_console_even_if_screenshot_fails(
    tmp_path: Path,
) -> None:
    def _boom(path: str, full_page: bool) -> None:
        raise RuntimeError(f"crashed before saving {path} (full_page={full_page})")

    browser_smoke.write_failure_artifacts(
        tmp_path,
        _boom,
        console_errors=["boom console"],
        page_errors=["boom page"],
    )
    console_txt = (tmp_path / "console.txt").read_text()
    assert "console_error: boom console" in console_txt
    assert "page_error: boom page" in console_txt
    assert "screenshot_error:" in console_txt
