from rich.console import Console
from rich.table import Table


def show_asset_table(console: Console, urls: list[str]) -> None:
    table = Table(title="Discovered assets")
    table.add_column("#", justify="right")
    table.add_column("URL", overflow="fold")
    for number, url in enumerate(urls, start=1):
        table.add_row(str(number), url)
    console.print(table)
