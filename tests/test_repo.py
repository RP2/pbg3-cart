import subprocess
import sys
import unittest
from pathlib import Path


class RepositoryHygieneTests(unittest.TestCase):
    def test_no_tracked_symlinks(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            ["git", "ls-files", "-s"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        )
        symlinks = [line for line in result.stdout.splitlines() if line.startswith("120000 ")]
        self.assertEqual(symlinks, [], "tracked symlinks are not allowed")

    def test_entrypoint_runs(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run(
            [sys.executable, "pbg3.py", "version"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("pbg3", result.stdout)

    def test_checkpoint_plugin_compiles(self):
        root = Path(__file__).resolve().parents[1]
        for plugin in ("plugins/pbg3_save_and_quit.py", "plugins/pbg3_pause_on_hit.py"):
            result = subprocess.run(
                [sys.executable, "-m", "py_compile", plugin],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
