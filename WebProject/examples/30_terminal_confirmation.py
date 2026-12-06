from rich.prompt import Confirm


def should_start_download(asset_count: int) -> bool:
    return Confirm.ask(f"Save up to {asset_count} assets?", default=False)
