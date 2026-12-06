import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from pbg3.tui import _choose_mode


class ModeMenuTests(unittest.TestCase):
    def test_enter_selects_manual(self):
        with patch("builtins.input", return_value=""), redirect_stdout(io.StringIO()):
            self.assertEqual(_choose_mode(), "Manual")

    def test_number_selects_starters(self):
        with patch("builtins.input", return_value="2"), redirect_stdout(io.StringIO()):
            self.assertEqual(_choose_mode(), "Starters")

    def test_custom_mode(self):
        with patch("builtins.input", side_effect=["10", "Fishing"]), redirect_stdout(
            io.StringIO()
        ):
            self.assertEqual(_choose_mode(), "Fishing")

    def test_typed_mode_is_used(self):
        with patch(
            "builtins.input", return_value="Static Soft Resets"
        ), redirect_stdout(io.StringIO()):
            self.assertEqual(_choose_mode(), "Static Soft Resets")

    def test_invalid_number_reprompts(self):
        with patch("builtins.input", side_effect=["99", "1"]), redirect_stdout(io.StringIO()):
            self.assertEqual(_choose_mode(), "Manual")


if __name__ == "__main__":
    unittest.main()
