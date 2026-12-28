# Maxfolio

**A self-hosted workspace for portfolio management, investment research and financial planning.**

0.1.0 · Development foundation · Single owner · Local use only

This release provides the local development foundation with `execution: "disabled"`. The SPA has theme controls, API status, an active `Operations` panel (`M23c`), and 11 intentionally disabled planned sections. Persistence spans migrations `0001`–`0013` (verification receipts, observations, outcomes/outbox, execution leases, scheduling, sleeves/decisions, ledger, projections, virtual ownership, reconciliation, degraded service, execution-mode isolation, and health/incidents). There is no live brokerage connection, trade submission, bank transfer, broker login, authentication, backup, or active analytics collection. Never load real financial records into this version.

## Start locally

Use a POSIX shell with Python 3.12, GNU Make, curl, Docker Engine and Docker Compose v2. On Windows use WSL2. From the directory containing this README run

```sh
make start
make status
make smoke
make verify-compose
```

Open [Maxfolio](http://127.0.0.1:8080). Allow initial image builds, migrations and Temporal namespace creation to complete before the smoke test. The smoke test requests a fixed UUID and looks it up through the API. Repeat it to reuse the same receipt. In another terminal, use `docker compose logs --tail=50 worker temporal` if the worker is waiting. Use `make stop` to retain volumes. Bootstrap creates a local random database password in an ignored .env and preserves it on subsequent runs.

This development stack binds the web port to loopback and uses a shared development database role. Do not expose it to a network, reverse proxy or tunnel. Remote access waits for authentication and credential isolation. See [operations](docs/OPERATIONS.md).

## Work on the project

Install Rust with rustup, Python 3.12 with development headers, uv 0.13.15, Node 24, pnpm 11.25.0 and a native toolchain. The repository pins Rust 1.90.0. Run the following from the root.

```sh
make doctor
make setup
make verify build
make roadmap-progress
make roadmap-next
make feature FEATURE=M01a
```

Use these commands after setup for native development in two terminals.

```sh
PYTHONPATH=backend .venv/bin/uvicorn maxfolio.api:app --host 127.0.0.1
pnpm --dir frontend dev
```

Native status checks need no external services. Database and workflow tests require separate local services as described in [Testing](docs/TESTING.md). No SDK login or package publication is required.

## Before pushing

Initialize the repository yourself. Read [SECURITY.md](SECURITY.md), enable GitHub secret scanning and push protection where available, install Gitleaks 8.28 and run `make hooks`. Inspect every staged path, previous commit and generated file before a public push. After the first local commit run `make public-release-check`. The hook configuration is local to each clone. Branch protections and GitHub settings are owner actions. Keep strategies, identity details and actual account data outside this checkout. Never include the private companion in a public repository.

## Where to start

- [Agent entry point](AGENTS.md) and [project context](PROJECT_CONTEXT.md)
- [Product vision](docs/VISION.md), [delivery plan](ROADMAP.md), [decision register](REQUIREMENTS.md) and [feature index](FEATURES.md)
- [Architecture](docs/ARCHITECTURE.md), [decisions](docs/DECISIONS.md), [data model](docs/DATA_MODEL.md) and [investment policy](docs/INVESTMENT_POLICY.md)
- [Engineering checks](docs/TESTING.md), [operations](docs/OPERATIONS.md), [verification record](docs/VALIDATION.md) and [agent prompts](docs/PROMPTS.md)
- [Contributing](CONTRIBUTING.md), [disclaimer](DISCLAIMER.md) and [security](SECURITY.md)

## Terms

Source available under [PolyForm Noncommercial 1.0.0](LICENSE). Retain [NOTICE](NOTICE). Qualifying noncommercial changes and redistribution are permitted under the license. Commercial permissions outside its grant require separate authorization from the rights holder. No warranty. Third-party software retains its own terms.
