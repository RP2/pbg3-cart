import subprocess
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


if __name__ == "__main__":
    unittest.main()
