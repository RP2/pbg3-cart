import json
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from pbg3.bot import (
    BotError,
    BotProfile,
    BotRun,
    free_port,
    launch_bot,
    launch_settings,
    prepare_bot_profile,
    stop_bot,
    wait_for_fps,
    wait_for_http,
)
from pbg3.cart import load_profile
from pbg3.config import Config
from pbg3.saves import BOT_SAVE_SIZE, CART_SAVE_SIZE
from tests.test_cart import make_save_with_rtc
from tests.test_rom import make_rom
from tests.test_write_test import make_profile


def make_config(root: Path) -> tuple[Config, Path, Path]:
    bot = root / "pokebot"
    (bot / "profiles").mkdir(parents=True)
    (bot / "roms").mkdir()
    (bot / ".venv" / "bin").mkdir(parents=True)
    (bot / "pokebot.py").write_text("")
    (bot / ".venv" / "bin" / "python").write_text("")
    (bot / "roms" / "Pokemon - Emerald Version (USA, Europe).gba").write_bytes(make_rom())

    data_dir = root / "data"
    make_profile(data_dir, make_save_with_rtc()[:0x20000])
    cart_dir = data_dir / "carts" / "emerald"
    cart_dir.mkdir(parents=True, exist_ok=True)
    (cart_dir / "cart-save.sav").write_bytes(make_save_with_rtc())

    config = Config(
        flashgbx=None,
        pokebot=bot,
        config_path=root / "config.toml",
        data_dir=data_dir,
    )
    return config, bot, data_dir


