"""Cartridge RTC status and explicit correction."""

from __future__ import annotations

import struct
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol

from .cart import load_profile, parse_flashgbx_info, profile_dir
from .saves import (
    BOT_SAVE_SIZE,
    CART_SAVE_SIZE,
    cart_save_from_backup,
    sha256_bytes,
)

RTC_GAME_CODES = frozenset({"AXVE", "AXPE", "BPEE"})
RTC_TOLERANCE_SECONDS = 300


class RtcError(RuntimeError):
    """Raised when the RTC cannot be read or safely written."""


class RtcBackend(Protocol):
    def info(self) -> object: ...

    def backup_save(self, path: Path) -> object: ...

    def restore_save(self, path: Path, store_rtc: bool = False) -> object: ...


@dataclass(frozen=True)
class RtcStatus:
    label: str
    game_code: str
    cart_time: datetime | None
    system_time: datetime
    delta_seconds: int | None
    needs_set: bool
    has_rtc_game: bool


@dataclass(frozen=True)
class RtcSetResult:
    label: str
    wrote: bool
    target_time: datetime
    readback_time: datetime | None
    backup_path: Path | None = None


def _bcd_encode(value: int) -> int:
    if not 0 <= value <= 99:
        raise ValueError(f"cannot BCD-encode {value}")
    return ((value // 10) << 4) | (value % 10)


def _bcd_decode(value: int) -> int:
    high, low = value >> 4, value & 0x0F
    if high > 9 or low > 9:
        raise ValueError(f"invalid BCD byte {value:#04x}")
    return high * 10 + low


def rtc_trailer_from_datetime(value: datetime) -> bytes:
    """Build FlashGBX's 16-byte AGB RTC trailer from a local datetime."""
    if not 2000 <= value.year <= 2099:
        raise ValueError("RTC year must be between 2000 and 2099")

    trailer = bytearray(16)
    trailer[0] = _bcd_encode(value.year - 2000)
    trailer[1] = _bcd_encode(value.month)
    trailer[2] = _bcd_encode(value.day)
    trailer[3] = _bcd_encode(value.isoweekday() % 7)
    trailer[4] = _bcd_encode(value.hour) | (0x80 if value.hour >= 12 else 0)
    trailer[5] = _bcd_encode(value.minute)
    trailer[6] = _bcd_encode(value.second)
    trailer[7] = 0x40  # 24-hour mode, power/reset flags cleared
    struct.pack_into("<Q", trailer, 8, int(value.timestamp()))
    return bytes(trailer)


def rtc_from_trailer(trailer: bytes) -> datetime | None:
    """Parse FlashGBX's 16-byte AGB RTC trailer, or return None."""
    if len(trailer) != 16:
        return None
    try:
        year = 2000 + _bcd_decode(trailer[0])
        month = _bcd_decode(trailer[1])
        day = _bcd_decode(trailer[2])
        hour = _bcd_decode(trailer[4] & 0x7F)
        minute = _bcd_decode(trailer[5])
        second = _bcd_decode(trailer[6])
        return datetime(year, month, day, hour, minute, second)
    except (ValueError, OverflowError):
        return None


def read_rtc_status(data_dir: Path, label: str, backend: RtcBackend) -> RtcStatus:
    profile = load_profile(Path(data_dir), label)
    if profile.platform != "gba":
        raise RtcError(f"profile {label} is not a GBA profile")

    result = backend.info()
    if not getattr(result, "ok", True):
        summary = getattr(result, "summary", None)
        detail = summary() if callable(summary) else str(result)
        raise RtcError(f"could not read cartridge information: {detail}")
    info = parse_flashgbx_info(getattr(result, "stdout", ""))
    if (info.game_code, info.revision) != (profile.game_code, profile.revision):
        raise RtcError(
            f"cartridge is {info.game_code}-{info.revision}, "
            f"profile expects {profile.game_code}-{profile.revision}"
        )

    system_time = datetime.now()
    delta_seconds = None
    if info.rtc_time is not None:
        delta_seconds = int((system_time - info.rtc_time).total_seconds())
    has_rtc_game = info.game_code in RTC_GAME_CODES
    needs_set = has_rtc_game and (
        info.rtc_time is None or abs(delta_seconds or 0) > RTC_TOLERANCE_SECONDS
    )
    return RtcStatus(
        label=label,
        game_code=info.game_code,
        cart_time=info.rtc_time,
        system_time=system_time,
        delta_seconds=delta_seconds,
        needs_set=needs_set,
        has_rtc_game=has_rtc_game,
    )


def set_rtc(
    data_dir: Path,
    label: str,
    backend: RtcBackend,
    *,
    confirm: bool = False,
    status: Callable[[str], None] | None = None,
) -> RtcSetResult:
    report = status or (lambda message: None)
    data_dir = Path(data_dir)
    current = read_rtc_status(data_dir, label, backend)
    if not current.has_rtc_game:
        raise RtcError(f"{current.game_code} has no RTC; nothing to set")
    if not current.needs_set:
        return RtcSetResult(
            label=label,
            wrote=False,
            target_time=current.system_time,
            readback_time=current.cart_time,
        )
    if not confirm:
        return RtcSetResult(
            label=label,
            wrote=False,
            target_time=current.system_time,
            readback_time=current.cart_time,
        )

    profile = load_profile(data_dir, label)
    if not profile.writable:
        raise RtcError(
            f"profile {label} is read-only; refusing RTC write"
        )
    backups = profile_dir(data_dir, label) / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = current.system_time.strftime("%Y%m%dT%H%M%SZ")
    backup_path = backups / f"pre-rtc-{stamp}.sav"

    report("reading pre-write backup")
    backend.backup_save(backup_path)
    backup_data = backup_path.read_bytes()
    if len(backup_data) not in (CART_SAVE_SIZE, BOT_SAVE_SIZE):
        raise RtcError(f"pre-write backup has unexpected size {len(backup_data)}")
    core = cart_save_from_backup(backup_data)
    if sha256_bytes(core) != profile.last_synced_sha256:
        raise RtcError(
            "cartridge save has changed since the profile was created; "
            f"pre-write backup kept at {backup_path}"
        )

    target = datetime.now()
    trailer = rtc_trailer_from_datetime(target)

    data_dir.joinpath("tmp").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=data_dir / "tmp") as temporary_name:
        temporary = Path(temporary_name)
        restore_path = temporary / "rtc-restore.sav"
        restore_path.write_bytes(core + trailer)

        report("writing RTC from system time (identical save core)")
        backend.restore_save(restore_path, store_rtc=True)

        report("reading back")
        readback_path = temporary / "rtc-readback.sav"
        backend.backup_save(readback_path)
        readback_data = readback_path.read_bytes()

    readback_core = cart_save_from_backup(readback_data)
    if sha256_bytes(readback_core) != sha256_bytes(core):
        raise RtcError(
            "readback save core does not match; "
            f"pre-write backup kept at {backup_path}"
        )
    readback_time = rtc_from_trailer(readback_data[-16:])
    if readback_time is None or abs((readback_time - target).total_seconds()) > RTC_TOLERANCE_SECONDS:
        raise RtcError(
            "RTC readback did not match the target time; "
            f"pre-write backup kept at {backup_path}"
        )

    return RtcSetResult(
        label=label,
        wrote=True,
        target_time=target,
        readback_time=readback_time,
        backup_path=backup_path,
    )
