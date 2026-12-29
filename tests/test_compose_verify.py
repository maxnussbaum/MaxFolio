import json
import subprocess
import sys
from pathlib import Path
from typing import Final

import pytest

SCRIPTS_DIR: Final = Path(__file__).resolve().parent.parent / "scripts"
SCRIPT: Final = SCRIPTS_DIR / "verify_compose.py"

sys.path.insert(0, str(SCRIPTS_DIR))
import verify_compose  # noqa: E402


def _entry(
    service: str,
    publishers: list[dict[str, object]] | None = None,
    *,
    include_publishers: bool = True,
) -> dict[str, object]:
    item: dict[str, object] = {
        "Service": service,
        "State": "running",
    }
    if include_publishers:
        item["Publishers"] = publishers if publishers is not None else []
    return item


def _valid_stack_entries() -> list[dict[str, object]]:
    return [
        _entry(
            "web",
            [
                {
                    "URL": "127.0.0.1",
                    "TargetPort": 8080,
                    "PublishedPort": 8080,
                    "Protocol": "tcp",
                }
            ],
        ),
        _entry("db", []),
        _entry("temporal", None),
        _entry("migrate", include_publishers=False),
        _entry("api", []),
        _entry("worker", []),
    ]


def _ndjson(entries: list[dict[str, object]]) -> str:
    return "\n".join(json.dumps(entry) for entry in entries) + "\n"


def test_parse_compose_ps_ndjson() -> None:
    raw = _ndjson(_valid_stack_entries())
    parsed = verify_compose.parse_compose_ps(raw)
    assert len(parsed) == 6
    assert parsed[0]["Service"] == "web"


def test_parse_compose_ps_json_array() -> None:
    raw = json.dumps(_valid_stack_entries())
    parsed = verify_compose.parse_compose_ps(raw)
    assert len(parsed) == 6
    assert parsed[1]["Service"] == "db"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   \n\t  ",
        "{not-json}",
        json.dumps([1, 2, 3]),
        '"just a string"\n',
        json.dumps(["bad-entry"]),
    ],
)
def test_parse_compose_ps_rejects_invalid_input(raw: str) -> None:
    with pytest.raises(ValueError):
        verify_compose.parse_compose_ps(raw)


def test_validate_loopback_ports_accepts_valid_ndjson_and_array() -> None:
    entries = _valid_stack_entries()
    verify_compose.validate_loopback_ports(_ndjson(entries))
    verify_compose.validate_loopback_ports(json.dumps(entries))


def test_validate_loopback_ports_accepts_internal_zero_published_port() -> None:
    entries = [
        _entry(
            "web",
            [
                {
                    "URL": "127.0.0.1",
                    "TargetPort": 8080,
                    "PublishedPort": 8080,
                    "Protocol": "tcp",
                }
            ],
        ),
        _entry(
            "db",
            [
                {
                    "URL": "",
                    "TargetPort": 5432,
                    "PublishedPort": 0,
                    "Protocol": "tcp",
                }
            ],
        ),
    ]
    verify_compose.validate_loopback_ports(_ndjson(entries))


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "[::]", "192.168.1.10"])
def test_validate_loopback_ports_rejects_non_loopback_web_bind(host: str) -> None:
    entries = [
        _entry(
            "web",
            [
                {
                    "URL": host,
                    "TargetPort": 8080,
                    "PublishedPort": 8080,
                    "Protocol": "tcp",
                }
            ],
        ),
        _entry("db", []),
    ]
    with pytest.raises(ValueError):
        verify_compose.validate_loopback_ports(_ndjson(entries))


def test_validate_loopback_ports_rejects_wrong_published_port() -> None:
    entries = [
        _entry(
            "web",
            [
                {
                    "URL": "127.0.0.1",
                    "TargetPort": 8080,
                    "PublishedPort": 8081,
                    "Protocol": "tcp",
                }
            ],
        ),
    ]
    with pytest.raises(ValueError):
        verify_compose.validate_loopback_ports(_ndjson(entries))


def test_validate_loopback_ports_rejects_extra_web_port() -> None:
    entries = [
        _entry(
            "web",
            [
                {
                    "URL": "127.0.0.1",
                    "TargetPort": 8080,
                    "PublishedPort": 8080,
                    "Protocol": "tcp",
                },
                {
                    "URL": "127.0.0.1",
                    "TargetPort": 8443,
                    "PublishedPort": 8443,
                    "Protocol": "tcp",
                },
            ],
        ),
    ]
    with pytest.raises(ValueError):
        verify_compose.validate_loopback_ports(_ndjson(entries))


