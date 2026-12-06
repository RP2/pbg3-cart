import io
import os
import signal
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from pbg3.cli import main
from pbg3.config import Config
from pbg3.rtc import RtcStatus
from pbg3.session import (
    CartLock,
    SessionError,
    SessionLock,
    SessionState,
    is_pid_alive,
    read_state,
    write_state,
)


def make_state(label: str = "emerald", pid: int | None = None) -> SessionState:
    return SessionState(
        label=label,
        wrapper_pid=pid if pid is not None else os.getpid(),
        bot_pid=None,
        mode="Starters",
        http_port=None,
        bot_profile=None,
        log_path=None,
        started_at="2026-12-06T00:00:00",
    )


class SessionLockTests(unittest.TestCase):
    def test_lock_is_exclusive(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            first = SessionLock(data_dir, "emerald")
            second = SessionLock(data_dir, "emerald")
            first.acquire()
            try:
                with self.assertRaises(SessionError):
                    second.acquire()
            finally:
                first.release()
            second.acquire()
            second.release()

    def test_state_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            state = make_state()
            write_state(data_dir, state)
            self.assertEqual(read_state(data_dir), state)

    def test_acquire_clears_stale_state(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            write_state(data_dir, make_state(pid=999999))
            lock = SessionLock(data_dir, "emerald")
            lock.acquire()
            try:
                self.assertIsNone(read_state(data_dir))
            finally:
                lock.release()

    def test_pid_liveness(self):
        self.assertTrue(is_pid_alive(os.getpid()))
        self.assertFalse(is_pid_alive(999999))

    def test_cart_lock_is_independent_and_exclusive(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            session = SessionLock(data_dir, "emerald")
            session.acquire()
            first = CartLock(data_dir)
            first.acquire()
            try:
                with self.assertRaises(SessionError):
                    CartLock(data_dir).acquire()
                # A read-only cart operation can hold the cart lock while
                # the long-lived session lock is also held.
                self.assertEqual(read_state(data_dir), None)
            finally:
                first.release()
                session.release()


class StatusCommandTests(unittest.TestCase):
    def test_no_active_session(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"PBG3_DATA": directory}):
                output = io.StringIO()
                with redirect_stdout(output):
                    result = main(["status"])
            self.assertEqual(result, 0)
            self.assertIn("no active session", output.getvalue())

    def test_stop_no_wait_sends_signal_and_returns(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            write_state(data_dir, make_state(pid=os.getpid()))
            output = io.StringIO()
            with patch.dict(os.environ, {"PBG3_DATA": str(data_dir)}), patch(
                "pbg3.cli.os.kill"
            ) as kill, redirect_stdout(output):
                result = main(["stop", "--no-wait"])
            self.assertEqual(result, 0)
            kill.assert_any_call(os.getpid(), signal.SIGTERM)
            self.assertIn("stop requested", output.getvalue())

    def test_rtc_status_allowed_while_session_active(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            session = SessionLock(data_dir, "emerald")
            session.acquire()
            try:
                config = Config(
                    flashgbx=Path("/bin/true"),
                    pokebot=None,
                    config_path=data_dir / "config.toml",
                    data_dir=data_dir,
                )
                status = RtcStatus(
                    label="emerald",
                    game_code="BPEE",
                    cart_time=None,
                    system_time=datetime.now(),
                    delta_seconds=None,
                    needs_set=False,
                    has_rtc_game=True,
                )
                with patch("pbg3.cli.load_config", return_value=config), patch(
                    "pbg3.cli.FlashGBX"
                ), patch("pbg3.cli.read_rtc_status", return_value=status), redirect_stdout(
                    io.StringIO()
                ):
                    result = main(["rtc", "--cart", "emerald"])
            finally:
                session.release()
            self.assertEqual(result, 0)

    def test_rtc_set_refused_while_session_active(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            session = SessionLock(data_dir, "emerald")
            session.acquire()
            try:
                config = Config(
                    flashgbx=Path("/bin/true"),
                    pokebot=None,
                    config_path=data_dir / "config.toml",
                    data_dir=data_dir,
                )
                with patch("pbg3.cli.load_config", return_value=config), patch(
                    "pbg3.cli.FlashGBX"
                ), redirect_stdout(io.StringIO()):
                    result = main(["rtc", "--cart", "emerald", "--confirm"])
            finally:
                session.release()
            self.assertEqual(result, 1)


if __name__ == "__main__":
    unittest.main()
