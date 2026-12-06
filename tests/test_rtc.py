import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

from pbg3.cart import set_write_policy
from pbg3.rtc import (
    RtcError,
    read_rtc_status,
    rtc_from_trailer,
    rtc_trailer_from_datetime,
    set_rtc,
)
from pbg3.saves import BOT_SAVE_SIZE, CART_SAVE_SIZE
from tests.test_cart import make_info, make_save
from tests.test_write_test import make_profile


class FakeRtcBackend:
    def __init__(
        self,
        core: bytes,
        cart_time: datetime,
        game_code: str = "BPEE",
        corrupt_rtc: bool = False,
        core_override: bytes | None = None,
    ):
        self.core = core_override if core_override is not None else core
        self.cart_time = cart_time
        self.game_code = game_code
        self.info_text = make_info(
            game_code=game_code,
            rtc=cart_time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        self.save = self.core + rtc_trailer_from_datetime(cart_time)
        self.restore_calls = 0
        self.last_written: bytes | None = None
        self.corrupt_rtc = corrupt_rtc

    def info(self):
        return SimpleNamespace(ok=True, stdout=self.info_text, stderr="")

    def backup_save(self, path: Path) -> object:
        path.write_bytes(self.save)
        return SimpleNamespace(ok=True)

    def restore_save(self, path: Path, store_rtc: bool = False) -> object:
        self.restore_calls += 1
        data = path.read_bytes()
        self.last_written = data
        if self.corrupt_rtc:
            self.save = data[:CART_SAVE_SIZE] + rtc_trailer_from_datetime(
                datetime(2000, 1, 1, 0, 0, 0)
            )
        else:
            self.save = data
        return SimpleNamespace(ok=True)


class RtcFormatTests(unittest.TestCase):
    def test_trailer_roundtrip(self):
        value = datetime(2026, 12, 6, 19, 30, 45)
        trailer = rtc_trailer_from_datetime(value)
        self.assertEqual(len(trailer), 16)
        self.assertEqual(trailer[7], 0x40)
        self.assertEqual(trailer[3], 0x00)  # Sunday in GBA numbering
        self.assertEqual(rtc_from_trailer(trailer), value)

    def test_invalid_year_is_refused(self):
        with self.assertRaises(ValueError):
            rtc_trailer_from_datetime(datetime(1999, 1, 1))


class RtcStatusTests(unittest.TestCase):
    def test_needs_set_when_far_off(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            core = make_save()
            make_profile(data_dir, core)
            backend = FakeRtcBackend(core, datetime.now() - timedelta(hours=1))

            status = read_rtc_status(data_dir, "emerald", backend)

            self.assertTrue(status.needs_set)
            self.assertGreater(status.delta_seconds, 3000)

    def test_within_tolerance(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            core = make_save()
            make_profile(data_dir, core)
            backend = FakeRtcBackend(core, datetime.now() - timedelta(seconds=60))

            status = read_rtc_status(data_dir, "emerald", backend)

            self.assertFalse(status.needs_set)

    def test_frlg_has_no_rtc(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            core = make_save()
            make_profile(data_dir, core, game_code="BPRE")
            backend = FakeRtcBackend(core, datetime.now(), game_code="BPRE")

            status = read_rtc_status(data_dir, "emerald", backend)

            self.assertFalse(status.has_rtc_game)
            self.assertFalse(status.needs_set)


class RtcWriteTests(unittest.TestCase):
    def test_dry_run_does_not_write(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            core = make_save()
            make_profile(data_dir, core)
            backend = FakeRtcBackend(core, datetime.now() - timedelta(days=1))

            result = set_rtc(data_dir, "emerald", backend, confirm=False)

            self.assertFalse(result.wrote)
            self.assertEqual(backend.restore_calls, 0)

    def test_confirm_writes_rtc_and_keeps_core(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            core = make_save()
            make_profile(data_dir, core)
            backend = FakeRtcBackend(core, datetime.now() - timedelta(days=1))

            result = set_rtc(data_dir, "emerald", backend, confirm=True)

            self.assertTrue(result.wrote)
            self.assertEqual(backend.restore_calls, 1)
            self.assertIsNotNone(backend.last_written)
            assert backend.last_written is not None
            self.assertEqual(len(backend.last_written), BOT_SAVE_SIZE)
            self.assertEqual(backend.last_written[:CART_SAVE_SIZE], core)
            self.assertIsNotNone(result.readback_time)
            assert result.readback_time is not None
            self.assertLessEqual(abs((result.readback_time - result.target_time).total_seconds()), 300)

    def test_frlg_write_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            core = make_save()
            make_profile(data_dir, core, game_code="BPRE")
            backend = FakeRtcBackend(core, datetime.now() - timedelta(days=1), game_code="BPRE")

            with self.assertRaises(RtcError):
                set_rtc(data_dir, "emerald", backend, confirm=True)
            self.assertEqual(backend.restore_calls, 0)

    def test_changed_core_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            core = make_save()
            make_profile(data_dir, core)
            changed = bytes((byte ^ 0xFF) for byte in core)
            backend = FakeRtcBackend(core, datetime.now() - timedelta(days=1), core_override=changed)

            with self.assertRaises(RtcError):
                set_rtc(data_dir, "emerald", backend, confirm=True)
            self.assertEqual(backend.restore_calls, 0)
            self.assertTrue(any((data_dir / "carts" / "emerald" / "backups").iterdir()))

    def test_readback_rtc_mismatch_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            core = make_save()
            make_profile(data_dir, core)
            backend = FakeRtcBackend(
                core,
                datetime.now() - timedelta(days=1),
                corrupt_rtc=True,
            )

            with self.assertRaises(RtcError):
                set_rtc(data_dir, "emerald", backend, confirm=True)
            self.assertEqual(backend.restore_calls, 1)

    def test_rtc_write_refused_on_read_only_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            core = make_save()
            make_profile(data_dir, core)
            set_write_policy(data_dir, "emerald", False)
            backend = FakeRtcBackend(core, datetime.now() - timedelta(days=1))

            with self.assertRaises(RtcError):
                set_rtc(data_dir, "emerald", backend, confirm=True)
            self.assertEqual(backend.restore_calls, 0)


if __name__ == "__main__":
    unittest.main()
