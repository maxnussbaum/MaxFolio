import hashlib
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Final

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from maxfolio.db import Base
from maxfolio.migration_guard import (
    MIGRATION_LOCK_ID,
    MigrationIntegrityError,
    parse_checksums,
    verify_checksums,
    verify_migrations,
    verify_single_head,
)
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.sql.elements import ClauseElement

REPO_ROOT: Final[Path] = Path(__file__).resolve().parent.parent


def test_journal_external_event_index_is_scoped_and_partial() -> None:
    table = Base.metadata.tables["journal_entries"]
    index = next(
        item
        for item in table.indexes
        if item.name == "ix_journal_entries_external_event"
    )

    assert tuple(column.name for column in index.columns) == (
        "environment",
        "external_event_id",
    )
    partial_clause = index.dialect_options["postgresql"].get("where")
    assert isinstance(partial_clause, ClauseElement)
    assert str(partial_clause) == "external_event_id IS NOT NULL"


_REV_0001: Final[str] = '''"""Initial test revision."""

revision = "0001"
down_revision = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
'''

_REV_0002: Final[str] = '''"""Second linear revision."""

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
'''

_REV_0002_BRANCH: Final[str] = '''"""Conflicting branch revision."""

revision = "0002b"
down_revision = "0001"


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
'''

_REV_ALT_ROOT: Final[str] = '''"""Second root revision."""

revision = "root2"
down_revision = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
'''


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_tree(
    root: Path,
    versions: dict[str, str],
    *,
    checksums_content: str | None = None,
) -> Path:
    versions_dir = root / "migrations" / "versions"
    versions_dir.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for name, source in sorted(versions.items()):
        path = versions_dir / name
        data = source.encode("utf-8")
        path.write_bytes(data)
        lines.append(f"{_sha256_bytes(data)}  migrations/versions/{name}")
    checksums_path = root / "migrations" / "checksums.sha256"
    if checksums_content is not None:
        checksums_path.write_text(checksums_content, encoding="utf-8")
    else:
        checksums_path.write_text(
            "\n".join(lines) + ("\n" if lines else ""), encoding="utf-8"
        )
    alembic_ini = root / "alembic.ini"
    alembic_ini.write_text(
        "[alembic]\n"
        "script_location = %(here)s/migrations\n"
        f"prepend_sys_path = {REPO_ROOT / 'backend'}\n"
        "path_separator = os\n",
        encoding="utf-8",
    )
    return root


def _env_with_backend(database_url: str | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "backend")
    if database_url is not None:
        env["MAXFOLIO_DATABASE_URL"] = database_url
    return env


def test_real_migrations_pass_guard() -> None:
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "migrations"))
    heads = ScriptDirectory.from_config(cfg).get_heads()
    assert len(heads) == 1
    head = verify_migrations(REPO_ROOT)
    assert head
    assert head == heads[0]


def test_valid_single_head_linear_chain(tmp_path: Path) -> None:
    _write_tree(
        tmp_path,
        {
            "0001_init.py": _REV_0001,
            "0002_next.py": _REV_0002,
        },
    )
    assert verify_migrations(tmp_path) == "0002"


def test_rejects_altered_checksum(tmp_path: Path) -> None:
    _write_tree(tmp_path, {"0001_init.py": _REV_0001})
    target = tmp_path / "migrations" / "versions" / "0001_init.py"
    target.write_text(_REV_0001 + "\n# tampered\n", encoding="utf-8")

    with pytest.raises(MigrationIntegrityError, match="checksum mismatch"):
        verify_checksums(tmp_path)


def test_rejects_missing_listed_migration(tmp_path: Path) -> None:
    _write_tree(tmp_path, {"0001_init.py": _REV_0001})
    (tmp_path / "migrations" / "versions" / "0001_init.py").unlink()

    with pytest.raises(MigrationIntegrityError, match="missing migration"):
        verify_checksums(tmp_path)


def test_rejects_unlisted_migration_file(tmp_path: Path) -> None:
    _write_tree(tmp_path, {"0001_init.py": _REV_0001})
    (tmp_path / "migrations" / "versions" / "0002_unlisted.py").write_text(
        _REV_0002, encoding="utf-8"
    )

    with pytest.raises(MigrationIntegrityError, match="unlisted migration"):
        verify_checksums(tmp_path)


def test_rejects_missing_checksums_file(tmp_path: Path) -> None:
    with pytest.raises(MigrationIntegrityError, match="missing checksums"):
        parse_checksums(tmp_path / "migrations" / "checksums.sha256")


