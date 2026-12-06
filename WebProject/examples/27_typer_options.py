from pathlib import Path

import typer

app = typer.Typer()


@app.command()
def inspect(
    url: str,
    output: Path = typer.Option(Path("downloads"), "--output", "-o"),
    max_assets: int = typer.Option(20, min=0, max=100),
) -> None:
    """Example: py Main.py inspect URL --output downloads --max-assets 10"""
    typer.echo(f"URL: {url}; output: {output}; asset limit: {max_assets}")
