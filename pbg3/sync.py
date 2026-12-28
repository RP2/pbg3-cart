"""S4 verified save sync and snapshot watcher."""

from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol

from .cart import load_profile, profile_dir, write_profile
from .save_identity import SaveIdentityError, save_fingerprint
from .saves import (
    BOT_SAVE_SIZE,
    CART_SAVE_SIZE,
    cart_save_from_backup,
    rtc_trailer_from_backup,
    sha256_bytes,
)

STABLE_SECONDS = 2.0
ROLLING_KEEP = 10


class SyncError(RuntimeError):
    """Raised when a save snapshot cannot be synced safely."""


class SyncBackend(Protocol):
    def backup_save(self, path: Path) -> object: ...

    def restore_save(self, path: Path, store_rtc: bool = False) -> object: ...


@dataclass(frozen=True)
class SyncResult:
    label: str
    snapshot: Path
    core_sha256: str
    wrote: bool
    pre_write_backup: Path | None = None
    rolling_backup: Path | None = None
    readback_sha256: str | None = None


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%dT%H%M%S")


def stable_snapshot(
    path: Path,
    timeout: float = 15.0,
    stable_seconds: float = STABLE_SECONDS,
) -> bytes:
    """Read a file once its size and SHA-256 stay unchanged for stable_seconds."""
    path = Path(path)
    deadline = time.monotonic() + timeout
    last_hash: str | None = None
    stable_since: float | None = None
    while time.monotonic() < deadline:
        try:
            data = path.read_bytes()
        except OSError as error:
            raise SyncError(f"cannot read snapshot {path}: {error}") from error
        digest = sha256_bytes(data)
        now = time.monotonic()
        if digest == last_hash:
            if stable_since is not None and now - stable_since >= stable_seconds:
                return data
        else:
            last_hash = digest
            stable_since = now
        time.sleep(0.1)
    raise SyncError(f"snapshot did not become stable: {path}")


def prune_rolling(backups_dir: Path, keep: int = ROLLING_KEEP) -> list[Path]:
    """Delete the oldest rolling backups, never touching pre-write backups."""
    backups_dir = Path(backups_dir)
    if not backups_dir.is_dir():
        return []
    rolling = sorted(
        backups_dir.glob("rolling-*.sav"),
        key=lambda path: (path.stat().st_mtime_ns, path.name),
        reverse=True,
    )
    removed = rolling[keep:]
    for path in removed:
        path.unlink()
    return removed


def snapshot_names(saves_dir: Path) -> set[str]:
    saves_dir = Path(saves_dir)
    if not saves_dir.is_dir():
        return set()
    return {path.name for path in saves_dir.glob("*.sav") if path.is_file()}


def latest_snapshot(saves_dir: Path, exclude: set[str] | None = None) -> Path | None:
    saves_dir = Path(saves_dir)
    if not saves_dir.is_dir():
        return None
    files = [
        path
        for path in saves_dir.glob("*.sav")
        if path.is_file() and (exclude is None or path.name not in exclude)
    ]
    return max(files, key=lambda path: (path.stat().st_mtime_ns, path.name), default=None)


def _pending_sync_path(data_dir: Path, label: str) -> Path:
    return profile_dir(data_dir, label) / "pending-sync.json"


def record_pending_sync(data_dir: Path, label: str, snapshot: Path) -> Path:
    path = _pending_sync_path(data_dir, label)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "snapshot": str(Path(snapshot).resolve()),
        "recorded_at": datetime.now().isoformat(timespec="seconds"),
    }
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return path


def load_pending_sync(data_dir: Path, label: str) -> Path | None:
    path = _pending_sync_path(data_dir, label)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    raw = payload.get("snapshot") if isinstance(payload, dict) else None
    if not isinstance(raw, str) or not raw:
        return None
    snapshot = Path(raw)
    if not snapshot.is_file():
        path.unlink(missing_ok=True)
        return None
    return snapshot


def clear_pending_sync(data_dir: Path, label: str) -> None:
    _pending_sync_path(data_dir, label).unlink(missing_ok=True)


def _snapshot_core(data: bytes, path: Path) -> tuple[bytes, str]:
    if len(data) not in (CART_SAVE_SIZE, BOT_SAVE_SIZE):
        raise SyncError(
            f"snapshot {path} must be {CART_SAVE_SIZE} or {BOT_SAVE_SIZE} bytes, got {len(data)}"
        )
    core = cart_save_from_backup(data)
    return core, sha256_bytes(core)


