"""S2 no-op write proof: back up, restore the identical core, read back."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Protocol

from .cart import CartError, load_profile, parse_flashgbx_info, profile_dir
from .saves import (
    BOT_SAVE_SIZE,
    CART_SAVE_SIZE,
    cart_save_from_backup,
    sha256_bytes,
)


class WriteTestError(RuntimeError):
    """Raised when the no-op write proof cannot proceed safely."""


class WriteBackend(Protocol):
    def info(self) -> object: ...

    def backup_save(self, path: Path) -> object: ...

    def restore_save(self, path: Path, store_rtc: bool = False) -> object: ...


@dataclass(frozen=True)
class WriteTestResult:
    label: str
    backup_path: Path
    core_sha256: str
    wrote: bool
    readback_sha256: str | None = None


def write_test(
    data_dir: Path,
    label: str,
    backend: WriteBackend,
    *,
    confirm: bool = False,
    status: Callable[[str], None] | None = None,
) -> WriteTestResult:
    report = status or (lambda message: None)
    data_dir = Path(data_dir)
    profile = load_profile(data_dir, label)
    if profile.platform != "gba":
        raise WriteTestError(f"profile {label} is not a GBA profile")
    if confirm and not profile.writable:
        raise WriteTestError(
            f"profile {label} is read-only; run pbg3 allow-writes --cart {label} --confirm "
            "to enable verified writes"
        )

    info_result = backend.info()
    if not getattr(info_result, "ok", True):
        summary = getattr(info_result, "summary", None)
        detail = summary() if callable(summary) else str(info_result)
        raise WriteTestError(f"could not read cartridge information: {detail}")
    info = parse_flashgbx_info(getattr(info_result, "stdout", ""))
    if (info.game_code, info.revision) != (profile.game_code, profile.revision):
        raise WriteTestError(
            f"cartridge is {info.game_code}-{info.revision}, "
            f"profile expects {profile.game_code}-{profile.revision}"
        )

    backups = profile_dir(data_dir, label) / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backups / f"pre-write-{stamp}.sav"

    report("reading pre-write backup")
    backend.backup_save(backup_path)
    backup_data = backup_path.read_bytes()
    if len(backup_data) not in (CART_SAVE_SIZE, BOT_SAVE_SIZE):
        raise WriteTestError(
            f"pre-write backup has unexpected size {len(backup_data)}; refusing to write"
        )

    core = cart_save_from_backup(backup_data)
    core_sha256 = sha256_bytes(core)
    if core_sha256 != profile.last_synced_sha256:
        raise WriteTestError(
            "cartridge save has changed since the profile was created; "
            f"pre-write backup kept at {backup_path}. Run a read/import first."
        )

    if not confirm:
        report("dry run: backup verified, no write performed")
        return WriteTestResult(
            label=label,
            backup_path=backup_path,
            core_sha256=core_sha256,
            wrote=False,
        )

    data_dir.joinpath("tmp").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=data_dir / "tmp") as temporary_name:
        temporary = Path(temporary_name)
        restore_path = temporary / "restore.sav"
        restore_path.write_bytes(core)

        report("restoring identical 128 KiB core (no RTC write)")
        backend.restore_save(restore_path, store_rtc=False)

        report("reading back")
        readback_path = temporary / "readback.sav"
        backend.backup_save(readback_path)
        readback_core = cart_save_from_backup(readback_path.read_bytes())
        readback_sha256 = sha256_bytes(readback_core)

    if readback_sha256 != core_sha256:
        raise WriteTestError(
            "readback does not match the written core; "
            f"pre-write backup kept at {backup_path}"
        )

    return WriteTestResult(
        label=label,
        backup_path=backup_path,
        core_sha256=core_sha256,
        wrote=True,
        readback_sha256=readback_sha256,
    )
