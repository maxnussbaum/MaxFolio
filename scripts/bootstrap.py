import base64
import os
import secrets
from pathlib import Path

ENV_PATH = Path(".env")


def _generate_required_secrets() -> dict[str, str]:
    return {
        "DB_ADMIN_PASSWORD": secrets.token_hex(32),
        "MIGRATE_DB_PASSWORD": secrets.token_hex(32),
        "APP_DB_PASSWORD": secrets.token_hex(32),
        "TEMPORAL_DB_PASSWORD": secrets.token_hex(32),
        "MAXFOLIO_VAULT_MASTER_KEY": base64.b64encode(secrets.token_bytes(32)).decode(
            "ascii"
        ),
    }


def _existing_keys(raw: str) -> set[str]:
    keys: set[str] = set()
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in stripped:
            continue
        key, _ = stripped.split("=", 1)
        keys.add(key.strip())
    return keys


def bootstrap(env_path: Path = ENV_PATH) -> None:
    generated = _generate_required_secrets()
    if not env_path.exists():
        content = "".join(f"{key}={value}\n" for key, value in generated.items())
        with os.fdopen(
            os.open(env_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600),
            "w",
            encoding="utf-8",
        ) as stream:
            stream.write(content)
        print("Created local database settings. Retain them with the volume.")
        return

    existing_raw = env_path.read_text(encoding="utf-8")
    present = _existing_keys(existing_raw)
    missing = [key for key in generated if key not in present]
    if not missing:
        print("Preserved existing .env")
        return

    prefix = "" if (not existing_raw or existing_raw.endswith("\n")) else "\n"
    addition = prefix + "".join(f"{key}={generated[key]}\n" for key in missing)
    with os.fdopen(
        os.open(env_path, os.O_APPEND | os.O_WRONLY, 0o600),
        "a",
        encoding="utf-8",
    ) as stream:
        stream.write(addition)
    os.chmod(env_path, 0o600)
    print(f"Updated .env with missing keys: {', '.join(missing)}")


if __name__ == "__main__":
    bootstrap()
