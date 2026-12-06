from pathlib import Path

import httpx


def download_one_asset(
    client: httpx.Client,
    url: str,
    destination: Path,
    max_bytes: int = 2_000_000,
) -> Path:
    response = client.get(url)
    response.raise_for_status()
    if len(response.content) > max_bytes:
        raise ValueError(f"Asset exceeds the {max_bytes}-byte limit.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(response.content)
    return destination
