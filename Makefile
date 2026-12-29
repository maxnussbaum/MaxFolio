SHELL := /bin/bash
export PYTHONPATH := $(CURDIR)/backend
export PATH := $(CURDIR)/.venv/bin:$(PATH)
export LIBRARY_PATH := $(shell python3 -c 'import sys;print(sys.base_prefix)' 2>/dev/null)/lib:$(LIBRARY_PATH)
PY := backend tests migrations scripts
.PHONY: help bootstrap setup doctor start stop status verify verify-fast verify-full verify-compose test test-integration test-python lint lint-python lint-rust lint-web typecheck typecheck-python typecheck-web governance-check privacy-check secrets-check roadmap roadmap-check roadmap-progress roadmap-next feature api-export api-generate api-check build web-build hooks db-migrate db-check native-build test-native bench-native smoke web-test public-release-check audit audit-rust audit-python audit-web coverage coverage-python coverage-rust coverage-web browser-smoke formal-check kani-check kani-check-fast mutate-check mutate-python fuzz-check
help:
	@echo 'make bootstrap start | setup verify-fast verify | audit coverage formal-check | smoke | roadmap-next | feature FEATURE=M01a | public-release-check'
bootstrap:
	python3 scripts/bootstrap.py
doctor:
	@for tool in python3 uv cargo rustc node pnpm docker git gitleaks; do command -v $$tool || echo "Missing (required) $$tool"; done
	@for tool in cargo-deny cargo-audit cargo-llvm-cov pip-audit quint cargo-kani cargo-mutants cargo-fuzz mutmut; do command -v $$tool || echo "Missing (optional/CI) $$tool"; done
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
BROWSER_SMOKE_PYTHON ?= python3
BROWSER_SMOKE_URL ?= http://127.0.0.1:8080
BROWSER_SMOKE_ARTIFACTS ?=
browser-smoke:
	$(BROWSER_SMOKE_PYTHON) scripts/browser_smoke.py --url "$(BROWSER_SMOKE_URL)" $(if $(BROWSER_SMOKE_ARTIFACTS),--artifacts-dir "$(BROWSER_SMOKE_ARTIFACTS)")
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
audit-rust:
	@if command -v cargo-deny >/dev/null 2>&1 && command -v cargo-audit >/dev/null 2>&1; then \
		cargo deny check && cargo audit; \
	elif [ "$${CI_REQUIRE_TOOLS:-0}" = "1" ]; then \
		echo "ERROR: cargo-deny and cargo-audit are required when CI_REQUIRE_TOOLS=1" >&2; exit 1; \
	else \
		echo "SKIP audit-rust: install cargo-deny and cargo-audit"; \
	fi
audit-python:
	@if command -v pip-audit >/dev/null 2>&1; then \
		set -euo pipefail; \
		tmp=$$(mktemp); trap 'rm -f "$$tmp"' EXIT; \
		uv export --frozen --no-dev --no-emit-project --format requirements-txt -o "$$tmp"; \
		pip-audit --strict -r "$$tmp"; \
	elif [ "$${CI_REQUIRE_TOOLS:-0}" = "1" ]; then \
		echo "ERROR: pip-audit is required when CI_REQUIRE_TOOLS=1" >&2; exit 1; \
	else \
		echo "SKIP audit-python: install pip-audit"; \
	fi
audit-web:
	pnpm --dir frontend audit --audit-level high
audit: audit-rust audit-python audit-web
coverage-python:
	mkdir -p .cache/reports
	python -m pytest --cov=backend/maxfolio --cov-branch --cov-report=json:.cache/reports/coverage-python.json -q
	python3 scripts/check_coverage.py --python-json .cache/reports/coverage-python.json $(if $(COVERAGE_MARKDOWN),--write-markdown "$(COVERAGE_MARKDOWN)")
