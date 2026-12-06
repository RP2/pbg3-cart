import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from pbg3.cart import CartProfile, set_write_policy, write_profile
from pbg3.save_identity import save_fingerprint
from pbg3.saves import sha256_bytes
from pbg3.write_test import WriteTestError, write_test
from tests.test_cart import make_info, make_save, make_save_with_rtc


def make_profile(data_dir: Path, core: bytes, game_code: str = "BPEE", revision: int = 0) -> CartProfile:
    profile = CartProfile(
        label="emerald",
        created_at="2026-12-06T00:00:00+00:00",
        platform="gba",
        rom_sha1="f" * 40,
        rom_file="Pokemon - Emerald Version (USA, Europe).gba",
        rom_source="cached",
        game_code=game_code,
        game_title="POKEMON EMER",
        game_name="Pokemon Emerald (USA, Europe)",
        maker_code="01",
        revision=revision,
        save_sha256=sha256_bytes(core),
        save_size=len(make_save_with_rtc()),
        has_rtc=True,
        last_synced_sha256=sha256_bytes(core),
        fingerprint=save_fingerprint(core, game_code),
        writable=True,
    )
    write_profile(profile, data_dir)
    return profile


class FakeWriteBackend:
    def __init__(self, save: bytes, info: str | None = None, corrupt_readback: bool = False):
        self.save = save
        self.info_text = info if info is not None else make_info()
        self.corrupt_readback = corrupt_readback
        self.restore_calls = 0
        self.restored: bytes | None = None

    def info(self):
        return SimpleNamespace(ok=True, stdout=self.info_text, stderr="")

    def backup_save(self, path: Path) -> object:
        path.write_bytes(self.save)
        return SimpleNamespace(ok=True)

    def restore_save(self, path: Path, store_rtc: bool = False) -> object:
        self.restore_calls += 1
        self.restored = path.read_bytes()
        if self.corrupt_readback:
            self.save = b"\x00" * len(make_save_with_rtc())
        else:
            self.save = self.restored + b"\xaa" * 16
        return SimpleNamespace(ok=True)


class WriteTestTests(unittest.TestCase):
    def test_dry_run_backs_up_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            core = make_save()
            make_profile(data_dir, core)
            backend = FakeWriteBackend(make_save_with_rtc())

            result = write_test(data_dir, "emerald", backend, confirm=False)

            self.assertFalse(result.wrote)
            self.assertTrue(result.backup_path.is_file())
            self.assertEqual(result.backup_path.stat().st_size, len(make_save_with_rtc()))
            self.assertEqual(backend.restore_calls, 0)

    def test_confirmed_noop_write_restores_core_and_verifies(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            core = make_save()
            make_profile(data_dir, core)
            backend = FakeWriteBackend(make_save_with_rtc())

            result = write_test(data_dir, "emerald", backend, confirm=True)

            self.assertTrue(result.wrote)
            self.assertEqual(backend.restore_calls, 1)
            self.assertEqual(backend.restored, core)
            self.assertEqual(result.readback_sha256, sha256_bytes(core))

    def test_changed_cart_is_refused_before_write(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            make_profile(data_dir, make_save())
            changed = bytes((byte + 1) & 0xFF for byte in make_save())
            backend = FakeWriteBackend(changed + b"\xaa" * 16)

            with self.assertRaises(WriteTestError):
                write_test(data_dir, "emerald", backend, confirm=True)
            self.assertEqual(backend.restore_calls, 0)
            self.assertTrue(any((data_dir / "carts" / "emerald" / "backups").iterdir()))

    def test_readback_mismatch_is_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            make_profile(data_dir, make_save())
            backend = FakeWriteBackend(make_save_with_rtc(), corrupt_readback=True)

            with self.assertRaises(WriteTestError):
                write_test(data_dir, "emerald", backend, confirm=True)
            self.assertEqual(backend.restore_calls, 1)
            self.assertTrue(any((data_dir / "carts" / "emerald" / "backups").iterdir()))

    def test_confirm_refused_on_read_only_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            make_profile(data_dir, make_save())
            set_write_policy(data_dir, "emerald", False)
            backend = FakeWriteBackend(make_save_with_rtc())

            with self.assertRaises(WriteTestError):
                write_test(data_dir, "emerald", backend, confirm=True)
            self.assertEqual(backend.restore_calls, 0)

    def test_wrong_cart_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            make_profile(data_dir, make_save())
            other = make_info(game_code="BPRE", game_name="Pokemon FireRed (USA, Europe)")
            backend = FakeWriteBackend(make_save_with_rtc(), info=other)

            with self.assertRaises(WriteTestError):
                write_test(data_dir, "emerald", backend, confirm=True)
            self.assertEqual(backend.restore_calls, 0)


if __name__ == "__main__":
    unittest.main()