class ProfilePreparationTests(unittest.TestCase):
    def test_prepares_metadata_save_and_http(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, bot, _ = make_config(root)
            profile = prepare_bot_profile(config, load_profile(config.data_dir, "emerald"))

            self.assertEqual(profile.name, "pbg3-emerald")
            metadata = (profile.path / "metadata.yml").read_text()
            self.assertIn("game_code: BPE", metadata)
            self.assertIn("language: E", metadata)
            self.assertEqual(
                (profile.path / "current_save.sav").read_bytes(),
                make_save_with_rtc(),
            )
            http = (profile.path / "http.yml").read_text()
            self.assertIn("enable: true", http)
            self.assertIn(f"port: {profile.http_port}", http)
            self.assertEqual(profile.http_port, 0) if False else None
            self.assertGreater(profile.http_port, 0)
            self.assertTrue((bot / "plugins" / "pbg3_save_and_quit.py").is_file())
            self.assertTrue((bot / "plugins" / "pbg3_pause_on_hit.py").is_file())
            source = Path(__file__).resolve().parents[1] / "plugins" / "pbg3_custom_catch_filters.py"
            self.assertEqual(
                (profile.path / "customcatchfilters.py").read_bytes(), source.read_bytes()
            )

    def test_prepare_appends_empty_trailer_for_non_rtc_cart(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, _, data_dir = make_config(root)
            core = make_save_with_rtc()[:CART_SAVE_SIZE]
            (data_dir / "carts" / "emerald" / "cart-save.sav").write_bytes(core)

            profile = prepare_bot_profile(config, load_profile(config.data_dir, "emerald"))

            current = (profile.path / "current_save.sav").read_bytes()
            self.assertEqual(len(current), BOT_SAVE_SIZE)
            self.assertEqual(current, core + b"\x00" * (BOT_SAVE_SIZE - CART_SAVE_SIZE))

    def test_custom_catch_filters_are_updated_on_existing_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, _, _ = make_config(root)
            profile = load_profile(config.data_dir, "emerald")
            target = config.pokebot / "profiles" / "pbg3-emerald"
            target.mkdir(parents=True)
            (target / "customcatchfilters.py").write_text("old filter")

            prepare_bot_profile(config, profile)

            source = Path(__file__).resolve().parents[1] / "plugins" / "pbg3_custom_catch_filters.py"
            self.assertEqual(
                (target / "customcatchfilters.py").read_bytes(), source.read_bytes()
            )

    def test_existing_state_and_save_are_archived(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, _, _ = make_config(root)
            profile = load_profile(config.data_dir, "emerald")
            target = config.pokebot / "profiles" / "pbg3-emerald"
            target.mkdir(parents=True)
            (target / "current_state.ss1").write_bytes(b"old state")
            (target / "current_save.sav").write_bytes(b"old save")

            prepare_bot_profile(config, profile)

            archived = sorted((target / "archived").iterdir())
            self.assertEqual(len(archived), 2)
            self.assertEqual((target / "current_save.sav").read_bytes(), make_save_with_rtc())

    def test_missing_rom_is_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, bot, _ = make_config(root)
            (bot / "roms" / "Pokemon - Emerald Version (USA, Europe).gba").unlink()

            with self.assertRaises(BotError):
                prepare_bot_profile(config, load_profile(config.data_dir, "emerald"))


class LaunchEnvironmentTests(unittest.TestCase):
    def test_competitive_filter_toggle_is_passed_to_bot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, _, _ = make_config(root)
            bot_profile = BotProfile(
                name="pbg3-emerald",
                path=root / "profile",
                http_port=1234,
                rom_file="rom.gba",
            )
            with patch("pbg3.bot.subprocess.Popen") as popen:
                popen.return_value.stdin = None
                launch_bot(config, bot_profile, competitive_filter=False)
            self.assertEqual(popen.call_args.kwargs["env"]["PBG3_COMPETITIVE_FILTER"], "0")
            with patch("pbg3.bot.subprocess.Popen") as popen:
                popen.return_value.stdin = None
                launch_bot(config, bot_profile, competitive_filter=True)
            self.assertEqual(popen.call_args.kwargs["env"]["PBG3_COMPETITIVE_FILTER"], "1")
            with patch("pbg3.bot.subprocess.Popen") as popen:
                popen.return_value.stdin = None
                launch_bot(config, bot_profile)
            env = popen.call_args.kwargs["env"]
            self.assertEqual(env["PBG3_COMPETITIVE_FILTER"], "0")
            self.assertEqual(env["PBG3_PAUSE_ON_HIT"], "1")
            self.assertIn("PBG3_HIT_MARKER", env)
            with patch("pbg3.bot.subprocess.Popen") as popen:
                popen.return_value.stdin = None
                launch_bot(config, bot_profile, pause_on_hit=False)
            self.assertEqual(popen.call_args.kwargs["env"]["PBG3_PAUSE_ON_HIT"], "0")
            self.assertNotIn("PBG3_HIT_MARKER", popen.call_args.kwargs["env"])


class LaunchSettingsTests(unittest.TestCase):
    def test_manual_defaults_to_1x_and_video(self):
        self.assertEqual(launch_settings("Manual", None), (1, True))

    def test_hunt_defaults_to_unthrottled_and_no_video(self):
        self.assertEqual(launch_settings("Starters", None), (0, False))

    def test_explicit_speed_overrides_manual(self):
        self.assertEqual(launch_settings("Manual", 0), (0, True))

    def test_explicit_speed_overrides_hunt(self):
        self.assertEqual(launch_settings("Starters", 4), (4, False))


class HttpHealthTests(unittest.TestCase):
    def test_wait_for_fps_waits_for_real_sample(self):
        class Handler(BaseHTTPRequestHandler):
            count = 0

            def do_GET(self):
                Handler.count += 1
                fps = 60 if Handler.count > 1 else 0
                body = json.dumps({"bot_mode": "Manual", "current_fps": fps}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            data = wait_for_fps(server.server_address[1], {"current_fps": 0}, timeout=2)
            self.assertEqual(data["current_fps"], 60)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_wait_for_http_reads_emulator(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = json.dumps({"bot_mode": "Manual", "current_fps": 60}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            class FakeProcess:
                def poll(self):
                    return None

            bot_profile = BotProfile(
                name="pbg3-emerald",
                path=Path("."),
                http_port=server.server_address[1],
                rom_file="rom.gba",
            )
            run = BotRun(process=FakeProcess(), profile=bot_profile, log_path=Path("/dev/null"))
            data = wait_for_http(run, timeout=5)
            self.assertEqual(data["bot_mode"], "Manual")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_stop_bot_terminates_process(self):
        process = subprocess.Popen(["sleep", "60"], start_new_session=True)
        bot_profile = BotProfile(
            name="pbg3-emerald",
            path=Path("."),
            http_port=free_port(),
            rom_file="rom.gba",
        )
        run = BotRun(process=process, profile=bot_profile, log_path=Path("/dev/null"))
        stop_bot(run, timeout=5)
        self.assertIsNotNone(process.poll())


if __name__ == "__main__":
    unittest.main()
