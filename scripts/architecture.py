"""Early dependency checks. Extend as real adapters arrive."""

import ast
import re
import tomllib
from pathlib import Path

for p in Path("backend/maxfolio").rglob("*.py"):
    if "providers" in p.parts:
        continue
    for node in ast.walk(ast.parse(p.read_text())):
        modules = []
        if isinstance(node, ast.ImportFrom):
            modules = [node.module or ""]
        elif isinstance(node, ast.Import):
            modules = [n.name for n in node.names]
        if any(m.split(".")[0] in {"public_api_sdk", "alpaca"} for m in modules):
            raise SystemExit(f"Provider dependency outside adapter: {p}")
for p in Path("crates").glob("*/Cargo.toml"):
    deps = tomllib.loads(p.read_text()).get("dependencies", {})
    if set(deps) & {"sqlx", "reqwest", "pyo3", "tokio-postgres", "postgres"}:
        raise SystemExit(f"External dependency in financial crate: {p}")
for p in Path("frontend/src").rglob("*.ts*"):
    if "generated" not in p.parts and re.search(r"\bfetch\s*\(", p.read_text()):
        raise SystemExit(f"Use Orval instead of fetch: {p}")
