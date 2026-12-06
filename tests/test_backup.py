import tempfile
import unittest
from pathlib import Path

from pbg3.backup import BackupError, backup_cart, validate_restore_source
from pbg3.cart import set_write_policy
from pbg3.saves import sha256_bytes
from tests.save_factory import make_core
from tests.test_cart import make_save, make_save_with_rtc
from tests.test_write_test import make_profile


class FakeBackupBackend:
    def __init__(self, save: bytes):
        self.save = save

    def backup_save(self, path: Path) -> object:
        path.write_bytes(self.save)
        return None


class BackupTests(unittest.TestCase):
    def test_backup_creates_file(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "data"
            make_profile(data_dir, make_save())
            result = backup_cart(data_dir, "emerald", FakeBackupBackend(make_save_with_rtc()))
            self.assertTrue(result.path.is_file())
            self.assertEqual(result.size, len(make_save_with_rtc()))
            self.assertEqual(result.core_sha256, sha256_bytes(make_save()))

    def test_backup_refuses_wrong_save_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "data"
            make_profile(data_dir, make_save())
            with self.assertRaises(BackupError):
                backup_cart(
                    data_dir,
                    "emerald",
                    FakeBackupBackend(make_core(trainer_id=60000)),
                )

    def test_backup_refuses_existing_target(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "data"
            make_profile(data_dir, make_save())
            target = Path(directory) / "existing.sav"
            target.write_bytes(b"x")
            with self.assertRaises(BackupError):
                backup_cart(
                    data_dir,
                    "emerald",
                    FakeBackupBackend(make_save_with_rtc()),
                    out_path=target,
                )


class RestoreSourceTests(unittest.TestCase):
    def test_valid_source(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "data"
            make_profile(data_dir, make_save())
            source = Path(directory) / "source.sav"
            source.write_bytes(make_save_with_rtc())
            core = validate_restore_source(data_dir, "emerald", source)
            self.assertEqual(core, make_save())

    def test_wrong_identity_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "data"
            make_profile(data_dir, make_save())
            source = Path(directory) / "source.sav"
            source.write_bytes(make_core(trainer_id=60000) + b"\xaa" * 16)
            with self.assertRaises(BackupError):
                validate_restore_source(data_dir, "emerald", source)

    def test_read_only_profile_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "data"
            make_profile(data_dir, make_save())
            set_write_policy(data_dir, "emerald", False)
            source = Path(directory) / "source.sav"
            source.write_bytes(make_save_with_rtc())
            with self.assertRaises(BackupError):
                validate_restore_source(data_dir, "emerald", source)


if __name__ == "__main__":
    unittest.main()
