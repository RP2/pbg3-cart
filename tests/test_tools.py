import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pbg3.tools import pokebot_environment, probe_pokebot


class PokebotEnvironmentTests(unittest.TestCase):
    def test_prepends_bot_local_mgba_library_dir(self):
        with tempfile.TemporaryDirectory() as directory:
            bot = Path(directory)
            library_dir = bot / "mgba"
            library_dir.mkdir()
            with patch.dict(os.environ, {"LD_LIBRARY_PATH": "/existing/lib"}, clear=False):
                environment = pokebot_environment(bot)
            self.assertEqual(
                environment["LD_LIBRARY_PATH"],
                f"{library_dir}{os.pathsep}/existing/lib",
            )

    def test_no_local_dir_leaves_library_path_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            bot = Path(directory)
            with patch.dict(os.environ, {"LD_LIBRARY_PATH": "/existing/lib"}, clear=False):
                environment = pokebot_environment(bot)
            self.assertEqual(environment["LD_LIBRARY_PATH"], "/existing/lib")


class PokebotProbeTests(unittest.TestCase):
    def test_probe_reports_root_cause_on_import_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            bot = Path(directory)
            (bot / "pokebot.py").write_text("")
            python = bot / ".venv" / "bin" / "python"
            python.parent.mkdir(parents=True)
            python.write_text(
                "#!/bin/sh\n"
                "echo 'Traceback (most recent call last):' >&2\n"
                "echo 'ImportError: libmgba.so.0.10: cannot open shared object file' >&2\n"
                "exit 1\n"
            )
            python.chmod(0o755)

            result = probe_pokebot(bot)

            self.assertFalse(result.ok)
            self.assertIn("ImportError: libmgba.so.0.10", result.detail)


if __name__ == "__main__":
    unittest.main()
