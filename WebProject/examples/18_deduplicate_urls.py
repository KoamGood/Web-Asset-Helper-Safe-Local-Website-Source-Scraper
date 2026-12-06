def unique_urls(urls: list[str]) -> list[str]:
    """Remove duplicates without changing the original order."""
    return list(dict.fromkeys(urls))
