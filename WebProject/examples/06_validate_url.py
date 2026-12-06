from urllib.parse import urlsplit


def validate_http_url(value: str) -> str:
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise ValueError("Expected a complete http:// or https:// URL.")
    return value
