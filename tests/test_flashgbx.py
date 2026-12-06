import tempfile
import unittest
from pathlib import Path

from pbg3.flashgbx import FlashGBX, FlashGBXError
from pbg3.saves import BOT_SAVE_SIZE, CART_SAVE_SIZE


FAKE_FLASHGBX = """#!/usr/bin/env python3
import pathlib
import sys

args = sys.argv[1:]
action = args[args.index("--action") + 1]
path = pathlib.Path(args[-1])
if action == "backup-rom":
    path.write_bytes(b"R" * 0x200)
elif action == "backup-save":
    path.write_bytes(b"S" * 0x20010)
elif action == "restore-save":
    path.read_bytes()
elif action == "info":
    print("Cartridge Information:")
"""


class FlashGBXTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.executable = self.root / "flashgbx"
        self.executable.write_text(FAKE_FLASHGBX)
        self.executable.chmod(0o755)
        self.backend = FlashGBX(self.executable, self.root / "data")

    def tearDown(self):
        self.temporary.cleanup()

    def test_backup_rom_creates_artifact(self):
        path = self.root / "rom.gba"
        self.backend.backup_rom(path)
        self.assertEqual(path.stat().st_size, 0x200)

    def test_backup_save_creates_artifact(self):
        path = self.root / "save.sav"
        self.backend.backup_save(path)
        self.assertEqual(path.stat().st_size, 0x20010)

    def test_write_actions_are_refused(self):
        path = self.root / "save.sav"
        path.write_bytes(b"S" * CART_SAVE_SIZE)
        with self.assertRaises(FlashGBXError):
            self.backend._run("restore-save", path, timeout=10)
        with self.assertRaises(FlashGBXError):
            self.backend._run("flash-rom", path, timeout=10)
        with self.assertRaises(FlashGBXError):
            self.backend._run("erase-save", path, timeout=10)

    def test_restore_save_accepts_core_and_rtc_sizes(self):
        core = self.root / "core.sav"
        core.write_bytes(b"C" * CART_SAVE_SIZE)
        self.backend.restore_save(core)

        rtc = self.root / "rtc.sav"
        rtc.write_bytes(b"R" * BOT_SAVE_SIZE)
        self.backend.restore_save(rtc, store_rtc=True)

    def test_restore_save_rejects_wrong_size(self):
        path = self.root / "bad.sav"
        path.write_bytes(b"x" * 100)
        with self.assertRaises(FlashGBXError):
            self.backend.restore_save(path)

    def test_missing_artifact_is_an_error(self):
        executable = self.root / "noop"
        executable.write_text("#!/bin/sh\nexit 0\n")
        executable.chmod(0o755)
        backend = FlashGBX(executable, self.root / "data2")
        with self.assertRaises(FlashGBXError):
            backend.backup_rom(self.root / "rom.gba")


if __name__ == "__main__":
    unittest.main()
