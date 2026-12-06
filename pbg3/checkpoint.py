"""Checkpoint control: switch pokebot to SaveAndQuit and wait for sync."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from .cart import load_profile
from .saves import cart_save_from_backup, sha256_bytes
from .sync import stable_snapshot


class CheckpointError(RuntimeError):
    """Raised when the checkpoint cannot be requested or verified."""


def request_checkpoint(port: int, timeout: float = 5.0) -> None:
    payload = json.dumps({"bot_mode": "SaveAndQuit"}).encode("utf-8")
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/emulator",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise CheckpointError(f"could not request checkpoint: {error}") from error


def wait_for_checkpoint(
    data_dir: Path,
    label: str,
    saves_dir: Path,
    before: set[str],
    *,
    timeout: float = 180.0,
    poll: float = 1.0,
    stable_seconds: float = 2.0,
    status: Callable[[str], None] | None = None,
) -> Path:
    report = status or (lambda message: None)
    data_dir = Path(data_dir)
    saves_dir = Path(saves_dir)
    deadline = time.monotonic() + timeout
    announced = False
    report("waiting for checkpoint save")
    while time.monotonic() < deadline:
        candidates = []
        if saves_dir.is_dir():
            candidates = [
                path
                for path in saves_dir.glob("*.sav")
                if path.is_file() and path.name not in before
            ]
        if candidates:
            if not announced:
                report("checkpoint save detected; waiting for verified sync")
                announced = True
        for candidate in sorted(
            candidates, key=lambda path: path.stat().st_mtime_ns, reverse=True
        ):
            try:
                data = stable_snapshot(
                    candidate,
                    timeout=min(15.0, max(1.0, deadline - time.monotonic())),
                    stable_seconds=stable_seconds,
                )
                core = cart_save_from_backup(data)
            except Exception:
                continue
            digest = sha256_bytes(core)
            profile = load_profile(data_dir, label)
            if profile.last_synced_sha256 == digest:
                return candidate
        time.sleep(poll)
    raise CheckpointError(
        "checkpoint did not reach a synced in-game save; "
        "progress remains in the bot state"
    )
