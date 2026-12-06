import typer

app = typer.Typer(no_args_is_help=True)
assets_app = typer.Typer(no_args_is_help=True)
app.add_typer(assets_app, name="assets")


@app.command()
def inspect(url: str) -> None:
    typer.echo(f"Inspect one page: {url}")


@assets_app.command("list")
def list_assets(folder: str) -> None:
    typer.echo(f"List saved assets in: {folder}")


# Example command shapes: app inspect URL, or app assets list FOLDER.
