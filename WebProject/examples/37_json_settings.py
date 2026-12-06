import json
from pathlib import Path


def load_settings(path: Path) -> dict[str, object]:
    if not path.exists():
        return {"output_folder": "downloads", "max_assets": 20}
    return json.loads(path.read_text(encoding="utf-8"))
