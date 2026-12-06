import logging
from pathlib import Path


def configure_file_logging(log_folder: Path) -> None:
    log_folder.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=log_folder / "app.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )


# Example use: logging.info("Saved page %s", page_url)
