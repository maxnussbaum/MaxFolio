"""Fail-closed integrity checks for Alembic migration history (M02a)."""

import argparse
import hashlib
import re
import sys
from pathlib import Path
from typing import Final

from alembic.config import Config
from alembic.script import ScriptDirectory

MIGRATION_LOCK_ID: Final[int] = 589307
_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{64}$")
_CHECKSUMS_REL: Final[Path] = Path("migrations") / "checksums.sha256"
_VERSIONS_REL: Final[Path] = Path("migrations") / "versions"


class MigrationIntegrityError(RuntimeError):
    """Raised when migration checksums or revision topology fail validation."""


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_checksums(checksums_path: Path) -> dict[str, str]:
    """Parse a sha256sum-formatted manifest and fail closed on invalid entries."""
    if not checksums_path.is_file():
        raise MigrationIntegrityError(f"missing checksums manifest: {checksums_path}")

    entries: dict[str, str] = {}
    for line_no, raw_line in enumerate(
        checksums_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line:
            continue
        parts = raw_line.split("  ", maxsplit=1)
        if len(parts) != 2:
            raise MigrationIntegrityError(
                f"malformed checksum entry at line {line_no}: {raw_line!r}"
            )
        digest, rel_path = parts
        if not _SHA256_RE.fullmatch(digest):
            raise MigrationIntegrityError(
                f"invalid sha256 digest at line {line_no}: {digest!r}"
            )
        normalized = rel_path.replace("\\", "/")
        path_obj = Path(normalized)
        if path_obj.is_absolute() or ".." in path_obj.parts:
            raise MigrationIntegrityError(
                f"unsafe migration path at line {line_no}: {normalized}"
            )
        if normalized in entries:
            raise MigrationIntegrityError(
                f"duplicate checksum entry at line {line_no}: {normalized}"
            )
        entries[normalized] = digest

    if not entries:
        raise MigrationIntegrityError(f"empty checksums manifest: {checksums_path}")
    return entries


def verify_checksums(root: Path) -> None:
    """Verify every listed migration hash matches disk and no version file is unlisted."""
    manifest = parse_checksums(root / _CHECKSUMS_REL)
    versions_dir = root / _VERSIONS_REL
    if not versions_dir.is_dir():
        raise MigrationIntegrityError(f"missing versions directory: {versions_dir}")
    resolved_versions_dir = versions_dir.resolve()

    for rel_path, expected in manifest.items():
        target = root / rel_path
        if not target.resolve().is_relative_to(resolved_versions_dir):
            raise MigrationIntegrityError(
                f"unsafe migration path outside versions directory: {rel_path}"
            )
        if not target.is_file():
            raise MigrationIntegrityError(f"missing migration file: {rel_path}")
        actual = _sha256_file(target)
        if actual != expected:
            raise MigrationIntegrityError(
                f"checksum mismatch for {rel_path}: expected {expected}, got {actual}"
            )

    for path in sorted(versions_dir.glob("*.py")):
        if path.name == "__init__.py":
            continue
        rel_posix = path.relative_to(root).as_posix()
        if rel_posix not in manifest:
            raise MigrationIntegrityError(f"unlisted migration file: {rel_posix}")


def verify_single_head(root: Path, *, script_location: Path | None = None) -> str:
    """Verify Alembic scripts have exactly one head revision without connecting to a DB."""
    migrations_dir = (
        script_location if script_location is not None else root / "migrations"
    )
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(migrations_dir))
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    if len(heads) > 1:
        joined = ", ".join(sorted(heads))
        raise MigrationIntegrityError(f"multiple migration heads detected: {joined}")
    if len(heads) != 1:
        raise MigrationIntegrityError("expected exactly one migration head, found 0")
    return heads[0]


def verify_migrations(root: Path) -> str:
    """Run checksum and single-head checks and return the unique head revision ID."""
    verify_checksums(root)
    return verify_single_head(root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify migration checksums and single-head revision topology."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="Repository or application root containing alembic.ini and migrations/.",
    )

    class _CliArgs(argparse.Namespace):
        root: Path = Path.cwd()

    args = parser.parse_args(argv, namespace=_CliArgs())
    try:
        head = verify_migrations(args.root.resolve())
    except MigrationIntegrityError as exc:
        print(f"migration guard failed: {exc}", file=sys.stderr)
        return 1
    print(f"migration guard ok (head={head})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
