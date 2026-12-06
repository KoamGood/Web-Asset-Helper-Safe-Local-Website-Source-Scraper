import unittest
from unittest.mock import patch

import typer

from Main import menu


class MenuTests(unittest.TestCase):
    def test_menu_handles_scrape_exit_and_returns_to_menu(self) -> None:
        with (
            patch("Main.terminal.show_welcome"),
            patch("Main.terminal.ask_action", side_effect=["scrape", "quit"]),
            patch("Main.terminal.Prompt.ask", return_value="example"),
            patch("Main.scrape", side_effect=typer.Exit(code=2)),
        ):
            menu()


if __name__ == "__main__":
    unittest.main()
