from pathlib import Path


def save_page(output_folder: Path, html: str) -> Path:
    """Create an output folder and write the page as index.html."""
    output_folder.mkdir(parents=True, exist_ok=True)
    page_path = output_folder / "index.html"
    page_path.write_text(html, encoding="utf-8")
    return page_path


def save_asset(
    output_folder: Path,
    category: str,
    number: int,
    extension: str,
    content: bytes,
) -> Path:
    """Write downloaded bytes to a generated CSS or JS filename."""
    if category not in {"css", "js"} or extension not in {"css", "js"}:
        raise ValueError("Only css and js assets are supported in this example.")

    asset_folder = output_folder / category
    asset_folder.mkdir(parents=True, exist_ok=True)
    asset_path = asset_folder / f"{number:03}.{extension}"
    asset_path.write_bytes(content)
    return asset_path
