import typer
from rich.console import Console

app = typer.Typer(no_args_is_help=True)
console = Console()


@app.command()
def inspect(url: str) -> None:
    """Entry point: validate input, call project functions, report results."""
    console.print(f"Ready to inspect: {url}")
    # Call your fetch, parse, and save functions here.


if __name__ == "__main__":
    app()
