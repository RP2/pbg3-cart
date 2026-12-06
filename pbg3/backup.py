"""Cartridge backup and explicit restore helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol

from .cart import load_profile, profile_dir
from .save_identity import SaveIdentityError, save_fingerprint
from .saves import (
    BOT_SAVE_SIZE,
    CART_SAVE_SIZE,
    cart_save_from_backup,
    sha256_bytes,
)


class BackupError(RuntimeError):
    """Raised when a cartridge backup or restore source is unsafe."""


class BackupBackend(Protocol):
    def backup_save(self, path: Path) -> object: ...


@dataclass(frozen=True)
class BackupResult:
    label: str
    path: Path
    size: int
    core_sha256: str


def backup_cart(
    data_dir: Path,
    label: str,
    backend: BackupBackend,
    *,
    out_path: Path | None = None,
    status: Callable[[str], None] | None = None,
) -> BackupResult:
    report = status or (lambda message: None)
    data_dir = Path(data_dir)
    profile = load_profile(data_dir, label)
    if out_path is None:
        stamp = datetime.now().strftime("%Y%m%dT%H%M%SZ")
        out_path = profile_dir(data_dir, label) / "backups" / f"manual-{stamp}.sav"
    out_path = Path(out_path).expanduser()
    if out_path.exists():
        raise BackupError(f"backup target already exists: {out_path}")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    report("reading save backup")
    backend.backup_save(out_path)
    try:
        data = out_path.read_bytes()
    except OSError as error:
        raise BackupError(f"cannot read backup: {error}") from error
    if len(data) not in (CART_SAVE_SIZE, BOT_SAVE_SIZE):
        raise BackupError(f"backup has unexpected size {len(data)}")

    core = cart_save_from_backup(data)
    fingerprint = save_fingerprint(core, profile.game_code)
    if profile.fingerprint is not None and fingerprint != profile.fingerprint:
        raise BackupError(
            "save identity does not match this cartridge profile; backup kept at "
            f"{out_path}"
        )
    return BackupResult(
        label=label,
        path=out_path,
        size=len(data),
        core_sha256=sha256_bytes(core),
    )


def validate_restore_source(data_dir: Path, label: str, source: Path) -> bytes:
    """Verify that an explicit restore source belongs to this cartridge profile."""
    profile = load_profile(Path(data_dir), label)
    if not profile.writable:
        raise BackupError(
            f"profile {label} is read-only; refusing restore"
        )
    source = Path(source).expanduser()
    try:
        data = source.read_bytes()
    except OSError as error:
        raise BackupError(f"cannot read restore source: {error}") from error
    if len(data) not in (CART_SAVE_SIZE, BOT_SAVE_SIZE):
        raise BackupError(f"restore source has unexpected size {len(data)}")
    core = cart_save_from_backup(data)
    try:
        fingerprint = save_fingerprint(core, profile.game_code)
    except SaveIdentityError as error:
        raise BackupError(f"cannot read restore source identity: {error}") from error
    if profile.fingerprint is not None and fingerprint != profile.fingerprint:
        raise BackupError(
            "restore source identity does not match this cartridge profile"
        )
    return core
