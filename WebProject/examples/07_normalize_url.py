from urllib.parse import urlsplit, urlunsplit


def normalize_url(url: str) -> str:
    """Normalize scheme/host casing and discard a page fragment."""
    parts = urlsplit(url)
    return urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower(), parts.path, parts.query, "")
    )