def sync_snapshot(
    data_dir: Path,
    label: str,
    backend: SyncBackend,
    snapshot: Path,
    *,
    stable_seconds: float = STABLE_SECONDS,
    status: Callable[[str], None] | None = None,
) -> SyncResult:
    """Verify and write one completed in-game save snapshot to the cartridge."""
    report = status or (lambda message: None)
    data_dir = Path(data_dir)
    profile = load_profile(data_dir, label)
    snapshot = Path(snapshot)

    if not profile.writable:
        raise SyncError(
            f"profile {label} is read-only; refusing save sync. "
            f"Snapshot kept at {snapshot}"
        )

    data = stable_snapshot(snapshot, stable_seconds=stable_seconds)
    core, core_sha256 = _snapshot_core(data, snapshot)

    fingerprint = profile.fingerprint
    if fingerprint is None:
        stored_path = profile_dir(data_dir, label) / "cart-save.sav"
        try:
            stored_core = cart_save_from_backup(stored_path.read_bytes())
            fingerprint = save_fingerprint(stored_core, profile.game_code)
        except (OSError, ValueError) as error:
            raise SyncError(
                "profile has no save fingerprint; run pbg3 refresh before syncing"
            ) from error
        profile = replace(profile, fingerprint=fingerprint)
    try:
        snapshot_fingerprint = save_fingerprint(core, profile.game_code)
    except SaveIdentityError as error:
        raise SyncError(f"cannot read snapshot save identity: {error}") from error
    if snapshot_fingerprint != fingerprint:
        raise SyncError(
            "snapshot save identity does not match this cartridge profile; refusing to write. "
            f"Snapshot kept at {snapshot}"
        )

    if core_sha256 == profile.last_synced_sha256:
        return SyncResult(
            label=label,
            snapshot=snapshot,
            core_sha256=core_sha256,
            wrote=False,
        )

    backups = profile_dir(data_dir, label) / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = _stamp()
    pre_write = backups / f"pre-write-{stamp}.sav"

    report("reading pre-write backup")
    backend.backup_save(pre_write)
    try:
        pre_data = pre_write.read_bytes()
    except OSError as error:
        raise SyncError(f"cannot read pre-write backup: {error}") from error
    if len(pre_data) not in (CART_SAVE_SIZE, BOT_SAVE_SIZE):
        raise SyncError(f"pre-write backup has unexpected size {len(pre_data)}")

    pre_core = cart_save_from_backup(pre_data)
    if sha256_bytes(pre_core) != profile.last_synced_sha256:
        raise SyncError(
            "cartridge save has changed since the last sync; "
            f"pre-write backup kept at {pre_write}. Run pbg3 refresh or pbg3 run."
        )

    data_dir.joinpath("tmp").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=data_dir / "tmp") as temporary_name:
        temporary = Path(temporary_name)
        restore = temporary / "restore.sav"
        restore.write_bytes(core)

        report("writing save core (no RTC trailer)")
        backend.restore_save(restore, store_rtc=False)

        report("reading back")
        readback = temporary / "readback.sav"
        backend.backup_save(readback)
        readback_data = readback.read_bytes()

    readback_core = cart_save_from_backup(readback_data)
    readback_sha256 = sha256_bytes(readback_core)
    if readback_sha256 != core_sha256:
        raise SyncError(
            "readback does not match the written save; "
            f"pre-write backup kept at {pre_write}"
        )

    rolling = backups / f"rolling-{stamp}.sav"
    rolling.write_bytes(readback_data)
    prune_rolling(backups)

    updated = replace(
        profile,
        save_sha256=core_sha256,
        save_size=len(readback_data),
        has_rtc=rtc_trailer_from_backup(readback_data) is not None,
        last_synced_sha256=core_sha256,
    )
    (profile_dir(data_dir, label) / "cart-save.sav").write_bytes(readback_data)
    write_profile(updated, data_dir)

    return SyncResult(
        label=label,
        snapshot=snapshot,
        core_sha256=core_sha256,
        wrote=True,
        pre_write_backup=pre_write,
        rolling_backup=rolling,
        readback_sha256=readback_sha256,
    )
