import httpx
import typer
from rich.console import Console


def report_http_error(console: Console, error: httpx.HTTPStatusError) -> None:
    status = error.response.status_code
    console.print(f"[red]The server returned HTTP {status}.[/red]")
    raise typer.Exit(code=1) from error