@pytest.mark.parametrize(
    ("content", "match"),
    [
        ("", "empty"),
        ("   \n\n", "empty"),
        ("not-a-valid-line\n", "malformed"),
        (
            "abcd  migrations/versions/0001_init.py\n",
            "invalid sha256",
        ),
        (
            ("A" * 64) + "  migrations/versions/0001_init.py\n",
            "invalid sha256",
        ),
        (
            ("a" * 64)
            + "  migrations/versions/0001_init.py\n"
            + ("b" * 64)
            + "  migrations/versions/0001_init.py\n",
            "duplicate",
        ),
        (
            ("a" * 64) + "  ../outside.py\n",
            "unsafe migration path",
        ),
        (
            ("a" * 64) + "  migrations/versions/../../outside.py\n",
            "unsafe migration path",
        ),
        (
            ("a" * 64) + "  /etc/passwd\n",
            "unsafe migration path",
        ),
    ],
)
def test_rejects_malformed_and_duplicate_checksum_entries(
    tmp_path: Path, content: str, match: str
) -> None:
    checksums_path = tmp_path / "checksums.sha256"
    checksums_path.write_text(content, encoding="utf-8")

    with pytest.raises(MigrationIntegrityError, match=match):
        parse_checksums(checksums_path)


def test_rejects_multiple_migration_heads_branch(tmp_path: Path) -> None:
    _write_tree(
        tmp_path,
        {
            "0001_init.py": _REV_0001,
            "0002a_first.py": _REV_0002,
            "0002b_second.py": _REV_0002_BRANCH,
        },
    )

    with pytest.raises(
        MigrationIntegrityError, match="multiple migration heads"
    ) as exc_info:
        verify_single_head(tmp_path)
    message = str(exc_info.value)
    assert "0002" in message
    assert "0002b" in message


def test_rejects_multiple_migration_heads_two_roots(tmp_path: Path) -> None:
    _write_tree(
        tmp_path,
        {
            "0001_init.py": _REV_0001,
            "root2.py": _REV_ALT_ROOT,
        },
    )

    with pytest.raises(
        MigrationIntegrityError, match="multiple migration heads"
    ) as exc_info:
        verify_single_head(tmp_path)
    message = str(exc_info.value)
    assert "0001" in message
    assert "root2" in message


def test_rejects_zero_migration_heads(tmp_path: Path) -> None:
    _write_tree(tmp_path, {})

    with pytest.raises(
        MigrationIntegrityError, match="expected exactly one migration head"
    ):
        verify_single_head(tmp_path)


def test_cli_exits_nonzero_on_failure(tmp_path: Path) -> None:
    _write_tree(tmp_path, {"0001_init.py": _REV_0001})

    ok = subprocess.run(
        [sys.executable, "-m", "maxfolio.migration_guard", "--root", str(tmp_path)],
        env=_env_with_backend(),
        capture_output=True,
        text=True,
    )
    assert ok.returncode == 0, ok.stderr

    (tmp_path / "migrations" / "versions" / "0001_init.py").write_text(
        _REV_0001 + "# altered\n", encoding="utf-8"
    )
    bad = subprocess.run(
        [sys.executable, "-m", "maxfolio.migration_guard", "--root", str(tmp_path)],
        env=_env_with_backend(),
        capture_output=True,
        text=True,
    )
    assert bad.returncode == 1
    assert "checksum mismatch" in bad.stderr


def test_alembic_env_fails_closed_before_db_access(tmp_path: Path) -> None:
    shutil.copytree(REPO_ROOT / "migrations", tmp_path / "migrations")
    shutil.copy2(REPO_ROOT / "alembic.ini", tmp_path / "alembic.ini")
    target = tmp_path / "migrations" / "versions" / "0001_verification.py"
    target.write_text(
        target.read_text(encoding="utf-8") + "\n# tampered\n", encoding="utf-8"
    )

    # Point at an unreachable DB URL to prove env.py rejects before connecting.
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(tmp_path / "alembic.ini"),
            "upgrade",
            "head",
        ],
        cwd=tmp_path,
        env=_env_with_backend("postgresql+psycopg://invalid:invalid@127.0.0.1:1/never"),
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "checksum mismatch" in result.stderr