def test_validate_loopback_ports_rejects_missing_web_service() -> None:
    entries = [_entry("db", []), _entry("api", [])]
    with pytest.raises(ValueError):
        verify_compose.validate_loopback_ports(_ndjson(entries))


def test_validate_loopback_ports_rejects_unpublished_web_service() -> None:
    entries = [_entry("web", []), _entry("db", [])]
    with pytest.raises(ValueError):
        verify_compose.validate_loopback_ports(_ndjson(entries))


@pytest.mark.parametrize("service", ["db", "temporal", "migrate", "api", "worker"])
def test_validate_loopback_ports_rejects_exposed_internal_service(service: str) -> None:
    entries = [
        _entry(
            "web",
            [
                {
                    "URL": "127.0.0.1",
                    "TargetPort": 8080,
                    "PublishedPort": 8080,
                    "Protocol": "tcp",
                }
            ],
        ),
        _entry(
            service,
            [
                {
                    "URL": "127.0.0.1",
                    "TargetPort": 5432,
                    "PublishedPort": 5432,
                    "Protocol": "tcp",
                }
            ],
        ),
    ]
    with pytest.raises(ValueError):
        verify_compose.validate_loopback_ports(_ndjson(entries))


@pytest.mark.parametrize("raw", ["", "{bad-json"])
def test_validate_loopback_ports_rejects_empty_or_malformed_json(raw: str) -> None:
    with pytest.raises(ValueError):
        verify_compose.validate_loopback_ports(raw)


def test_validate_status_payload_accepts_disabled_execution() -> None:
    raw = json.dumps({"status": "ok", "execution": "disabled", "profile": "local"})
    payload = verify_compose.validate_status_payload(raw)
    assert payload["execution"] == "disabled"
    assert payload["status"] == "ok"


@pytest.mark.parametrize(
    "raw",
    [
        json.dumps({"status": "ok", "profile": "local"}),
        json.dumps({"status": "ok", "execution": "live", "profile": "local"}),
        json.dumps({"status": "ok", "execution": "paper", "profile": "local"}),
        "{not-json}",
        json.dumps(["execution", "disabled"]),
        '"disabled"',
    ],
)
def test_validate_status_payload_rejects_invalid_payloads(raw: str) -> None:
    with pytest.raises(ValueError):
        verify_compose.validate_status_payload(raw)


def test_validate_receipt_equality_accepts_reordered_keys_and_expected_id() -> None:
    receipt_id = "123e4567-e89b-12d3-a456-426614174000"
    first = f'{{"id": "{receipt_id}", "status": "ok", "count": 1}}'
    second = f'{{ "count": 1,\n  "status": "ok",\n  "id": "{receipt_id}" }}'
    verify_compose.validate_receipt_equality(first, second)
    verify_compose.validate_receipt_equality(first, second, expected_id=receipt_id)


def test_validate_receipt_equality_rejects_different_fields() -> None:
    first = json.dumps({"id": "abc", "status": "ok", "count": 1})
    second = json.dumps({"id": "abc", "status": "ok", "count": 2})
    with pytest.raises(ValueError):
        verify_compose.validate_receipt_equality(first, second)


def test_validate_receipt_equality_rejects_wrong_expected_id() -> None:
    receipt = json.dumps({"id": "abc", "status": "ok"})
    with pytest.raises(ValueError):
        verify_compose.validate_receipt_equality(receipt, receipt, expected_id="xyz")


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("{bad", '{"id": "a"}'),
        ('{"id": "a"}', "{bad"),
        ('["a"]', '["a"]'),
        ('{"id": "a"}', '["a"]'),
    ],
)
def test_validate_receipt_equality_rejects_malformed_or_non_object(
    first: str, second: str
) -> None:
    with pytest.raises(ValueError):
        verify_compose.validate_receipt_equality(first, second)


def test_cli_check_ports_accepts_valid_loopback_ndjson() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check-ports"],
        input=_ndjson(_valid_stack_entries()),
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr


