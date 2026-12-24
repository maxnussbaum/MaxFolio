import os
import secrets
from pathlib import Path

file = Path(".env")
if not file.exists():
    with os.fdopen(
        os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
    ) as stream:
        stream.write("DB_PASSWORD=" + secrets.token_hex(32) + "\n")
    print("Created local database settings. Retain them with the volume.")
else:
    print("Preserved existing .env")
