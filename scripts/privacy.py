"""Check tracked names including forced additions, archives and staged content."""

import argparse
import re
import subprocess
import tomllib
from pathlib import Path

DENY = re.compile(
    r"(^|/)(\.env[^/]*|.*\.local\..*|.*strategy.*\.(toml|yaml|yml|json)|.*\.(private|secret)\..*|strategies|private|secrets?|credentials[^/]*|real-data|exports|backups|research-results|statements|artifacts|\.venv|node_modules|target|dist)(/|$)|\.(csv|parquet|pem|key|p12|pfx|ofx|qfx|pdf|db|dump|sql|sqlite\d*|log|zip|xlsx|tar|gz)$",
    re.I,
)
CONTENT = re.compile(
    rb"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|(?:api[_-]?secret|access[_-]?token|password)\s*[:=]\s*[\"']?[A-Za-z0-9_+/.-]{15,}|\b(?:ghp_|github_pat_)[A-Za-z0-9_]{20,}",
    re.I,
)


def paths(tree: bool) -> list[str]:
    if tree:
        return [
            p.as_posix()
            for p in Path(".").rglob("*")
            if p.is_file()
            and not any(
                i
                in {
                    ".git",
                    ".venv",
                    "__pycache__",
                    "target",
                    "node_modules",
                    "dist",
                    ".ruff_cache",
                    ".pytest_cache",
                }
                for i in p.parts
            )
        ]
    return (
        subprocess.check_output(["git", "ls-files", "-z"])
        .decode()
        .strip("\0")
        .split("\0")
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tree", action="store_true")
    args = parser.parse_args()
    for name in paths(args.tree):
        p = Path(name)
        if DENY.search(name) or p.is_symlink():
            raise SystemExit("Prohibited private path or link: " + name)
        data = (
            p.read_bytes()
            if args.tree
            else subprocess.check_output(["git", "show", ":" + name])
        )
        if CONTENT.search(data):
            raise SystemExit("Possible secret in " + name)
        if name.endswith("package.json") and b'"private":true' not in data.replace(
            b" ", b""
        ):
            raise SystemExit("Public package " + name)
        if name.endswith("Cargo.toml"):
            manifest = tomllib.loads(data.decode())
            if name == "Cargo.toml":
                if manifest["workspace"]["package"].get("publish") is not False:
                    raise SystemExit("Public Rust workspace")
            elif manifest["package"].get("publish") not in (False, {"workspace": True}):
                raise SystemExit("Review publication " + name)
        if name.endswith("pyproject.toml") and b"Private :: Do Not Upload" not in data:
            raise SystemExit("Missing private classifier " + name)


if __name__ == "__main__":
    main()