coverage-rust:
	@if command -v cargo-llvm-cov >/dev/null 2>&1; then \
		mkdir -p .cache/reports; \
		cargo llvm-cov --workspace --exclude maxfolio-native --locked --json --output-path .cache/reports/coverage-rust.json; \
		python3 scripts/check_coverage.py --rust-json .cache/reports/coverage-rust.json $(if $(COVERAGE_MARKDOWN),--write-markdown "$(COVERAGE_MARKDOWN)"); \
	elif [ "$${CI_REQUIRE_TOOLS:-0}" = "1" ]; then \
		echo "ERROR: cargo-llvm-cov is required when CI_REQUIRE_TOOLS=1" >&2; exit 1; \
	else \
		echo "SKIP coverage-rust: install cargo-llvm-cov"; \
	fi
coverage-web:
	mkdir -p .cache/reports/web
	pnpm --dir frontend exec vitest run --coverage
	python3 scripts/check_coverage.py --web-json .cache/reports/web/coverage-summary.json $(if $(COVERAGE_MARKDOWN),--write-markdown "$(COVERAGE_MARKDOWN)")
coverage: coverage-python coverage-rust coverage-web
QUINT_BACKEND ?= typescript
formal-check:
	@if command -v quint >/dev/null 2>&1; then \
		set -euo pipefail; \
		for spec in formal/*.qnt; do \
			echo "Checking $$spec"; \
			quint typecheck "$$spec"; \
			inv=""; \
			if grep -qE '^[[:space:]]*val[[:space:]]+Safety[[:space:]]*=' "$$spec"; then \
				inv="Safety"; \
			elif grep -qE '^[[:space:]]*val[[:space:]]+safety[[:space:]]*=' "$$spec"; then \
				inv="safety"; \
			fi; \
			if [ -n "$$inv" ]; then \
				quint run "$$spec" --backend=$(QUINT_BACKEND) --invariant="$$inv" --max-steps=20 --max-samples=200; \
			else \
				echo "ERROR: no Safety/safety invariant found in $$spec" >&2; exit 1; \
			fi; \
		done; \
	elif [ "$${CI_REQUIRE_TOOLS:-0}" = "1" ]; then \
		echo "ERROR: quint is required when CI_REQUIRE_TOOLS=1" >&2; exit 1; \
	else \
		echo "SKIP formal-check: install @informalsystems/quint"; \
	fi
kani-check-fast:
	@if grep -rn 'kani::proof' crates/ >/dev/null 2>&1; then \
		if command -v cargo-kani >/dev/null 2>&1; then \
			cargo kani --workspace --output-format terse -j \
				--harness prove_entry_side_opposite_involution \
				--harness prove_fixed_decimal_invalid_scale_rejected \
				--harness prove_fixed_decimal_zero_not_negative \
				--harness prove_currency_code_rejects_non_uppercase_byte \
				--harness prove_currency_code_accepts_uppercase_triples \
				--harness prove_insufficient_lines_rejected \
				--harness prove_replay_policy_rejects_invalid_scales \
				--harness prove_fx_same_currency_rejected \
				--harness prove_fx_non_positive_rate_rejected \
				--harness prove_fx_positive_rate_accepted \
				--harness prove_kernel_held_lot_sale_rejected \
				--harness prove_kernel_non_positive_amount_rejected \
				--harness prove_kernel_reservation_guard_no_over_reservation \
				--harness prove_kernel_borrowing_guard_fail_closed \
				--harness prove_kernel_balanced_pair_net_zero \
				--harness prove_kernel_unbalanced_pair_nonzero \
				--harness prove_kernel_tolerance_symmetry_and_fail_closed \
				--harness prove_kernel_protected_shortfall_nonneg \
				--harness prove_kernel_freshness_monotonic_and_fail_closed \
				--harness prove_discrepancy_severity_blocks_matrix_fail_closed; \
		elif [ "$${CI_REQUIRE_TOOLS:-0}" = "1" ]; then \
			echo "ERROR: cargo-kani is required when CI_REQUIRE_TOOLS=1 and harnesses exist" >&2; exit 1; \
		else \
			echo "SKIP kani-check-fast: install kani-verifier"; \
		fi; \
	else \
		echo "SKIP kani-check-fast: no #[kani::proof] harnesses found in crates/"; \
	fi
kani-check:
	@if grep -rn 'kani::proof' crates/ >/dev/null 2>&1; then \
		if command -v cargo-kani >/dev/null 2>&1; then \
			cargo kani --workspace --output-format terse -j; \
		elif [ "$${CI_REQUIRE_TOOLS:-0}" = "1" ]; then \
			echo "ERROR: cargo-kani is required when CI_REQUIRE_TOOLS=1 and harnesses exist" >&2; exit 1; \
		else \
			echo "SKIP kani-check: install kani-verifier"; \
		fi; \
	else \
		echo "SKIP kani-check: no #[kani::proof] harnesses found in crates/"; \
	fi
mutate-check:
	@if command -v cargo-mutants >/dev/null 2>&1; then \
		set +e; \
		set -- --workspace --config .cargo/mutants.toml --output mutants.out --timeout 120 --jobs 2; \
		if [ -n "$${MUTANTS_SHARD:-}" ]; then \
			set -- "$$@" --shard "$${MUTANTS_SHARD}"; \
		fi; \
		cargo mutants "$$@"; \
		rc=$$?; \
		set -e; \
		if [ "$$rc" -eq 2 ] && [ "$${MUTANTS_ADVISORY:-0}" = "1" ]; then \
			echo "WARN mutate-check: survived mutants recorded in mutants.out/ (advisory)"; \
			exit 0; \
		fi; \
		exit "$$rc"; \
	elif [ "$${CI_REQUIRE_TOOLS:-0}" = "1" ]; then \
		echo "ERROR: cargo-mutants is required when CI_REQUIRE_TOOLS=1" >&2; exit 1; \
	else \
		echo "SKIP mutate-check: install cargo-mutants"; \
	fi
mutate-python:
	env -u PYTHONPATH python scripts/run_mutmut.py
FUZZ_DIR ?= $(CURDIR)/crates/domain/fuzz
FUZZ_MAX_TOTAL_TIME ?= 60
FUZZ_JOBS ?= 1
FUZZ_TOOLCHAIN ?=
FUZZ_TARGET ?=
fuzz-check:
	@if command -v cargo-fuzz >/dev/null 2>&1; then \
		set -euo pipefail; \
		tc=""; \
		if [ -n "$(FUZZ_TOOLCHAIN)" ]; then tc="+$(FUZZ_TOOLCHAIN)"; fi; \
		if [ -n "$(FUZZ_TARGET)" ]; then \
			targets="$(FUZZ_TARGET)"; \
		else \
			targets="parse_rule_pack compile_strategy_dsl"; \
		fi; \
		jobs_arg=""; \
		if [ "$(FUZZ_JOBS)" -gt 1 ]; then jobs_arg="-jobs=$(FUZZ_JOBS)"; fi; \
		for t in $$targets; do \
			echo "Fuzzing $$t (max_total_time=$(FUZZ_MAX_TOTAL_TIME)s, jobs=$(FUZZ_JOBS))"; \
			cargo $$tc fuzz run --fuzz-dir "$(FUZZ_DIR)" "$$t" -- -max_total_time=$(FUZZ_MAX_TOTAL_TIME) $$jobs_arg; \
		done; \
	elif [ "$${CI_REQUIRE_TOOLS:-0}" = "1" ]; then \
		echo "ERROR: cargo-fuzz is required when CI_REQUIRE_TOOLS=1" >&2; exit 1; \
	else \
		echo "SKIP fuzz-check: install cargo-fuzz and a nightly Rust toolchain"; \
	fi
web-build:
	pnpm --dir frontend build
build: native-build web-build
governance-check: public-release-check
	python3 scripts/architecture.py
	sha256sum -c migrations/checksums.sha256
verify-fast: roadmap-check lint typecheck test
verify: roadmap-check api-check lint typecheck test
	sha256sum -c migrations/checksums.sha256
verify-full: verify build audit formal-check db-check test-integration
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
