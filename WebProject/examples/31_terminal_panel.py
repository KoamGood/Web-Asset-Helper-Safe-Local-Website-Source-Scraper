from rich.console import Console
from rich.panel import Panel


def show_welcome(console: Console) -> None:
    console.print(
        Panel(
            "Enter a URL you are authorized to inspect.",
            title="Web Asset Helper",
            border_style="blue",
        )
    )
