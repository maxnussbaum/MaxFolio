"""Deterministic Playwright Chromium screenshot visual regression runner across all 4 themes."""

from __future__ import annotations

import argparse
import hashlib
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

THEMES: tuple[str, ...] = ("system", "light", "dark", "contrast")
VIEWPORTS: tuple[tuple[str, int, int], ...] = (
    ("desktop", 1280, 800),
    ("mobile", 390, 844),
)
DEFAULT_BASELINES_DIR = Path("tests/visual/baselines")


@dataclass(frozen=True)
class VisualArgs:
    url: str
    baselines_dir: Path
    update_baselines: bool
    artifacts_dir: Path | None


def parse_args(argv: Sequence[str] | None = None) -> VisualArgs:
    parser = argparse.ArgumentParser(
        description="Capture/compare 4-theme Playwright screenshots."
    )
    parser.add_argument("--url", default="http://127.0.0.1:4173")
    parser.add_argument("--baselines-dir", type=Path, default=DEFAULT_BASELINES_DIR)
    parser.add_argument("--update-baselines", action="store_true")
    parser.add_argument("--artifacts-dir", type=Path, default=None)
    ns = parser.parse_args(argv)
    return VisualArgs(
        url=ns.url,
        baselines_dir=ns.baselines_dir,
        update_baselines=bool(ns.update_baselines),
        artifacts_dir=ns.artifacts_dir,
    )


def baseline_filename(theme: str, viewport_name: str) -> str:
    return f"overview-{theme}-{viewport_name}.png"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_visual_regression(args: VisualArgs) -> None:
    from playwright.sync_api import (  # type: ignore[import-not-found]
        expect,
        sync_playwright,
    )

    args.baselines_dir.mkdir(parents=True, exist_ok=True)
    if args.artifacts_dir is not None:
        args.artifacts_dir.mkdir(parents=True, exist_ok=True)

    mismatches: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, timeout=30000)
        try:
            for viewport_name, width, height in VIEWPORTS:
                context = browser.new_context(
                    viewport={"width": width, "height": height},
                    color_scheme="light",
                    reduced_motion="reduce",
                )
                page = context.new_page()
                page.goto(args.url, wait_until="networkidle", timeout=30000)
                appearance = page.locator('select[aria-label="Appearance"]')
                app_root = page.locator(".app")
                for theme in THEMES:
                    appearance.select_option(theme)
                    expect(app_root).to_have_attribute("data-theme", theme)
                    name = baseline_filename(theme, viewport_name)
                    shot = page.screenshot(full_page=True)
                    baseline_path = args.baselines_dir / name
                    if args.update_baselines:
                        baseline_path.write_bytes(shot)
                        continue
                    if not baseline_path.is_file():
                        mismatches.append(f"missing baseline: {baseline_path}")
                        continue
                    expected = baseline_path.read_bytes()
                    if sha256_bytes(shot) != sha256_bytes(expected):
                        mismatches.append(f"mismatch: {name}")
                        if args.artifacts_dir is not None:
                            (args.artifacts_dir / name).write_bytes(shot)
                context.close()
        finally:
            browser.close()

    if mismatches:
        raise AssertionError(
            "Visual regression failures:\n  " + "\n  ".join(mismatches)
        )
    mode = "updated" if args.update_baselines else "verified"
    print(
        f"Visual regression baselines {mode} ({len(THEMES) * len(VIEWPORTS)} captures)"
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        run_visual_regression(args)
    except Exception as exc:
        print(f"ERROR: visual regression failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
