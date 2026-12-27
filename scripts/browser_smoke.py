"""Headless Playwright Chromium smoke check for the MaxFolio shell."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

_ERROR_TOKENS: tuple[str, ...] = ("error", "unavailable", "offline", "failed")


@dataclass(frozen=True)
class SmokeArgs:
    url: str
    artifacts_dir: Path | None


def validate_status_text(text: str) -> None:
    """Validate that [role=status] text is non-empty and free of error tokens."""
    stripped = text.strip()
    if not stripped:
        raise ValueError("Expected [role=status] to be populated")
    lowered = stripped.lower()
    if any(tok in lowered for tok in _ERROR_TOKENS):
        raise ValueError(f"Unexpected error in [role=status]: {stripped!r}")


def parse_args(argv: Sequence[str] | None = None) -> SmokeArgs:
    parser = argparse.ArgumentParser(description="Run Playwright UI smoke check.")
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--artifacts-dir", type=Path, default=None)
    ns = parser.parse_args(argv)
    return SmokeArgs(url=ns.url, artifacts_dir=ns.artifacts_dir)


def write_failure_artifacts(
    artifacts_dir: Path,
    screenshot_fn: Callable[[str, bool], object],
    *,
    console_errors: Sequence[str],
    page_errors: Sequence[str],
) -> None:
    """Write console/page errors and a best-effort screenshot without masking failures."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    log_lines = [f"console_error: {e}" for e in console_errors] + [
        f"page_error: {e}" for e in page_errors
    ]
    try:
        screenshot_fn(str(artifacts_dir / "failure.png"), True)
    except Exception as exc:
        log_lines.append(f"screenshot_error: {exc}")
    (artifacts_dir / "console.txt").write_text("\n".join(log_lines) + "\n")


def run_browser_smoke(url: str, artifacts_dir: Path | None) -> None:
    """Launch headless Chromium and verify shell rendering, status, and theme persistence."""
    from playwright.sync_api import (  # type: ignore[import-not-found]
        expect,
        sync_playwright,
    )

    console_errors: list[str] = []
    page_errors: list[str] = []

    if artifacts_dir is not None:
        artifacts_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, timeout=30000)
        context = browser.new_context()
        page = context.new_page()
        page.on(
            "console",
            lambda msg: (
                console_errors.append(msg.text) if msg.type == "error" else None
            ),
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        try:
            page.goto(url, wait_until="networkidle", timeout=30000)

            heading = page.get_by_role(
                "heading", name="Workspace ready for development"
            )
            expect(heading).to_be_visible()

            footer = page.locator("footer")
            expect(footer).to_contain_text("Trading disabled")

            status = page.locator('[role="status"]')
            expect(status).to_be_visible()
            validate_status_text(status.inner_text())

            appearance = page.locator('select[aria-label="Appearance"]')
            appearance.select_option("dark")

            app_root = page.locator(".app")
            expect(app_root).to_have_attribute("data-theme", "dark")
            stored = page.evaluate('() => window.localStorage.getItem("theme")')
            if stored != "dark":
                raise AssertionError(
                    f"Expected localStorage theme='dark', got {stored!r}"
                )

            page.reload(wait_until="networkidle")
            expect(page.locator(".app")).to_have_attribute("data-theme", "dark")

            if console_errors:
                raise AssertionError(f"Console errors detected: {console_errors}")
            if page_errors:
                raise AssertionError(f"Uncaught page errors detected: {page_errors}")
        except Exception:
            if artifacts_dir is not None:
                write_failure_artifacts(
                    artifacts_dir,
                    lambda path, full_page: page.screenshot(
                        path=path, full_page=full_page
                    ),
                    console_errors=console_errors,
                    page_errors=page_errors,
                )
            raise
        finally:
            browser.close()

    print("Playwright headless smoke test passed")


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        run_browser_smoke(args.url, args.artifacts_dir)
    except Exception as exc:
        print(f"ERROR: browser smoke failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
