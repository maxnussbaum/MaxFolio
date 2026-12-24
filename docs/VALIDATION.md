# 0.1.0 verification record

The local Linux build passed make verify build, including Rust format, Clippy, one Rust unit test, native extension import, Ruff, basedpyright, schema and generated client checks, TypeScript, frontend lint, one UI test, production SPA build and roadmap validation. The default Python suite passed ten tests and skipped two service-dependent tests.

A separate run using PostgreSQL 17.5 and a Temporal development server passed all twelve Python tests, including duplicate handling and workflow receipt readback. Migration upgrade, downgrade to base, reapplication and schema comparison passed on a disposable database.

Compose configuration parsed with a test password. The Docker daemon was unavailable. Image builds, container startup, platform compatibility on the target machines, browser smoke checks and GitHub-hosted workflows remain unverified. Start with M00c. This evidence covers development behavior only. There are no financial models, brokerage calls or real funds in this release.

## M00c Compose verification

Prior `Main CI & Release Gate` run `51680946939` (`https://github.com/maxnussbaum/MaxFolio/actions/runs/51680946939`) passed both `Compose Smoke (ubuntu-24.04)` (AMD64) and `Compose Smoke (ubuntu-24.04-arm)` (ARM64).

This change adds `scripts/verify_compose.py`, `tests/test_compose_verify.py`, `make verify-compose`, full-stack loopback-only port verification, and a Playwright/Chromium headless UI smoke check in `.github/workflows/main.yml`.

The local Docker daemon was unavailable in the development workspace during this update, so live multi-arch verification of the upgraded check runs in GitHub Actions `Main CI & Release Gate`.
