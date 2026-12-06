from pathlib import Path


def prepare_output(root: Path) -> dict[str, Path]:
    folders = {
        "pages": root / "pages",
        "css": root / "css",
        "js": root / "js",
    }
    for folder in folders.values():
        folder.mkdir(parents=True, exist_ok=True)
    return folders
