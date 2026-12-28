"""Headless Playwright Chromium smoke check for the MaxFolio shell."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

_ERROR_TOKENS: tuple[str, ...] = ("error", "unavailable", "offline", "failed")
_THEMES: tuple[str, ...] = ("system", "light", "dark", "contrast")
_REPO_ROOT = Path(__file__).resolve().parent.parent
_AXE_SCRIPT_PATH = _REPO_ROOT / "frontend/node_modules/axe-core/axe.min.js"


@dataclass(frozen=True)
class SmokeArgs:
    url: str
    artifacts_dir: Path | None
    allow_offline_status: bool = False
    require_axe: bool = False


def validate_status_text(text: str, *, allow_offline: bool = False) -> None:
    """Validate that [role=status] text is non-empty and free of error tokens."""
    stripped = text.strip()
    if not stripped:
        raise ValueError("Expected [role=status] to be populated")
    lowered = stripped.lower()
    tokens = tuple(t for t in _ERROR_TOKENS if not (allow_offline and t == "offline"))
    if any(tok in lowered for tok in tokens):
        raise ValueError(f"Unexpected error in [role=status]: {stripped!r}")


def parse_args(argv: Sequence[str] | None = None) -> SmokeArgs:
    parser = argparse.ArgumentParser(description="Run Playwright UI smoke check.")
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--artifacts-dir", type=Path, default=None)
    parser.add_argument(
        "--allow-offline-status",
        action="store_true",
        help="Allow 'offline' in [role=status] when previewing static frontend build without backend.",
    )
    parser.add_argument(
        "--require-axe",
        action="store_true",
        help="Fail closed if local frontend axe-core bundle is missing.",
    )
    ns = parser.parse_args(argv)
    return SmokeArgs(
        url=ns.url,
        artifacts_dir=ns.artifacts_dir,
        allow_offline_status=bool(ns.allow_offline_status),
        require_axe=bool(ns.require_axe),
    )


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


def _run_axe_contrast_check(
    page: object, label: str, *, require_axe: bool = False
) -> None:
    """Inject local axe-core bundle if present and fail on WCAG 2.2 AA violations."""
    if not _AXE_SCRIPT_PATH.is_file():
        if require_axe:
            raise FileNotFoundError(
                f"axe-core bundle missing at {_AXE_SCRIPT_PATH} (pass without --require-axe only when frontend/node_modules is unavailable)"
            )
        print(
            f"SKIP axe-core ({label}): {_AXE_SCRIPT_PATH} not found",
            file=sys.stderr,
        )
        return
    script = _AXE_SCRIPT_PATH.read_text(encoding="utf-8")
    page.evaluate(script)  # type: ignore[attr-defined]
    violations = page.evaluate(  # type: ignore[attr-defined]
        """async () => {
            const res = await window.axe.run(document, {
              runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag22aa'] }
            });
            return res.violations.map(v => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.length }));
        }"""
    )
    if violations:
        raise AssertionError(f"axe-core violations ({label}): {violations}")


def run_browser_smoke(
    url: str,
    artifacts_dir: Path | None,
    *,
    allow_offline_status: bool = False,
    require_axe: bool = False,
) -> None:
    """Launch headless Chromium and verify shell rendering, keyboard, themes, privacy, and mobile layout."""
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
        context = browser.new_context(viewport={"width": 1280, "height": 800})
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

            status = page.locator('footer [role="status"]')
            expect(status).to_be_visible()
            validate_status_text(
                status.inner_text(), allow_offline=allow_offline_status
            )

            # Keyboard check: Tab focuses skip link first, Ctrl+K opens palette, Escape closes it
            page.keyboard.press("Tab")
            focused_text = page.evaluate(
                "() => document.activeElement?.textContent?.trim() || ''"
            )
            if "Skip to main content" not in focused_text:
                raise AssertionError(
                    f"Expected first Tab stop to be skip link, got {focused_text!r}"
                )
            page.keyboard.press("Control+k")
            expect(page.get_by_role("dialog")).to_be_visible()
            page.keyboard.press("Escape")
            expect(page.get_by_role("dialog")).to_have_count(0)

            # Theme switching across all 4 themes + real Chromium axe-core check
            appearance = page.locator('select[aria-label="Appearance"]')
            app_root = page.locator(".app")
            for theme in _THEMES:
                appearance.select_option(theme)
                expect(app_root).to_have_attribute("data-theme", theme)
                if theme in ("light", "dark", "contrast"):
                    _run_axe_contrast_check(
                        page, f"theme={theme}", require_axe=require_axe
                    )

            # Verify dark theme persists across reload
            appearance.select_option("dark")
            expect(app_root).to_have_attribute("data-theme", "dark")
            stored = page.evaluate('() => window.localStorage.getItem("theme")')
            if stored != "dark":
                raise AssertionError(
                    f"Expected localStorage theme='dark', got {stored!r}"
                )
            page.reload(wait_until="networkidle")
            expect(page.locator(".app")).to_have_attribute("data-theme", "dark")

            # Privacy masking hides synthetic dollar figure from DOM text
            expect(page.get_by_text("$100,380.75")).to_be_visible()
            page.get_by_role("switch", name="Privacy mask").click()
            expect(page.locator(".app")).to_have_attribute("data-privacy", "masked")
            expect(page.get_by_text("$100,380.75")).to_have_count(0)

            # Mobile viewport check (no horizontal overflow + card table data-label attributes)
            page.set_viewport_size({"width": 390, "height": 844})
            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth > window.innerWidth + 1"
            )
            if overflow:
                raise AssertionError("Horizontal overflow detected at 390px viewport")
            card_labels = page.locator(
                'table[data-responsive="cards"] td[data-label]'
            ).count()
            if card_labels == 0:
                raise AssertionError(
                    "Expected responsive card table cells with data-label"
                )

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
        run_browser_smoke(
            args.url,
            args.artifacts_dir,
            allow_offline_status=args.allow_offline_status,
            require_axe=args.require_axe,
        )
    except Exception as exc:
        print(f"ERROR: browser smoke failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
