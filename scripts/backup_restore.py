"""Operator CLI helper for M23b encrypted backups, manifest checks, pg_dump/pg_restore, WAL/PITR readiness, and multiarch checks."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from maxfolio.recovery import (
    BackupCryptoError,
    BackupDestinationError,
    BackupKeyConfigError,
    CipherSuite,
    EnvBackupKeyProvider,
    LocalFilesystemDestination,
    RecoveryEnvironment,
    decrypt_backup_bundle,
    encrypt_backup_bundle,
)

REQUIRED_ARCHES = frozenset({"amd64", "arm64"})


def check_multiarch_tags(architectures: list[str]) -> tuple[bool, list[str]]:
    normalized = {
        a.strip().lower().replace("linux/", "") for a in architectures if a.strip()
    }
    missing = sorted(REQUIRED_ARCHES - normalized)
    return len(missing) == 0, missing


def check_pitr_readiness() -> dict[str, object]:
    wal_enabled = os.environ.get("MAXFOLIO_WAL_ARCHIVE_ENABLED", "0") == "1"
    archive_dir = os.environ.get("MAXFOLIO_WAL_ARCHIVE_DIR", "")
    pg_dump_bin = shutil.which("pg_dump")
    pg_restore_bin = shutil.which("pg_restore")
    return {
        "wal_archive_enabled": wal_enabled,
        "wal_archive_dir": archive_dir,
        "pg_dump_available": pg_dump_bin is not None,
        "pg_restore_available": pg_restore_bin is not None,
        "ready_for_pg_pitr": wal_enabled
        and bool(archive_dir)
        and pg_dump_bin is not None,
    }


def run_pg_dump_encrypted(
    *,
    database_url: str,
    backup_id: str,
    environment: RecoveryEnvironment,
    backup_dir: Path,
    cipher_suite: CipherSuite,
    schema_revision: str,
) -> Path:
    pg_dump = shutil.which("pg_dump")
    if pg_dump is None:
        raise RuntimeError("pg_dump is not installed on PATH")
    proc = subprocess.run(
        [pg_dump, "--format=custom", database_url],
        check=True,
        capture_output=True,
        timeout=600,
    )
    bundle = encrypt_backup_bundle(
        payload=proc.stdout,
        backup_id=backup_id,
        environment=environment,
        schema_revision=schema_revision,
        key_provider=EnvBackupKeyProvider(),
        cipher_suite=cipher_suite,
        rpo_tier="pitr"
        if os.environ.get("MAXFOLIO_WAL_ARCHIVE_ENABLED") == "1"
        else "standard",
        components=["postgresql_custom_dump"],
    )
    result = LocalFilesystemDestination(backup_dir).write_bundle(bundle)
    return Path(result.location)


def verify_local_bundle(backup_dir: Path, backup_id: str) -> None:
    bundle = LocalFilesystemDestination(backup_dir).read_bundle(backup_id)
    _ = decrypt_backup_bundle(bundle=bundle, key_provider=EnvBackupKeyProvider())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="MaxFolio encrypted backup helper (M23b)"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_verify = sub.add_parser(
        "verify", help="Verify manifest HMAC and decrypt local backup bundle"
    )
    p_verify.add_argument("--backup-dir", type=Path, required=True)
    p_verify.add_argument("--backup-id", required=True)

    p_pitr = sub.add_parser(
        "pitr-check", help="Check PostgreSQL WAL/PITR and pg_dump availability"
    )
    p_pitr.set_defaults(cmd="pitr-check")

    p_arch = sub.add_parser(
        "check-multiarch", help="Verify both amd64 and arm64 are present"
    )
    p_arch.add_argument("architectures", nargs="+")

    p_dump = sub.add_parser(
        "pg-dump-encrypted", help="Run pg_dump --format=custom and encrypt bundle"
    )
    p_dump.add_argument("--database-url", required=True)
    p_dump.add_argument("--backup-id", required=True)
    p_dump.add_argument("--environment", default="simulated")
    p_dump.add_argument("--backup-dir", type=Path, required=True)
    p_dump.add_argument(
        "--cipher-suite",
        default="aes-256-gcm",
        choices=["aes-256-gcm", "chacha20-poly1305"],
    )
    p_dump.add_argument("--schema-revision", default="0018")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "verify":
            verify_local_bundle(args.backup_dir, args.backup_id)
            print(f"verified: {args.backup_id}")
            return 0
        if args.cmd == "pitr-check":
            import json

            print(json.dumps(check_pitr_readiness(), indent=2))
            return 0
        if args.cmd == "check-multiarch":
            ok, missing = check_multiarch_tags(args.architectures)
            if not ok:
                print(
                    f"error: missing architectures: {', '.join(missing)}",
                    file=sys.stderr,
                )
                return 1
            print("ok: multiarch verified (amd64, arm64)")
            return 0
        if args.cmd == "pg-dump-encrypted":
            out = run_pg_dump_encrypted(
                database_url=args.database_url,
                backup_id=args.backup_id,
                environment=args.environment,
                backup_dir=args.backup_dir,
                cipher_suite=args.cipher_suite,
                schema_revision=args.schema_revision,
            )
            print(f"stored: {out}")
            return 0
    except (
        BackupKeyConfigError,
        BackupCryptoError,
        BackupDestinationError,
        RuntimeError,
        subprocess.CalledProcessError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
