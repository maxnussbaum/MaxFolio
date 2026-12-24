import subprocess
import sys
from pathlib import Path
from typing import Final

import pytest

CHECK: Final = Path("scripts/privacy.py").resolve()


@pytest.mark.parametrize(
    "name",
    [
        "private/note",
        "strategy.toml",
        "strategies/t.toml",
        ".env.prod",
        "trades.csv",
        "keys.pem",
        "test.db",
        "accounts.parquet",
    ],
)
def test_privacy(tmp_path: Path, name: str) -> None:
    p = tmp_path / name
    p.parent.mkdir(exist_ok=True)
    p.touch()
    result = subprocess.run(
        [sys.executable, str(CHECK), "--tree"], cwd=tmp_path, capture_output=True
    )
    assert result.returncode != 0 and b"Prohibited" in result.stderr


def test_bootstrap(tmp_path: Path) -> None:
    initial: bytes = b""
    for _ in range(2):
        subprocess.run(
            [sys.executable, str(Path("scripts/bootstrap.py").resolve())],
            cwd=tmp_path,
            check=True,
        )
        content = (tmp_path / ".env").read_bytes()
        if _ == 0:
            initial = content
        else:
            assert content == initial
