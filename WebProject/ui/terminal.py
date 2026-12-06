import typer
from rich.align import Align
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress
from rich.prompt import Confirm, Prompt
from rich.table import Table
from rich.text import Text
import httpx

def ask_action() -> str:
    return Prompt.ask(
        "Choose an action",
        choices=["scrape", "search", "open-folder", "quit"],
        default="scrape",
    )

def should_start_download(asset_count: int) -> bool:
    return Confirm.ask(f"Save up to {asset_count} assets?", default=False)

def show_welcome(console: Console) -> None:
    banner = Text()
    banner.append("WEB ASSET HELPER\n", style="bold cyan")
    banner.append("Scrape safely. Search locally. Respect the web.", style="bold white")
    console.print(
        Panel(
            Align.center(banner),
            border_style="cyan",
            padding=(1, 2),
            subtitle="[dim]authorized, public websites only[/dim]",
        )
    )


def show_section(console: Console, title: str, message: str, style: str = "cyan") -> None:
    console.print(
        Panel(
            message,
            title=f"[bold {style}]{title}[/bold {style}]",
            border_style=style,
            padding=(0, 1),
        )
    )

def show_asset_table(console: Console, urls: list[str]) -> None:
    table = Table(title="Discovered assets")
    table.add_column("#", justify="right")
    table.add_column("URL", overflow="fold")
    for number, url in enumerate(urls, start=1):
        table.add_row(str(number), url)
    console.print(table)
    
def report_http_error(console: Console, error: httpx.HTTPStatusError) -> None:
    status = error.response.status_code
    console.print(f"[red]The server returned HTTP {status}.[/red]")
    raise typer.Exit(code=1) from error


def process_urls(urls: list[str]) -> None:
    with Progress() as progress:
        task = progress.add_task("Saving assets", total=len(urls))
        for url in urls:
            print(f"Processing {url}")
            progress.advance(task)


def show_search_results(console: Console, query: str, results: list[dict]) -> None:
    table = Table(title=f'Search results for "{query}"')
    table.add_column("#", justify="right")
    table.add_column("Type")
    table.add_column("Title")
    table.add_column("URL")
    table.add_column("Snippet", overflow="fold")
    for number, result in enumerate(results, start=1):
        table.add_row(
            str(number),
            str(result.get("category", "")),
            str(result.get("title", "")),
            str(result.get("url", "")),
            str(result.get("snippet", "")),
        )
    console.print(table)
