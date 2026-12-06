import json
from pathlib import Path


def write_manifest(path: Path, page_url: str, assets: list[str]) -> None:
    manifest = {"page_url": page_url, "assets": assets}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
