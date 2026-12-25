SHELL := /bin/bash
export PYTHONPATH := $(CURDIR)/backend
export PATH := $(CURDIR)/.venv/bin:$(PATH)
export LIBRARY_PATH := $(shell python3 -c 'import sys;print(sys.base_prefix)' 2>/dev/null)/lib:$(LIBRARY_PATH)
PY := backend tests migrations scripts
.PHONY: help bootstrap setup doctor start stop status verify verify-full verify-compose test test-integration test-python lint lint-python lint-rust lint-web typecheck typecheck-python typecheck-web governance-check privacy-check secrets-check roadmap roadmap-check roadmap-progress roadmap-next feature api-export api-generate api-check build web-build hooks db-migrate db-check native-build test-native bench-native smoke web-test public-release-check
help:
	@echo 'make bootstrap start | setup verify | smoke | roadmap-next | feature FEATURE=M01a | public-release-check'
bootstrap:
	python3 scripts/bootstrap.py
doctor:
	@for tool in python3 uv cargo rustc node pnpm docker git gitleaks; do command -v $$tool || echo "Missing $$tool"; done
setup:
	uv sync --locked --inexact
	pnpm --dir frontend install --frozen-lockfile
	$(MAKE) native-build
native-build:
	cd native && VIRTUAL_ENV=$(CURDIR)/.venv maturin develop --locked
	python -c 'import maxfolio_native; assert maxfolio_native.VERSION == "0.1.0"'
start: bootstrap
	docker compose up -d --build
stop:
	docker compose down
status:
	docker compose ps
smoke:
	docker compose exec -T api python -m maxfolio.runtime check 91169085-2ffd-4a68-83fd-3412e7cf6ff3
	curl -fsS http://127.0.0.1:8080/api/v1/checks/91169085-2ffd-4a68-83fd-3412e7cf6ff3
verify-compose:
	docker compose ps --format json | python3 scripts/verify_compose.py --check-ports
	curl -fsS http://127.0.0.1:8080/api/v1/status | python3 scripts/verify_compose.py --check-status
	@set -euo pipefail; \
	first=$$(mktemp); \
	second=$$(mktemp); \
	trap 'rm -f "$$first" "$$second"' EXIT; \
	$(MAKE) smoke; \
	curl -fsS http://127.0.0.1:8080/api/v1/checks/91169085-2ffd-4a68-83fd-3412e7cf6ff3 > "$$first"; \
	docker compose restart worker; \
	ready=0; \
	for i in $$(seq 1 30); do \
		if $(MAKE) smoke >/dev/null 2>&1; then \
			ready=1; \
			break; \
		fi; \
		sleep 3; \
	done; \
	test "$$ready" -eq 1; \
	curl -fsS http://127.0.0.1:8080/api/v1/checks/91169085-2ffd-4a68-83fd-3412e7cf6ff3 > "$$second"; \
	python3 scripts/verify_compose.py --check-receipts --first "$$first" --second "$$second" --expected-id 91169085-2ffd-4a68-83fd-3412e7cf6ff3
db-migrate:
	alembic upgrade head
db-check:
	sha256sum -c migrations/checksums.sha256
	python -m maxfolio.migration_guard --root $(CURDIR)
	alembic check
api-export:
	python scripts/openapi.py
api-generate: api-export
	pnpm --dir frontend generate
api-check:
	bash scripts/api-check.sh
lint-python:
	python3 scripts/architecture.py
	ruff check $(PY)
	ruff format --check $(PY)
lint-rust:
	cargo fmt --all --check
	cargo clippy --workspace --all-targets --locked -- -D warnings
lint-web:
	pnpm --dir frontend lint
lint: lint-python lint-rust lint-web
typecheck-python:
	basedpyright
typecheck-web:
	pnpm --dir frontend exec tsc --noEmit
typecheck: typecheck-python typecheck-web
web-test:
	pnpm --dir frontend test
test-native:
	cargo test --workspace --locked
bench-native:
	cargo test --workspace --locked --release
test-python:
	python -m pytest -q
test: test-native web-test test-python
test-integration:
	MAXFOLIO_INTEGRATION=1 MAXFOLIO_TEMPORAL_TEST=1 python -m pytest -q
web-build:
	pnpm --dir frontend build
build: native-build web-build
governance-check: public-release-check
	python3 scripts/architecture.py
	sha256sum -c migrations/checksums.sha256
verify: roadmap-check api-check lint typecheck test
	sha256sum -c migrations/checksums.sha256
verify-full: verify build db-check test-integration
roadmap:
	python3 scripts/roadmap.py generate
roadmap-check:
	python3 scripts/roadmap.py check
roadmap-next:
	python3 scripts/roadmap.py next
roadmap-progress:
	python3 scripts/roadmap.py progress
feature:
	python3 scripts/roadmap.py feature $(FEATURE)
privacy-check:
	python3 scripts/privacy.py
secrets-check:
	gitleaks git --redact .
public-release-check: privacy-check secrets-check roadmap-check
hooks:
	git config core.hooksPath .githooks
