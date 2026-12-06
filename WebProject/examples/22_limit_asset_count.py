def limit_assets(asset_urls: list[str], maximum: int = 20) -> list[str]:
    if maximum < 0:
        raise ValueError("Maximum must be zero or greater.")
    return asset_urls[:maximum]