def test_cli_check_ports_rejects_wildcard_and_exposed_db() -> None:
    wildcard = _ndjson(
        [
            _entry(
                "web",
                [
                    {
                        "URL": "0.0.0.0",
                        "TargetPort": 8080,
                        "PublishedPort": 8080,
                        "Protocol": "tcp",
                    }
                ],
            )
        ]
    )
    wildcard_result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check-ports"],
        input=wildcard,
        text=True,
        capture_output=True,
    )
    assert wildcard_result.returncode != 0
    assert wildcard_result.stderr.strip()

    exposed_db = _ndjson(
        [
            _entry(
                "web",
                [
                    {
                        "URL": "127.0.0.1",
                        "TargetPort": 8080,
                        "PublishedPort": 8080,
                        "Protocol": "tcp",
                    }
                ],
            ),
            _entry(
                "db",
                [
                    {
                        "URL": "127.0.0.1",
                        "TargetPort": 5432,
                        "PublishedPort": 5432,
                        "Protocol": "tcp",
                    }
                ],
            ),
        ]
    )
    exposed_db_result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check-ports"],
        input=exposed_db,
        text=True,
        capture_output=True,
    )
    assert exposed_db_result.returncode != 0
    assert exposed_db_result.stderr.strip()


def test_cli_check_status() -> None:
    ok_result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check-status"],
        input=json.dumps({"status": "ok", "execution": "disabled"}),
        text=True,
        capture_output=True,
    )
    assert ok_result.returncode == 0, ok_result.stderr

    live_result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check-status"],
        input=json.dumps({"status": "ok", "execution": "live"}),
        text=True,
        capture_output=True,
    )
    assert live_result.returncode != 0
    assert live_result.stderr.strip()


def test_cli_check_receipts(tmp_path: Path) -> None:
    receipt_id = "123e4567-e89b-12d3-a456-426614174000"
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    mismatch = tmp_path / "mismatch.json"
    first.write_text(json.dumps({"id": receipt_id, "status": "ok"}))
    second.write_text(json.dumps({"status": "ok", "id": receipt_id}))
    mismatch.write_text(json.dumps({"id": receipt_id, "status": "different"}))

    ok_result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--check-receipts",
            "--first",
            str(first),
            "--second",
            str(second),
            "--expected-id",
            receipt_id,
        ],
        text=True,
        capture_output=True,
    )
    assert ok_result.returncode == 0, ok_result.stderr

    bad_result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--check-receipts",
            "--first",
            str(first),
            "--second",
            str(mismatch),
        ],
        text=True,
        capture_output=True,
    )
    assert bad_result.returncode != 0
    assert bad_result.stderr.strip()


def _valid_role_env() -> dict[str, str]:
    return {
        "DB_ADMIN_PASSWORD": "synthetic-admin-secret-value-001",
        "MIGRATE_DB_PASSWORD": "synthetic-migrate-secret-value-002",
        "APP_DB_PASSWORD": "synthetic-app-secret-value-003",
        "TEMPORAL_DB_PASSWORD": "synthetic-temporal-secret-value-004",
        "MAXFOLIO_VAULT_MASTER_KEY": "synthetic-vault-master-key-005",
    }


def test_validate_role_separation_accepts_distinct_non_empty_values() -> None:
    verify_compose.validate_role_separation(_valid_role_env())


@pytest.mark.parametrize(
    "missing_key",
    list(verify_compose.REQUIRED_ROLE_ENV_KEYS),
)
def test_validate_role_separation_rejects_missing_key(missing_key: str) -> None:
    env_map = _valid_role_env()
    del env_map[missing_key]
    with pytest.raises(ValueError, match=missing_key):
        verify_compose.validate_role_separation(env_map)


@pytest.mark.parametrize(
    "empty_key",
    list(verify_compose.REQUIRED_ROLE_ENV_KEYS),
)
def test_validate_role_separation_rejects_empty_value(empty_key: str) -> None:
    env_map = _valid_role_env()
    env_map[empty_key] = "   "
    with pytest.raises(ValueError, match=empty_key):
        verify_compose.validate_role_separation(env_map)


def test_validate_role_separation_rejects_duplicate_and_never_echoes_secret() -> None:
    env_map = _valid_role_env()
    shared_secret = "do-not-ever-echo-this-secret-value"
    env_map["MIGRATE_DB_PASSWORD"] = shared_secret
    env_map["APP_DB_PASSWORD"] = shared_secret
    with pytest.raises(ValueError) as exc_info:
        verify_compose.validate_role_separation(env_map)
    message = str(exc_info.value)
    assert "MIGRATE_DB_PASSWORD" in message
    assert "APP_DB_PASSWORD" in message
    assert shared_secret not in message


