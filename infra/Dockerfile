# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /uvx /usr/local/bin/
COPY --from=rust:1.90-bookworm /usr/local/cargo /usr/local/cargo
COPY --from=rust:1.90-bookworm /usr/local/rustup /usr/local/rustup
ENV RUSTUP_HOME=/usr/local/rustup CARGO_HOME=/usr/local/cargo PATH="/usr/local/cargo/bin:$PATH" UV_LINK_MODE=copy
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev
COPY Cargo.* ./
COPY crates crates
COPY native native
RUN --mount=type=cache,target=/usr/local/cargo/registry --mount=type=cache,target=/app/target uvx --from maturin==1.17.0 maturin build -m native/Cargo.toml --locked --release -o /wheels -i /usr/local/bin/python && uv pip install --no-deps /wheels/*.whl
FROM python:3.12-slim-bookworm
WORKDIR /app
COPY --from=build /app/.venv .venv
COPY backend backend
COPY alembic.ini .
COPY migrations migrations
ENV PYTHONPATH=/app/backend PYTHONDONTWRITEBYTECODE=1 PATH="/app/.venv/bin:$PATH"
USER 10001
CMD ["uvicorn","maxfolio.api:app","--host","0.0.0.0"]
