import json
import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit


def create_output_folders(root: Path) -> dict[str, Path]:
    folders = {
        "html": root / "pages",
        "css": root / "css",
        "js": root / "js",
        "python": root / "python",
        "images": root / "images",
        "index": root / "index",
    }
    for folder in folders.values():
        folder.mkdir(parents=True, exist_ok=True)
    return folders


def create_site_output_folder(root: Path, page_url: str) -> dict[str, Path]:
    host = urlsplit(page_url).netloc.lower()
    safe_host = "".join(
        character if character.isalnum() or character in "-._" else "_"
        for character in host
    )
    return create_output_folders(root / safe_host)


def save_page(output_folder: Path, html: str) -> Path:
    """Create an output folder and write the page as index.html."""
    output_folder.mkdir(parents=True, exist_ok=True)
    page_path = output_folder / "index.html"
    atomic_write_text(page_path, html)
    return page_path


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(path.name + ".tmp")
    temporary_path.write_text(text, encoding="utf-8")
    os.replace(temporary_path, path)


def atomic_write_bytes(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(path.name + ".tmp")
    temporary_path.write_bytes(content)
    os.replace(temporary_path, path)


def save_asset(
    output_folder: Path,
    category: str,
    number: int,
    extension: str,
    content: bytes,
) -> Path:
    """Write downloaded bytes to a generated filename."""
    if category not in {"css", "js", "python", "images"}:
        raise ValueError("Unsupported asset category.")
    if extension not in {
        "css", "js", "py", "mjs", "png", "jpg", "jpeg", "gif",
        "webp", "svg", "ico", "bin",
    }:
        raise ValueError("Unsupported asset extension.")

    output_folder.mkdir(parents=True, exist_ok=True)
    asset_path = output_folder / f"{number:03}.{extension}"
    atomic_write_bytes(asset_path, content)
    return asset_path


def write_manifest(
    path: Path,
    page_url: str,
    assets: list[str],
    *,
    sensitive_findings: list[str] | None = None,
    records: list[dict[str, object]] | None = None,
) -> None:
    def safe_url(value: str) -> str:
        parts = urlsplit(value)
        return parts._replace(query="", fragment="").geturl()

    safe_assets = list(dict.fromkeys(safe_url(asset) for asset in assets))
    fingerprint = hashlib.sha256(
        "\n".join(safe_assets).encode("utf-8")
    ).hexdigest()
    manifest = {
        "format": "web-asset-helper/1",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "page_url": safe_url(page_url),
        "assets": safe_assets,
        "document_count": len(safe_assets),
        "asset_list_sha256": fingerprint,
        "sensitive_content_findings": sorted(set(sensitive_findings or [])),
        "integrity_records": records or [],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(manifest, indent=2, ensure_ascii=False))


def integrity_record(url: str, category: str, content: bytes) -> dict[str, object]:
    parts = urlsplit(url)
    safe_url = parts._replace(query="", fragment="").geturl()
    return {
        "url": safe_url,
        "category": category,
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }
