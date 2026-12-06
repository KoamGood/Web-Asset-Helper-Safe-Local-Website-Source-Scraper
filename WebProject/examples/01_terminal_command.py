import typer
from rich.console import Console

app = typer.Typer()
console = Console()


@app.command()
def inspect(url: str) -> None:
    """Accept a URL from the terminal."""
    console.print(f"URL to inspect: {url}")


# In your own entry-point file, call app() under:
# if __name__ == "__main__":
#     app()
