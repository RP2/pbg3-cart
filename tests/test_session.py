import io
import os
import signal
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from pbg3.cli import main
from pbg3.session import (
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


if __name__ == "__main__":
    unittest.main()
