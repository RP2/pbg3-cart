import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from pbg3.tui import _advanced_menu, _choose_mode, _run, run_tui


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


class RunMenuTests(unittest.TestCase):
    def test_failed_run_pauses_before_redrawing_menu(self):
        with patch("pbg3.tui._one_round", side_effect=["5", "q"]), patch(
            "pbg3.tui._menu_text", return_value=("/tmp", "")
        ), patch("pbg3.tui.load_config", return_value=MagicMock(data_dir="/tmp")), patch(
            "pbg3.tui._choose_profile", return_value="ruby"
        ), patch("pbg3.tui._choose_mode", return_value="Manual"), patch(
            "pbg3.tui._start_run", return_value=1
        ), patch("pbg3.tui._pause") as pause, redirect_stdout(io.StringIO()):
            self.assertEqual(run_tui(), 0)
        pause.assert_called_once()

    def test_clean_run_does_not_pause(self):
        with patch("pbg3.tui._one_round", side_effect=["5", "q"]), patch(
            "pbg3.tui._menu_text", return_value=("/tmp", "")
        ), patch("pbg3.tui.load_config", return_value=MagicMock(data_dir="/tmp")), patch(
            "pbg3.tui._choose_profile", return_value="ruby"
        ), patch("pbg3.tui._choose_mode", return_value="Manual"), patch(
            "pbg3.tui._start_run", return_value=0
        ), patch("pbg3.tui._pause") as pause, redirect_stdout(io.StringIO()):
            self.assertEqual(run_tui(), 0)
        pause.assert_not_called()

    def test_advanced_menu_removes_cart_after_typing_label(self):
        with patch("builtins.input", side_effect=["2", "ruby-2", "b"]), patch(
            "pbg3.tui._choose_profile", return_value="ruby-2"
        ), patch("pbg3.tui._run") as run, patch("pbg3.tui._pause"), redirect_stdout(
            io.StringIO()
        ):
            _advanced_menu(Path("/tmp"))
        run.assert_called_once_with("remove", "--cart", "ruby-2", "--confirm")

    def test_advanced_menu_wrong_confirmation_does_not_remove(self):
        with patch("builtins.input", side_effect=["2", "ruby", "b"]), patch(
            "pbg3.tui._choose_profile", return_value="ruby-2"
        ), patch("pbg3.tui._run") as run, patch("pbg3.tui._pause"), redirect_stdout(
            io.StringIO()
        ):
            _advanced_menu(Path("/tmp"))
        run.assert_not_called()

    def test_advanced_menu_toggles_competitive_filter(self):
        with patch("builtins.input", side_effect=["3", "b"]), patch(
            "pbg3.tui._choose_profile", return_value="ruby"
        ), patch(
            "pbg3.tui.load_profile",
            return_value=SimpleNamespace(competitive_filter=True),
        ), patch("pbg3.tui._run") as run, patch(
            "pbg3.tui._pause"
        ), redirect_stdout(io.StringIO()):
            _advanced_menu(Path("/tmp"))
        run.assert_called_once_with("catch-filter", "--cart", "ruby", "--off")

    def test_advanced_menu_toggles_pause_on_hit(self):
        with patch("builtins.input", side_effect=["4", "b"]), patch(
            "pbg3.tui._choose_profile", return_value="ruby"
        ), patch(
            "pbg3.tui.load_profile",
            return_value=SimpleNamespace(pause_on_hit=True),
        ), patch("pbg3.tui._run") as run, patch(
            "pbg3.tui._pause"
        ), redirect_stdout(io.StringIO()):
            _advanced_menu(Path("/tmp"))
        run.assert_called_once_with("pause-on-hit", "--cart", "ruby", "--off")

    def test_advanced_menu_keeps_write_test(self):
        with patch("builtins.input", side_effect=["1", "WRITE", "b"]), patch(
            "pbg3.tui._choose_profile", return_value="ruby"
        ), patch("pbg3.tui._run") as run, patch("pbg3.tui._pause"), redirect_stdout(
            io.StringIO()
        ):
            _advanced_menu(Path("/tmp"))
        run.assert_called_once_with("write-test", "--cart", "ruby", "--confirm")

    def test_main_menu_opens_advanced_submenu(self):
        with patch("pbg3.tui._one_round", side_effect=["10", "q"]), patch(
            "pbg3.tui.load_config", return_value=MagicMock(data_dir=Path("/tmp"))
        ), patch("pbg3.tui._advanced_menu") as advanced, redirect_stdout(io.StringIO()):
            self.assertEqual(run_tui(), 0)
        advanced.assert_called_once_with(Path("/tmp"), None)

    def test_run_forwards_custom_config_path(self):
        with patch("pbg3.tui.subprocess.Popen") as popen:
            popen.return_value.wait.return_value = 0
            self.assertEqual(_run("doctor", config_path=Path("/tmp/c.toml")), 0)
        command = popen.call_args.args[0]
        self.assertEqual(command[:4], [command[0], command[1], "--config", "/tmp/c.toml"])
        self.assertEqual(command[-1], "doctor")


if __name__ == "__main__":
    unittest.main()
