import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pbg3.config import ConfigError, load_config, write_config


class ConfigTests(unittest.TestCase):
    def test_write_and_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "config.toml"
            flashgbx = root / "FlashGBX.AppImage"
            pokebot = root / "pokebot"
            flashgbx.write_text("")
            pokebot.mkdir()

            write_config(path, flashgbx, pokebot)
            config = load_config(path)

            self.assertEqual(config.flashgbx, flashgbx)
            self.assertEqual(config.pokebot, pokebot)
            self.assertEqual(config.config_path, path)

    def test_missing_config_uses_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.toml"
            flashgbx = Path(directory) / "FlashGBX.AppImage"
            pokebot = Path(directory) / "pokebot"
            with patch.dict(os.environ, {}, clear=True), patch(
                "pbg3.config.detect_flashgbx", return_value=flashgbx
            ), patch("pbg3.config.detect_pokebot", return_value=pokebot):
                config = load_config(path)
            self.assertEqual(config.flashgbx, flashgbx)
            self.assertEqual(config.pokebot, pokebot)

    def test_environment_overrides_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "config.toml"
            file_flashgbx = root / "file-flashgbx"
            file_pokebot = root / "file-pokebot"
            env_flashgbx = root / "env-flashgbx"
            write_config(path, file_flashgbx, file_pokebot)

            with patch.dict(os.environ, {"PBG3_FLASHGBX": str(env_flashgbx)}):
                config = load_config(path)

            self.assertEqual(config.flashgbx, env_flashgbx)
            self.assertEqual(config.pokebot, file_pokebot)

    def test_invalid_toml_raises(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text("not = [valid")
            with self.assertRaises(ConfigError):
                load_config(path)

    def test_default_data_dir_can_be_overridden(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"PBG3_DATA": directory}):
                config = load_config(Path(directory) / "missing.toml")
            self.assertEqual(config.data_dir, Path(directory))


if __name__ == "__main__":
    unittest.main()
