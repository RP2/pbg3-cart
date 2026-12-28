import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from pbg3.rtc import rtc_trailer_from_datetime
from pbg3.cart import set_write_policy
from pbg3.saves import BOT_SAVE_SIZE, sha256_bytes
from pbg3.sync import (
    SyncError,
    clear_pending_sync,
    latest_snapshot,
    load_pending_sync,
    prune_rolling,
    record_pending_sync,
    stable_snapshot,
    sync_snapshot,
)
from tests.test_cart import make_save
from tests.save_factory import make_core
from tests.test_write_test import make_profile
from datetime import datetime


class FakeSyncBackend:
    def __init__(self, cart_save: bytes, corrupt_readback: bool = False):
        self.cart_save = cart_save
        self.corrupt_readback = corrupt_readback
        self.restore_calls = 0

    def backup_save(self, path: Path) -> object:
        path.write_bytes(self.cart_save)
        return SimpleNamespace(ok=True)

    def restore_save(self, path: Path, store_rtc: bool = False) -> object:
        self.restore_calls += 1
        data = path.read_bytes()
        if self.corrupt_readback:
            self.cart_save = b"\x00" * len(self.cart_save)
        else:
            self.cart_save = data + rtc_trailer_from_datetime(datetime.now())
        return SimpleNamespace(ok=True)


def make_cart_save(core: bytes, marker: int = 0x11) -> bytes:
    return core + bytes([marker]) * 16


