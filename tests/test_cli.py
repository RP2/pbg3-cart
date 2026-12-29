import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from pbg3.bot import BotProfile, BotRun
from pbg3.cli import _handle_hit_pause, main
from pbg3.config import Config
from pbg3.doctor import exit_code, run_checks
from pbg3.sync import SyncError, load_pending_sync, record_pending_sync
from pbg3.tools import udev_rule


class FakeProcess:
    pid = 4242
    returncode = 0

    def poll(self):
        return 0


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

    def test_remove_requires_confirm_and_removes_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            bot = root / "pokebot"
            cart_dir = data / "carts" / "ruby-2"
            cart_dir.mkdir(parents=True)
            (cart_dir / "profile.json").write_text("{}")
            (bot / "profiles" / "pbg3-ruby-2").mkdir(parents=True)
            config_path = root / "config.toml"
            config_path.write_text(f'[paths]\nflashgbx = "/bin/true"\npokebot = "{bot}"\n')

            error = io.StringIO()
            with patch.dict(os.environ, {"PBG3_DATA": str(data)}), redirect_stderr(error):
                self.assertEqual(
                    main(["--config", str(config_path), "remove", "--cart", "ruby-2"]),
                    2,
                )
            self.assertIn("--confirm", error.getvalue())
            self.assertTrue(cart_dir.exists())

            output = io.StringIO()
            with patch.dict(os.environ, {"PBG3_DATA": str(data)}), redirect_stdout(output):
                self.assertEqual(
                    main(
                        [
                            "--config",
                            str(config_path),
                            "remove",
                            "--cart",
                            "ruby-2",
                            "--confirm",
                        ]
                    ),
                    0,
                )
            self.assertFalse(cart_dir.exists())
            self.assertFalse((bot / "profiles" / "pbg3-ruby-2").exists())
            self.assertIn("cartridge untouched", output.getvalue())

    def test_remove_refuses_active_session_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            cart_dir = data / "carts" / "ruby"
            cart_dir.mkdir(parents=True)
            config_path = root / "config.toml"
            config_path.write_text('[paths]\npokebot = "/bin/false"\n')
            state = MagicMock(label="ruby", wrapper_pid=123)
            error = io.StringIO()
            with patch.dict(os.environ, {"PBG3_DATA": str(data)}), patch(
                "pbg3.cli.read_state", return_value=state
            ), patch("pbg3.cli.is_pid_alive", return_value=True), redirect_stderr(error):
                result = main(
                    ["--config", str(config_path), "remove", "--cart", "ruby", "--confirm"]
                )
            self.assertEqual(result, 1)
            self.assertIn("active session", error.getvalue())
            self.assertTrue(cart_dir.is_dir())


