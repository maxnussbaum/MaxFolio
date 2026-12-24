import json
from pathlib import Path

from maxfolio.api import app

Path("frontend/openapi.json").write_text(
    json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"
)
