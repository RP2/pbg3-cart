import json
import tempfile
import threading
import unittest
from dataclasses import replace
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pbg3.cart import load_profile, write_profile
from pbg3.checkpoint import (
    CheckpointError,
    request_checkpoint,
    wait_for_checkpoint,
)
from pbg3.rtc import rtc_trailer_from_datetime
from pbg3.saves import sha256_bytes
from tests.test_cart import make_save
from tests.test_write_test import make_profile


class CheckpointRequestTests(unittest.TestCase):
    def test_request_posts_save_and_quit_mode(self):
        class Handler(BaseHTTPRequestHandler):
            body: bytes | None = None

            def do_POST(self):
                Handler.body = self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            request_checkpoint(server.server_address[1])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.assertIsNotNone(Handler.body)
        assert Handler.body is not None
        self.assertEqual(json.loads(Handler.body)["bot_mode"], "SaveAndQuit")


class CheckpointWaitTests(unittest.TestCase):
    def test_detects_synced_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            old_core = make_save()
            make_profile(data_dir, old_core)
            new_core = bytes((byte + 1) & 0xFF for byte in old_core)
            saves = root / "saves"
            saves.mkdir()
            snapshot = saves / "2026-12-06_12-00-00.sav"
            snapshot.write_bytes(new_core + rtc_trailer_from_datetime(datetime.now()))

            profile = load_profile(data_dir, "emerald")
            write_profile(
                replace(
                    profile,
                    save_sha256=sha256_bytes(new_core),
                    last_synced_sha256=sha256_bytes(new_core),
                ),
                data_dir,
            )

            result = wait_for_checkpoint(
                data_dir,
                "emerald",
                saves,
                set(),
                timeout=2,
                stable_seconds=0.05,
            )
            self.assertEqual(result, snapshot)

    def test_timeout_without_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data_dir = root / "data"
            make_profile(data_dir, make_save())
            saves = root / "saves"
            saves.mkdir()
            with self.assertRaises(CheckpointError):
                wait_for_checkpoint(
                    data_dir,
                    "emerald",
                    saves,
                    set(),
                    timeout=0.3,
                    stable_seconds=0.05,
                )


if __name__ == "__main__":
    unittest.main()
