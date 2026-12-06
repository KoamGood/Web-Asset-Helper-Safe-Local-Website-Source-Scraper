from rich.prompt import Prompt


def ask_action() -> str:
    return Prompt.ask(
        "Choose an action",
        choices=["inspect", "open-folder", "quit"],
        default="inspect",
    )
