"""Save-file format helpers.

A cartridge save is 128 KiB. mGBA/pokebot appends a 16-byte RTC trailer,
so bot save files are 128 KiB + 16 bytes. Sync always writes the cartridge
portion and verifies against those bytes.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

CART_SAVE_SIZE = 0x20000
RTC_TRAILER_SIZE = 0x10
BOT_SAVE_SIZE = CART_SAVE_SIZE + RTC_TRAILER_SIZE
EMPTY_RTC_TRAILER = b"\x00" * RTC_TRAILER_SIZE


class SaveFormatError(ValueError):
    """Raised when a save file has an unexpected size or layout."""


def _require_size(data: bytes, expected: int, label: str) -> None:
    if len(data) != expected:
        raise SaveFormatError(f"{label} must be {expected} bytes, got {len(data)}")


def cart_save_from_bot(data: bytes) -> bytes:
    """Return the cartridge portion of a bot save."""
    _require_size(data, BOT_SAVE_SIZE, "bot save")
    return data[:CART_SAVE_SIZE]


def rtc_trailer_from_bot(data: bytes) -> bytes:
    """Return the 16-byte RTC trailer from a bot save."""
    _require_size(data, BOT_SAVE_SIZE, "bot save")
    return data[CART_SAVE_SIZE:]


def cart_save_from_backup(data: bytes) -> bytes:
    """Return the 128 KiB cartridge save from a FlashGBX backup.

    FlashGBX appends a 16-byte RTC trailer only when the cartridge has a
    working RTC, so both sizes are valid.
    """
    if len(data) not in (CART_SAVE_SIZE, BOT_SAVE_SIZE):
        raise SaveFormatError(
            f"cartridge backup must be {CART_SAVE_SIZE} or {BOT_SAVE_SIZE} bytes, got {len(data)}"
        )
    return data[:CART_SAVE_SIZE]


def rtc_trailer_from_backup(data: bytes) -> bytes | None:
    """Return the RTC trailer from a FlashGBX backup, or None if absent."""
    if len(data) == CART_SAVE_SIZE:
        return None
    if len(data) == BOT_SAVE_SIZE:
        return data[CART_SAVE_SIZE:]
    raise SaveFormatError(
        f"cartridge backup must be {CART_SAVE_SIZE} or {BOT_SAVE_SIZE} bytes, got {len(data)}"
    )


def bot_save_from_cart(cart_save: bytes, trailer: bytes | None = None) -> bytes:
    """Return a bot save by appending an RTC trailer to a cartridge save."""
    _require_size(cart_save, CART_SAVE_SIZE, "cartridge save")
    if trailer is None:
        trailer = EMPTY_RTC_TRAILER
    _require_size(trailer, RTC_TRAILER_SIZE, "RTC trailer")
    return cart_save + trailer


def sha256_bytes(data: bytes) -> str:
    """Return a lowercase hex SHA-256 digest."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    """Return a lowercase hex SHA-256 digest for a file."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha1_file(path: Path, chunk_size: int = 1 << 20) -> str:
    """Return a lowercase hex SHA-1 digest for a file."""
    digest = hashlib.sha1()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()