class SyncPolicyTests(unittest.TestCase):
    def test_stable_snapshot_returns_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save.sav"
            path.write_bytes(b"snapshot")
            self.assertEqual(stable_snapshot(path, stable_seconds=0.05), b"snapshot")

    def test_prune_rolling_keeps_latest_and_prewrite(self):
        with tempfile.TemporaryDirectory() as directory:
            backups = Path(directory)
            for index in range(12):
                (backups / f"rolling-{index:02d}.sav").write_bytes(b"r")
            pre = backups / "pre-write-000.sav"
            pre.write_bytes(b"p")

            removed = prune_rolling(backups, keep=10)

            self.assertEqual(len(removed), 2)
            self.assertEqual(len(list(backups.glob("rolling-*.sav"))), 10)
            self.assertTrue(pre.exists())

    def test_latest_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            saves = Path(directory)
            old = saves / "old.sav"
            new = saves / "new.sav"
            old.write_bytes(b"old")
            new.write_bytes(b"new")
            future = time.time() + 10
            import os

            os.utime(new, (future, future))
            self.assertEqual(latest_snapshot(saves), new)
            self.assertIsNone(latest_snapshot(saves / "missing"))

    def test_pending_sync_marker_round_trip_and_clear(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            snapshot = root / "snapshot.sav"
            snapshot.write_bytes(b"save")
            (data_dir / "carts" / "emerald").mkdir(parents=True)

            path = record_pending_sync(data_dir, "emerald", snapshot)
            self.assertTrue(path.is_file())
            self.assertEqual(load_pending_sync(data_dir, "emerald"), snapshot.resolve())

            clear_pending_sync(data_dir, "emerald")
            self.assertIsNone(load_pending_sync(data_dir, "emerald"))

    def test_pending_sync_missing_snapshot_is_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            snapshot = root / "snapshot.sav"
            snapshot.write_bytes(b"save")
            (data_dir / "carts" / "emerald").mkdir(parents=True)
            record_pending_sync(data_dir, "emerald", snapshot)
            snapshot.unlink()

            self.assertIsNone(load_pending_sync(data_dir, "emerald"))

    def test_latest_snapshot_can_exclude_existing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            saves = Path(directory)
            old = saves / "old.sav"
            new = saves / "new.sav"
            old.write_bytes(b"old")
            new.write_bytes(b"new")
            future = time.time() + 10
            import os

            os.utime(old, (future, future))
            self.assertEqual(latest_snapshot(saves, exclude={"old.sav"}), new)
            self.assertIsNone(latest_snapshot(saves, exclude={"old.sav", "new.sav"}))


class SyncSnapshotTests(unittest.TestCase):
    def test_success_updates_profile_and_backups(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            old_core = make_save()
            make_profile(data_dir, old_core)
            (data_dir / "carts" / "emerald" / "cart-save.sav").write_bytes(
                make_cart_save(old_core)
            )

            new_core = make_core(save_index=2)
            snapshot = root / "snapshot.sav"
            snapshot.write_bytes(make_cart_save(new_core, 0x22))
            backend = FakeSyncBackend(make_cart_save(old_core))

            result = sync_snapshot(
                data_dir, "emerald", backend, snapshot, stable_seconds=0.05
            )

            self.assertTrue(result.wrote)
            self.assertEqual(backend.restore_calls, 1)
            self.assertEqual(result.core_sha256, sha256_bytes(new_core))
            self.assertTrue(result.pre_write_backup.is_file())
            self.assertTrue(result.rolling_backup.is_file())
            from pbg3.cart import load_profile

            updated = load_profile(data_dir, "emerald")
            self.assertEqual(updated.last_synced_sha256, sha256_bytes(new_core))
            self.assertEqual(updated.save_size, BOT_SAVE_SIZE)
            self.assertTrue(updated.has_rtc)

    def test_noop_when_snapshot_already_synced(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            core = make_save()
            make_profile(data_dir, core)
            (data_dir / "carts" / "emerald" / "cart-save.sav").write_bytes(
                make_cart_save(core)
            )
            snapshot = root / "snapshot.sav"
            snapshot.write_bytes(make_cart_save(core))
            backend = FakeSyncBackend(make_cart_save(core))

            result = sync_snapshot(
                data_dir, "emerald", backend, snapshot, stable_seconds=0.05
            )

            self.assertFalse(result.wrote)
            self.assertEqual(backend.restore_calls, 0)

    def test_changed_cart_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            old_core = make_save()
            make_profile(data_dir, old_core)
            changed_core = make_core(trainer_id=60000)
            snapshot = root / "snapshot.sav"
            snapshot.write_bytes(make_cart_save(make_core(save_index=2)))
            backend = FakeSyncBackend(make_cart_save(changed_core))

            with self.assertRaises(SyncError):
                sync_snapshot(data_dir, "emerald", backend, snapshot, stable_seconds=0.05)
            self.assertEqual(backend.restore_calls, 0)
            self.assertTrue(any((data_dir / "carts" / "emerald" / "backups").iterdir()))

    def test_readback_mismatch_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            old_core = make_save()
            make_profile(data_dir, old_core)
            (data_dir / "carts" / "emerald" / "cart-save.sav").write_bytes(
                make_cart_save(old_core)
            )
            new_core = make_core(save_index=2)
            snapshot = root / "snapshot.sav"
            snapshot.write_bytes(make_cart_save(new_core))
            backend = FakeSyncBackend(make_cart_save(old_core), corrupt_readback=True)

            with self.assertRaises(SyncError):
                sync_snapshot(data_dir, "emerald", backend, snapshot, stable_seconds=0.05)
            self.assertEqual(backend.restore_calls, 1)
            self.assertTrue(any((data_dir / "carts" / "emerald" / "backups").iterdir()))

    def test_bad_snapshot_size_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            make_profile(data_dir, make_save())
            snapshot = root / "snapshot.sav"
            snapshot.write_bytes(b"short")

            with self.assertRaises(SyncError):
                sync_snapshot(
                    data_dir,
                    "emerald",
                    FakeSyncBackend(b""),
                    snapshot,
                    stable_seconds=0.05,
                )

    def test_read_only_profile_refuses_sync(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            old_core = make_save()
            make_profile(data_dir, old_core)
            set_write_policy(data_dir, "emerald", False)
            (data_dir / "carts" / "emerald" / "cart-save.sav").write_bytes(
                make_cart_save(old_core)
            )
            new_core = make_core(save_index=2)
            snapshot = root / "snapshot.sav"
            snapshot.write_bytes(make_cart_save(new_core))
            backend = FakeSyncBackend(make_cart_save(old_core))

            with self.assertRaises(SyncError):
                sync_snapshot(data_dir, "emerald", backend, snapshot, stable_seconds=0.05)
            self.assertEqual(backend.restore_calls, 0)

    def test_snapshot_identity_mismatch_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            old_core = make_save()
            make_profile(data_dir, old_core)
            (data_dir / "carts" / "emerald" / "cart-save.sav").write_bytes(
                make_cart_save(old_core)
            )
            other_core = make_core(trainer_id=60000)
            snapshot = root / "snapshot.sav"
            snapshot.write_bytes(make_cart_save(other_core))
            backend = FakeSyncBackend(make_cart_save(old_core))

            with self.assertRaises(SyncError):
                sync_snapshot(data_dir, "emerald", backend, snapshot, stable_seconds=0.05)
            self.assertEqual(backend.restore_calls, 0)