def test_parse_env_file_handles_comments_blanks_and_quotes() -> None:
    raw = (
        "# Local synthetic settings\n"
        "\n"
        "DB_ADMIN_PASSWORD=alpha\n"
        "MIGRATE_DB_PASSWORD='beta'\n"
        'APP_DB_PASSWORD="gamma"\n'
        "TEMPORAL_DB_PASSWORD=delta\n"
        "MAXFOLIO_VAULT_MASTER_KEY=epsilon\n"
    )
    parsed = verify_compose.parse_env_file(raw)
    assert parsed["DB_ADMIN_PASSWORD"] == "alpha"
    assert parsed["MIGRATE_DB_PASSWORD"] == "beta"
    assert parsed["APP_DB_PASSWORD"] == "gamma"
    assert parsed["TEMPORAL_DB_PASSWORD"] == "delta"
    assert parsed["MAXFOLIO_VAULT_MASTER_KEY"] == "epsilon"


def test_cli_check_roles_file_and_stdin(tmp_path: Path) -> None:
    env_map = _valid_role_env()
    env_text = "".join(f"{key}={value}\n" for key, value in env_map.items())
    env_file = tmp_path / ".env"
    env_file.write_text(env_text, encoding="utf-8")

    file_ok = subprocess.run(
        [sys.executable, str(SCRIPT), "--check-roles", "--env-file", str(env_file)],
        text=True,
        capture_output=True,
    )
    assert file_ok.returncode == 0, file_ok.stderr

    stdin_ok = subprocess.run(
        [sys.executable, str(SCRIPT), "--check-roles", "--env-file", "-"],
        input=env_text,
        text=True,
        capture_output=True,
    )
    assert stdin_ok.returncode == 0, stdin_ok.stderr

    shared_secret = "never-print-this-duplicate-secret"
    bad_map = dict(env_map)
    bad_map["DB_ADMIN_PASSWORD"] = shared_secret
    bad_map["TEMPORAL_DB_PASSWORD"] = shared_secret
    bad_text = "".join(f"{key}={value}\n" for key, value in bad_map.items())
    bad_result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check-roles", "--env-file", "-"],
        input=bad_text,
        text=True,
        capture_output=True,
    )
    assert bad_result.returncode != 0
    assert "DB_ADMIN_PASSWORD" in bad_result.stderr
    assert "TEMPORAL_DB_PASSWORD" in bad_result.stderr
    assert shared_secret not in bad_result.stderr


def test_compose_yaml_declares_distinct_roles_and_init_script() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    compose_text = (repo_root / "compose.yaml").read_text(encoding="utf-8")
    for role in ("maxfolio_migrate", "maxfolio_app", "maxfolio_temporal"):
        assert role in compose_text, f"missing role {role} in compose.yaml"
    for var_name in (
        "DB_ADMIN_PASSWORD",
        "MIGRATE_DB_PASSWORD",
        "APP_DB_PASSWORD",
        "TEMPORAL_DB_PASSWORD",
    ):
        assert var_name in compose_text, f"missing {var_name} in compose.yaml"
    assert (
        "./infra/postgres-init/01-roles.sh:/docker-entrypoint-initdb.d/01-roles.sh:ro"
        in compose_text
    )
    assert "internal: true" in compose_text
    assert '"127.0.0.1:8080:8080"' in compose_text
    assert 'SKIP_DB_CREATE: "true"' in compose_text

    init_script = repo_root / "infra" / "postgres-init" / "01-roles.sh"
    assert init_script.is_file()
    assert init_script.stat().st_mode & 0o111, "01-roles.sh must be executable"


def test_site_conf_csp_allows_radix_styles_and_locks_scripts() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    site_conf = (repo_root / "infra" / "site.conf").read_text(encoding="utf-8")
    csp_lines = [
        line.strip()
        for line in site_conf.splitlines()
        if "Content-Security-Policy" in line
    ]
    assert len(csp_lines) == 3
    for line in csp_lines:
        assert "default-src 'self'" in line
        assert "script-src 'self'" in line
        assert "style-src 'self' 'unsafe-inline'" in line
        assert "frame-ancestors 'none'" in line
        assert "object-src 'none'" in line
        assert "unsafe-eval" not in line