@pytest.fixture
def disposable_db_url() -> Iterator[str]:
    base_raw = os.getenv("MAXFOLIO_DATABASE_URL")
    if not base_raw:
        pytest.skip("MAXFOLIO_DATABASE_URL is not set")
    base_url = make_url(base_raw)
    db_name = f"maxfolio_m02a_{uuid.uuid4().hex[:12]}"
    admin_engine = create_engine(base_url, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
        yield base_url.set(database=db_name).render_as_string(hide_password=False)
    finally:
        with admin_engine.connect() as conn:
            conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) "
                    "FROM pg_stat_activity "
                    "WHERE datname = :db_name AND pid <> pg_backend_pid()"
                ),
                {"db_name": db_name},
            )
            conn.execute(text(f'DROP DATABASE IF EXISTS "{db_name}"'))
        admin_engine.dispose()


def _run_alembic(db_url: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(REPO_ROOT / "alembic.ini"), *args],
        cwd=REPO_ROOT,
        env=_env_with_backend(db_url),
        capture_output=True,
        text=True,
    )


@pytest.mark.skipif(
    not os.getenv("MAXFOLIO_INTEGRATION"), reason="requires disposable PostgreSQL"
)
def test_concurrent_upgrades_succeed_cleanly(disposable_db_url: str) -> None:
    barrier = threading.Barrier(2)
    results: list[subprocess.CompletedProcess[str]] = []
    lock = threading.Lock()

    def worker() -> None:
        barrier.wait(timeout=10)
        proc = _run_alembic(disposable_db_url, "upgrade", "head")
        with lock:
            results.append(proc)

    t1 = threading.Thread(target=worker)
    t2 = threading.Thread(target=worker)
    t1.start()
    t2.start()
    t1.join(timeout=30)
    t2.join(timeout=30)

    assert len(results) == 2
    for proc in results:
        assert proc.returncode == 0, f"stderr: {proc.stderr}\nstdout: {proc.stdout}"

    current = _run_alembic(disposable_db_url, "current")
    assert current.returncode == 0, current.stderr
    assert "0028" in current.stdout

    check = _run_alembic(disposable_db_url, "check")
    assert check.returncode == 0, check.stderr

    db_engine = create_engine(disposable_db_url)
    try:
        tables = set(inspect(db_engine).get_table_names())
        assert "verification" in tables
        assert {
            "portfolio_configs",
            "rule_packs",
            "strategy_dsl_documents",
            "decision_envelopes",
            "ledger_accounts",
            "journal_entries",
            "journal_lines",
            "journal_quantities",
            "cash_balances",
            "position_events",
            "position_projections",
            "tax_lots",
            "residual_cash_balances",
            "virtual_ownership_events",
            "virtual_sleeve_cash",
            "virtual_sleeve_positions",
            "virtual_reservations",
            "virtual_rounding_residuals",
        }.issubset(tables)
    finally:
        db_engine.dispose()


@pytest.mark.skipif(
    not os.getenv("MAXFOLIO_INTEGRATION"), reason="requires disposable PostgreSQL"
)
def test_upgrade_blocks_on_advisory_lock(disposable_db_url: str) -> None:
    locker = create_engine(disposable_db_url, isolation_level="AUTOCOMMIT")
    try:
        with locker.connect() as conn:
            conn.execute(text(f"SELECT pg_advisory_lock({MIGRATION_LOCK_ID})"))
            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "alembic",
                    "-c",
                    str(REPO_ROOT / "alembic.ini"),
                    "upgrade",
                    "head",
                ],
                cwd=REPO_ROOT,
                env=_env_with_backend(disposable_db_url),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                time.sleep(0.5)
                assert proc.poll() is None, (
                    "upgrade should block while advisory lock is held"
                )
            finally:
                conn.execute(text(f"SELECT pg_advisory_unlock({MIGRATION_LOCK_ID})"))
            stdout, stderr = proc.communicate(timeout=30)
            assert proc.returncode == 0, f"stderr: {stderr}\nstdout: {stdout}"
    finally:
        locker.dispose()


@pytest.mark.skipif(
    not os.getenv("MAXFOLIO_INTEGRATION"), reason="requires disposable PostgreSQL"
)
def test_downgrade_and_reupgrade_roundtrip(disposable_db_url: str) -> None:
    up1 = _run_alembic(disposable_db_url, "upgrade", "head")
    assert up1.returncode == 0, up1.stderr

    down = _run_alembic(disposable_db_url, "downgrade", "base")
    assert down.returncode == 0, down.stderr

    db_engine = create_engine(disposable_db_url)
    try:
        assert "verification" not in inspect(db_engine).get_table_names()
    finally:
        db_engine.dispose()

    up2 = _run_alembic(disposable_db_url, "upgrade", "head")
    assert up2.returncode == 0, up2.stderr

    check = _run_alembic(disposable_db_url, "check")
    assert check.returncode == 0, check.stderr