class RunFinalSyncTests(unittest.TestCase):
    def _run(
        self,
        root: Path,
        create_new_snapshot: bool = False,
        *,
        pending_snapshot: bool = False,
        sync_side_effect=None,
    ):
        saves = root / "saves"
        saves.mkdir()
        (saves / "old.sav").write_bytes(b"old")
        data_dir = root / "data"
        config = Config(
            flashgbx=Path("/bin/true"),
            pokebot=root / "pokebot",
            config_path=root / "config.toml",
            data_dir=data_dir,
        )
        pending = None
        if pending_snapshot:
            pending = saves / "pending.sav"
            pending.write_bytes(b"pending")
            record_pending_sync(data_dir, "ruby", pending)
        bot_profile = BotProfile(
            name="pbg3-ruby",
            path=root,
            http_port=1234,
            rom_file="Pokemon - Ruby Version (USA, Europe).gba",
        )

        def launch(*args, **kwargs):
            if create_new_snapshot:
                (saves / "new.sav").write_bytes(b"new")
            return BotRun(
                process=FakeProcess(),
                profile=bot_profile,
                log_path=root / "bot.log",
            )

        emulator = {"bot_mode": "Manual", "current_fps": 60, "game": {"name": "Pokemon Ruby"}}
        output = io.StringIO()
        with patch("pbg3.cli.load_config", return_value=config), patch(
            "pbg3.cli.FlashGBX"
        ), patch(
            "pbg3.cli.refresh_profile_from_cart",
            return_value=SimpleNamespace(
                label="ruby",
                writable=True,
                competitive_filter=True,
                pause_on_hit=False,
            ),
        ), patch("pbg3.cli.prepare_bot_profile", return_value=bot_profile), patch(
            "pbg3.cli.launch_bot", side_effect=launch
        ), patch("pbg3.cli.wait_for_http", return_value=emulator), patch(
            "pbg3.cli.wait_for_fps", return_value=emulator
        ), patch("pbg3.cli.LiveStats"), patch("pbg3.cli.signal.signal"), patch(
            "pbg3.cli.sync_snapshot"
        ) as sync, redirect_stdout(output):
            sync.return_value = SimpleNamespace(wrote=True, core_sha256="a" * 64)
            if sync_side_effect is not None:
                sync.side_effect = sync_side_effect
            result = main(
                ["--config", str(config.config_path), "run", "--cart", "ruby", "--mode", "Manual"]
            )
        return result, sync, output.getvalue(), saves, pending, data_dir

    def test_does_not_sync_preexisting_snapshot_from_earlier_session(self):
        with tempfile.TemporaryDirectory() as directory:
            result, sync, output, _, _, _ = self._run(Path(directory))
        self.assertEqual(result, 0)
        sync.assert_not_called()
        self.assertIn("no new in-game save", output)

    def test_syncs_new_snapshot_created_during_session(self):
        with tempfile.TemporaryDirectory() as directory:
            result, sync, _, saves, _, _ = self._run(
                Path(directory), create_new_snapshot=True
            )
        self.assertEqual(result, 0)
        sync.assert_called_once()
        self.assertEqual(sync.call_args.args[3], saves / "new.sav")

    def test_run_recovers_pending_snapshot_before_start(self):
        with tempfile.TemporaryDirectory() as directory:
            result, sync, output, _, pending, data_dir = self._run(
                Path(directory), pending_snapshot=True
            )
        self.assertEqual(result, 0)
        sync.assert_called_once()
        self.assertEqual(sync.call_args.args[3], pending)
        self.assertIn("[pending sync] synced pending.sav", output)
        self.assertIsNone(load_pending_sync(data_dir, "ruby"))

    def test_failed_final_sync_remembers_pending_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            result, sync, output, saves, _, data_dir = self._run(
                Path(directory),
                create_new_snapshot=True,
                sync_side_effect=SyncError("cartridge disconnected"),
            )
            pending = load_pending_sync(data_dir, "ruby")
        self.assertEqual(result, 0)
        sync.assert_called_once()
        self.assertEqual(pending, saves / "new.sav")
        self.assertIn("unsynced snapshot remembered", output)


class HitPauseTests(unittest.TestCase):
    def test_hit_pause_prints_stats_and_resumes_process(self):
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "hit.json"
            marker.write_text(
                json.dumps(
                    {
                        "value": "CustomFilterMatch",
                        "matching_custom_catch_filters": "Competitive Latios",
                        "pokemon": {
                            "species": {"name": "Latios"},
                            "nature": {"name": "Timid"},
                            "ability": {"name": "Levitate"},
                            "ivs": {"hp": 31, "attack": 30, "defence": 31, "special_attack": 31, "special_defence": 30, "speed": 31},
                        },
                    }
                )
            )
            bot_profile = BotProfile(
                name="pbg3-ruby",
                path=Path(directory),
                http_port=1234,
                rom_file="rom.gba",
            )
            bot_run = BotRun(
                process=FakeProcess(),
                profile=bot_profile,
                log_path=Path(directory) / "bot.log",
                hit_marker=marker,
            )
            output = io.StringIO()
            with patch("builtins.input", return_value=""), patch(
                "os.kill"
            ) as kill, redirect_stdout(output):
                self.assertTrue(_handle_hit_pause(bot_run))
            self.assertFalse(marker.exists())
            self.assertIn("[HIT] Latios", output.getvalue())
            self.assertIn("Emulator paused on hit", output.getvalue())
            kill.assert_called_once()
            self.assertEqual(kill.call_args.args[0], 4242)

    def test_hit_pause_ctrl_c_stops_after_resuming(self):
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "hit.json"
            marker.write_text("{}")
            bot_profile = BotProfile(
                name="pbg3-ruby",
                path=Path(directory),
                http_port=1234,
                rom_file="rom.gba",
            )
            bot_run = BotRun(
                process=FakeProcess(),
                profile=bot_profile,
                log_path=Path(directory) / "bot.log",
                hit_marker=marker,
            )
            with patch("builtins.input", side_effect=KeyboardInterrupt()), patch(
                "os.kill"
            ) as kill, redirect_stdout(io.StringIO()):
                self.assertFalse(_handle_hit_pause(bot_run))
            self.assertFalse(marker.exists())
            kill.assert_called_once()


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
