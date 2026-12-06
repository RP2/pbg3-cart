import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from pbg3.cli import main
from pbg3.config import Config
from pbg3.doctor import exit_code, run_checks
from pbg3.tools import udev_rule


def make_fake_tools(root: Path) -> tuple[Path, Path]:
    flashgbx = root / "FlashGBX.AppImage"
    flashgbx.write_text("#!/bin/sh\necho 'FlashGBX v9.9.9'\n")
    flashgbx.chmod(0o755)

    pokebot = root / "pokebot"
    (pokebot / ".venv" / "bin").mkdir(parents=True)
    (pokebot / "pokebot.py").write_text("")
    python = pokebot / ".venv" / "bin" / "python"
    python.write_text("#!/bin/sh\necho 'PokéBot Gen3 9.9.9'\n")
    python.chmod(0o755)
    return flashgbx, pokebot


class CliTests(unittest.TestCase):
    def test_version_prints_version(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(main(["version"]), 0)
        self.assertIn("pbg3 0.0.0", buffer.getvalue())

    def test_init_and_doctor_with_fake_tools(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "config.toml"
            flashgbx, pokebot = make_fake_tools(root)

            with redirect_stdout(io.StringIO()):
                result = main(
                    [
                        "--config",
                        str(config_path),
                        "init",
                        "--flashgbx",
                        str(flashgbx),
                        "--pokebot",
                        str(pokebot),
                    ]
                )
            self.assertEqual(result, 0)
            self.assertTrue(config_path.is_file())

            with patch("pbg3.doctor.find_serial_devices", return_value=[]):
                buffer = io.StringIO()
                with redirect_stdout(buffer):
                    result = main(["--config", str(config_path), "doctor"])
            self.assertEqual(result, 0)
            self.assertIn("[ok] FlashGBX", buffer.getvalue())
            self.assertIn("[ok] pokebot", buffer.getvalue())

    def test_init_refuses_existing_config_without_force(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "config.toml"
            config_path.write_text("")
            flashgbx, pokebot = make_fake_tools(root)
            with redirect_stdout(io.StringIO()):
                result = main(
                    [
                        "--config",
                        str(config_path),
                        "init",
                        "--flashgbx",
                        str(flashgbx),
                        "--pokebot",
                        str(pokebot),
                    ]
                )
            self.assertEqual(result, 2)

    def test_keyboard_interrupt_returns_130(self):
        error = io.StringIO()
        with patch("pbg3.cli.cmd_add", side_effect=KeyboardInterrupt()), redirect_stderr(error):
            result = main(["add", "emerald"])
        self.assertEqual(result, 130)
        self.assertIn("cartridge untouched", error.getvalue())

    def test_no_command_without_tty_prints_help(self):
        output = io.StringIO()
        with patch("sys.stdin.isatty", return_value=False), patch(
            "sys.stdout.isatty", return_value=False
        ), redirect_stdout(output):
            result = main([])
        self.assertEqual(result, 2)
        self.assertIn("usage:", output.getvalue())


class DoctorTests(unittest.TestCase):
    def test_missing_tools_are_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config(
                flashgbx=None,
                pokebot=None,
                config_path=Path(directory) / "config.toml",
                data_dir=Path(directory) / "data",
            )
            with patch("pbg3.doctor.find_serial_devices", return_value=[]):
                checks = run_checks(config)
        self.assertEqual(exit_code(checks), 1)
        self.assertTrue(any(check.label == "FlashGBX" and check.status == "fail" for check in checks))

    def test_udev_rule_uses_uaccess(self):
        self.assertEqual(
            udev_rule("1a86", "7523"),
            'SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", ATTRS{idProduct}=="7523", TAG+="uaccess"',
        )


if __name__ == "__main__":
    unittest.main()
