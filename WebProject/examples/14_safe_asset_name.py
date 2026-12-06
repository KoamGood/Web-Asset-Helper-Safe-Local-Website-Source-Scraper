import re
from pathlib import Path
from urllib.parse import urlsplit


def safe_asset_name(url: str, fallback: str = "asset") -> str:
    raw_name = Path(urlsplit(url).path).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name).strip("._")
    return cleaned or fallback
