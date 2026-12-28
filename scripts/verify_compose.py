"""Verification helpers for clean Docker Compose startup checks (M00c)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import cast

REQUIRED_ROLE_ENV_KEYS: tuple[str, ...] = (
    "DB_ADMIN_PASSWORD",
    "MIGRATE_DB_PASSWORD",
    "APP_DB_PASSWORD",
    "TEMPORAL_DB_PASSWORD",
    "MAXFOLIO_VAULT_MASTER_KEY",
)


def _as_object_dict(value: object, context: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{context} must be a JSON object")
    result: dict[str, object] = {}
    for key, item in cast(dict[object, object], value).items():
        if not isinstance(key, str):
            raise ValueError(f"{context} keys must be strings")
        result[key] = item
    return result


def _loads_json(raw: str) -> object:
    return cast(object, json.loads(raw))


def _parse_json_object(raw: str, context: str) -> dict[str, object]:
    try:
        parsed = _loads_json(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{context} is not valid JSON: {exc}") from exc
    return _as_object_dict(parsed, context)


def parse_compose_ps(raw: str) -> list[dict[str, object]]:
    """Parse ``docker compose ps --format json`` output (NDJSON or JSON array)."""
    stripped = raw.strip()
    if not stripped:
        raise ValueError("compose ps output is empty")

    try:
        parsed = _loads_json(stripped)
    except json.JSONDecodeError:
        entries: list[dict[str, object]] = []
        for lineno, line in enumerate(stripped.splitlines(), start=1):
            chunk = line.strip()
            if not chunk:
                continue
            entries.append(_parse_json_object(chunk, f"compose ps line {lineno}"))
        if not entries:
            raise ValueError("compose ps output contains no entries") from None
        return entries

    if isinstance(parsed, list):
        return [
            _as_object_dict(item, f"compose ps entry {idx}")
            for idx, item in enumerate(cast(list[object], parsed))
        ]
    return [_as_object_dict(parsed, "compose ps output")]


def validate_loopback_ports(
    raw: str,
    expected_service: str = "web",
    expected_host: str = "127.0.0.1",
    expected_port: int = 8080,
) -> None:
    """Ensure only ``expected_service`` publishes a single loopback port."""
    entries = parse_compose_ps(raw)
    found_expected = False

    for idx, entry in enumerate(entries):
        service = entry.get("Service")
        if not isinstance(service, str) or not service:
            raise ValueError(f"compose ps entry {idx} is missing a Service name")

        publishers_raw = entry.get("Publishers")
        if publishers_raw is None:
            publishers: list[object] = []
        elif isinstance(publishers_raw, list):
            publishers = cast(list[object], publishers_raw)
        else:
            raise ValueError(
                f"service {service!r} Publishers field must be a list or null"
            )

        published: list[tuple[object, int]] = []
        for pub_idx, pub_raw in enumerate(publishers):
            pub = _as_object_dict(pub_raw, f"service {service!r} publisher {pub_idx}")
            port_raw = pub.get("PublishedPort")
            if port_raw is None:
                continue
            if not isinstance(port_raw, int) or isinstance(port_raw, bool):
                raise ValueError(
                    f"service {service!r} publisher {pub_idx} PublishedPort must be an integer"
                )
            if port_raw == 0:
                continue
            published.append((pub.get("URL"), port_raw))

        if service == expected_service:
            found_expected = True
            if len(published) != 1:
                raise ValueError(
                    f"service {service!r} must publish exactly one port "
                    f"({expected_host}:{expected_port}), found {len(published)}: {published}"
                )
            host, port = published[0]
            if host != expected_host or port != expected_port:
                raise ValueError(
                    f"service {service!r} must bind to {expected_host}:{expected_port}, "
                    f"got {host!r}:{port}"
                )
        elif published:
            raise ValueError(
                f"internal service {service!r} must not publish ports, found {published}"
            )

    if not found_expected:
        raise ValueError(
            f"expected service {expected_service!r} not found in compose ps output"
        )


def validate_status_payload(raw: str) -> dict[str, object]:
    """Validate that a status JSON object reports ``execution == 'disabled'``."""
    payload = _parse_json_object(raw, "status payload")
    execution = payload.get("execution")
    if execution != "disabled":
        raise ValueError(
            f"expected execution='disabled' in status payload, got {execution!r}"
        )
    return payload


def validate_receipt_equality(
    first_raw: str,
    second_raw: str,
    expected_id: str | None = None,
) -> None:
    """Validate that two receipt JSON objects are equal and match ``expected_id``."""
    first = _parse_json_object(first_raw, "first receipt")
    second = _parse_json_object(second_raw, "second receipt")
    if first != second:
        raise ValueError("receipt payloads do not match")
    if expected_id is not None and first.get("id") != expected_id:
        raise ValueError(
            f"expected receipt id {expected_id!r}, got {first.get('id')!r}"
        )


def parse_env_file(raw: str) -> dict[str, str]:
    """Parse ``.env`` text into a key/value mapping without echoing values."""
    env_map: dict[str, str] = {}
    for lineno, line in enumerate(raw.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in stripped:
            raise ValueError(f"env line {lineno} must be in KEY=VALUE format")
        key, value = stripped.split("=", 1)
        clean_key = key.strip()
        if not clean_key:
            raise ValueError(f"env line {lineno} is missing a variable name")
        clean_value = value.strip()
        if (
            len(clean_value) >= 2
            and clean_value[0] == clean_value[-1]
            and clean_value[0] in ("'", '"')
        ):
            clean_value = clean_value[1:-1]
        env_map[clean_key] = clean_value
    return env_map


def validate_role_separation(env_map: Mapping[str, str]) -> None:
    """Validate required DB role passwords and vault master key are present and distinct.

    Error messages intentionally include only variable names, never secret values.
    """
    seen_values: dict[str, str] = {}
    for key in REQUIRED_ROLE_ENV_KEYS:
        raw_value = env_map.get(key)
        if raw_value is None:
            raise ValueError(f"missing required environment variable: {key}")
        value = raw_value.strip()
        if not value:
            raise ValueError(f"environment variable must not be empty: {key}")
        prior_key = seen_values.get(value)
        if prior_key is not None:
            raise ValueError(
                f"environment variables must have distinct values: {prior_key} and {key}"
            )
        seen_values[value] = key


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify clean Docker Compose startup invariants for MaxFolio."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--check-ports",
        action="store_true",
        help="Validate compose ps JSON from stdin for loopback-only exposure.",
    )
    mode.add_argument(
        "--check-status",
        action="store_true",
        help="Validate /api/status JSON from stdin reports execution=disabled.",
    )
    mode.add_argument(
        "--check-receipts",
        action="store_true",
        help="Validate two receipt JSON files match (and optionally share an expected id).",
    )
    mode.add_argument(
        "--check-roles",
        action="store_true",
        help="Validate .env (or --env-file) has distinct non-empty DB role passwords and vault key.",
    )
    parser.add_argument("--first", type=Path, help="Path to first receipt JSON file.")
    parser.add_argument("--second", type=Path, help="Path to second receipt JSON file.")
    parser.add_argument(
        "--expected-id", type=str, default=None, help="Expected receipt id."
    )
    parser.add_argument(
        "--env-file",
        type=str,
        default=".env",
        help="Path to env file for --check-roles, or '-' to read from stdin.",
    )
    return parser


class _CliArgs(argparse.Namespace):
    check_ports: bool = False
    check_status: bool = False
    check_receipts: bool = False
    check_roles: bool = False
    first: Path | None = None
    second: Path | None = None
    expected_id: str | None = None
    env_file: str = ".env"


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv, namespace=_CliArgs())
    try:
        if args.check_ports:
            validate_loopback_ports(sys.stdin.read())
        elif args.check_status:
            validate_status_payload(sys.stdin.read())
        elif args.check_receipts:
            if args.first is None or args.second is None:
                parser.error("--check-receipts requires both --first and --second")
            first_raw = args.first.read_text(encoding="utf-8")
            second_raw = args.second.read_text(encoding="utf-8")
            validate_receipt_equality(
                first_raw,
                second_raw,
                expected_id=args.expected_id,
            )
        elif args.check_roles:
            raw_env = (
                sys.stdin.read()
                if args.env_file == "-"
                else Path(args.env_file).read_text(encoding="utf-8")
            )
            validate_role_separation(parse_env_file(raw_env))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
