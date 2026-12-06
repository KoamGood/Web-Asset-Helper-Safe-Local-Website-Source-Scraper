from pathlib import Path


def create_output_folders(root: Path) -> dict[str, Path]:
    folders = {
        "html": root / "pages",
        "css": root / "css",
        "js": root / "js",
    }
    for folder in folders.values():
        folder.mkdir(parents=True, exist_ok=True)
    return folders
