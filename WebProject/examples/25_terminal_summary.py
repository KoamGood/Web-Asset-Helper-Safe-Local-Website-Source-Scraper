from rich.console import Console
from rich.table import Table


def show_summary(console: Console, page_url: str, asset_count: int) -> None:
    table = Table(title="Scrape summary")
    table.add_column("Item")
    table.add_column("Value")
    table.add_row("Page", page_url)
    table.add_row("Assets found", str(asset_count))
    console.print(table)
