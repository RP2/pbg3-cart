"""Cartridge profiles and the read-only probe."""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import time
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Protocol

from .rom import HEADER_MIN_SIZE, RomHeader, RomHeaderError, SUPPORTED_GAMES, parse_rom_header
from .save_identity import SaveIdentityError, save_fingerprint
from .saves import (
    BOT_SAVE_SIZE,
    CART_SAVE_SIZE,
    cart_save_from_backup,
    rtc_trailer_from_backup,
    sha1_file,
    sha256_bytes,
)


class CartError(RuntimeError):
    """Raised when a cartridge cannot be read or profiled."""


class CartBackend(Protocol):
    def info(self) -> object: ...

    def backup_rom(
        self,
        path: Path,
        expected_size: int | None = None,
        progress: Callable[[int, int | None], None] | None = None,
    ) -> object: ...

    def backup_save(self, path: Path) -> object: ...


@dataclass(frozen=True)
class CartInfo:
    game_name: str
    game_code: str
    revision: int
    rom_size: int | None
    has_rtc: bool
    rtc_time: datetime | None
    save_type: str
    platform: str


@dataclass(frozen=True)
class CartProfile:
    label: str
    created_at: str
    platform: str
    rom_sha1: str
    rom_file: str
    rom_source: str
    game_code: str
    game_title: str
    game_name: str | None
    maker_code: str
    revision: int
    save_sha256: str
    save_size: int
    has_rtc: bool
    last_synced_sha256: str
    fingerprint: str | None = None
    writable: bool = False
    competitive_filter: bool = False
    pause_on_hit: bool = True
    schema: int = 1

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "CartProfile":
        try:
            return cls(
                label=str(data["label"]),
                created_at=str(data["created_at"]),
                platform=str(data.get("platform", "gba")),
                rom_sha1=str(data["rom_sha1"]),
                rom_file=str(data["rom_file"]),
                rom_source=str(data.get("rom_source", "unknown")),
                game_code=str(data["game_code"]),
                game_title=str(data["game_title"]),
                game_name=data.get("game_name"),
                maker_code=str(data["maker_code"]),
                revision=int(data["revision"]),
                save_sha256=str(data["save_sha256"]),
                save_size=int(data["save_size"]),
                has_rtc=bool(data.get("has_rtc", False)),
                last_synced_sha256=str(data["last_synced_sha256"]),
                fingerprint=data.get("fingerprint"),
                writable=bool(data.get("writable", False)),
                competitive_filter=bool(data.get("competitive_filter", False)),
                pause_on_hit=bool(data.get("pause_on_hit", True)),
                schema=int(data.get("schema", 1)),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise CartError(f"invalid profile: {error}") from error


_FLASHGBX_GAME_CODE = re.compile(r"Game Code and Revision:\s+AGB-([A-Z0-9]{4})-(\d+)")
_FLASHGBX_GAME_NAME = re.compile(r"Game Name:\s+(.+)")
_FLASHGBX_ROM_SIZE = re.compile(r"ROM Size:\s+(\d+)\s*MiB")
_FLASHGBX_SAVE_TYPE = re.compile(r"Save Type:\s+(.+)")
_FLASHGBX_RTC = re.compile(r"Real Time Clock:\s+(.+)")
_FLASHGBX_PLATFORM = re.compile(r"Platform:\s+(.+)")
_FLASHGBX_BOOT_LOGO = re.compile(r"Boot Logo:\s+(.+)")
_FLASHGBX_HEADER_CHECKSUM = re.compile(r"Header Checksum:\s+(.+)")


def parse_flashgbx_info(text: str) -> CartInfo:
    platform_match = _FLASHGBX_PLATFORM.search(text)
    platform = platform_match.group(1).strip() if platform_match else ""
    if "Game Boy Advance" not in platform:
        raise CartError(
            "not a Game Boy Advance cartridge; this wrapper supports Gen 3 GBA carts only"
        )

    boot_match = _FLASHGBX_BOOT_LOGO.search(text)
    if boot_match is None or "OK" not in boot_match.group(1).upper():
        raise CartError(
            "invalid GBA boot logo; re-seat and clean the cartridge, "
            "or this is not a supported GBA cartridge"
        )

    header_match = _FLASHGBX_HEADER_CHECKSUM.search(text)
    if header_match is None or not header_match.group(1).strip().upper().startswith("VALID"):
        raise CartError(
            "invalid GBA header checksum; re-seat and clean the cartridge"
        )

    game_code_match = _FLASHGBX_GAME_CODE.search(text)
    if game_code_match is None:
        raise CartError("could not read cartridge header; re-seat the cartridge and clean the contacts")
    game_code = game_code_match.group(1)
    revision = int(game_code_match.group(2))

    game_name_match = _FLASHGBX_GAME_NAME.search(text)
    game_name = game_name_match.group(1).strip() if game_name_match else ""

    rom_size_match = _FLASHGBX_ROM_SIZE.search(text)
    rom_size = int(rom_size_match.group(1)) * 1024 * 1024 if rom_size_match else None

    save_type_match = _FLASHGBX_SAVE_TYPE.search(text)
    save_type = save_type_match.group(1).strip() if save_type_match else ""

    rtc_match = _FLASHGBX_RTC.search(text)
    rtc_text = rtc_match.group(1).strip() if rtc_match else ""
    rtc_time = None
    try:
        rtc_time = datetime.strptime(rtc_text, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        pass
    has_rtc = rtc_time is not None

    return CartInfo(
        game_name=game_name,
        game_code=game_code,
        revision=revision,
        rom_size=rom_size,
        has_rtc=has_rtc,
        rtc_time=rtc_time,
        save_type=save_type,
        platform=platform,
    )


def validate_label(label: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", label):
        raise CartError("label must be 1-64 characters: letters, digits, dot, dash, underscore")
    return label


def profile_dir(data_dir: Path, label: str) -> Path:
    return Path(data_dir) / "carts" / validate_label(label)


def profile_path(data_dir: Path, label: str) -> Path:
    return profile_dir(data_dir, label) / "profile.json"


def write_profile(profile: CartProfile, data_dir: Path) -> Path:
    path = profile_path(data_dir, profile.label)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(profile.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return path


def set_write_policy(data_dir: Path, label: str, writable: bool) -> CartProfile:
    profile = load_profile(data_dir, label)
    updated = replace(profile, writable=writable)
    write_profile(updated, data_dir)
    return updated


def set_competitive_filter(data_dir: Path, label: str, enabled: bool) -> CartProfile:
    profile = load_profile(data_dir, label)
    updated = replace(profile, competitive_filter=enabled)
    write_profile(updated, data_dir)
    return updated


def set_pause_on_hit(data_dir: Path, label: str, enabled: bool) -> CartProfile:
    profile = load_profile(data_dir, label)
    updated = replace(profile, pause_on_hit=enabled)
    write_profile(updated, data_dir)
    return updated


def load_profile(data_dir: Path, label: str) -> CartProfile:
    path = profile_path(data_dir, label)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CartError(f"cannot read profile {path}: {error}") from error
    return CartProfile.from_dict(data)


def list_profiles(data_dir: Path) -> list[CartProfile]:
    carts_dir = Path(data_dir) / "carts"
    if not carts_dir.is_dir():
        return []
    profiles = []
    for entry in sorted(carts_dir.iterdir()):
        if not entry.is_dir():
            continue
        try:
            profiles.append(load_profile(data_dir, entry.name))
        except CartError:
            continue
    return profiles


def remove_cart(
    data_dir: Path,
    label: str,
    pokebot_dir: Path | None = None,
) -> list[Path]:
    directory = profile_dir(data_dir, label)
    if not directory.is_dir():
        raise CartError(f"cart profile not found: {label}")
    removed = [directory]
    shutil.rmtree(directory)

    if pokebot_dir is not None:
        bot_profile = Path(pokebot_dir) / "profiles" / f"pbg3-{label}"
        if bot_profile.is_dir():
            shutil.rmtree(bot_profile)
            removed.append(bot_profile)

    logs_dir = Path(data_dir) / "logs"
    if logs_dir.is_dir():
        pattern = re.compile(rf"^pbg3-{re.escape(label)}-\d{{8}}T\d{{6}}\.log$")
        shiny_log = f"shiny-{label}.log"
        for log in sorted(logs_dir.iterdir()):
            if log.is_file() and (
                pattern.fullmatch(log.name) or log.name == shiny_log
            ):
                log.unlink()
                removed.append(log)
    return removed


def find_cached_rom(roms_dir: Path, game_code: str, revision: int) -> tuple[Path, RomHeader] | None:
    if not roms_dir.is_dir():
        return None
    for path in sorted(roms_dir.iterdir()):
        if path.suffix.lower() not in (".gba", ".agb"):
            continue
        try:
            with path.open("rb") as handle:
                header = parse_rom_header(handle.read(HEADER_MIN_SIZE))
        except (OSError, RomHeaderError):
            continue
        if header.game_code == game_code and header.revision == revision:
            return path, header
    return None


def _has_checksum_warning(result: object) -> bool:
    text = f"{getattr(result, 'stdout', '')}\n{getattr(result, 'stderr', '')}".lower()
    return "checksum" in text and (
        "doesn’t match" in text or "doesn't match" in text or "bad dump" in text
    )


def _rom_filename(info: CartInfo, sha1: str) -> str:
    base = re.sub(r"[^A-Za-z0-9 ._-]+", "", info.game_name).strip(" .")
    if not base:
        base = f"{info.game_code}-r{info.revision}"
    return f"{base}.gba" if not (base in {".", ".."}) else f"{info.game_code}-r{info.revision}-{sha1[:8]}.gba"


def _place_rom(source: Path, roms_dir: Path, info: CartInfo, sha1: str) -> Path:
    roms_dir.mkdir(parents=True, exist_ok=True)
    preferred = roms_dir / _rom_filename(info, sha1)
    if preferred.exists():
        if sha1_file(preferred) == sha1:
            source.unlink()
            return preferred
        preferred = roms_dir / f"{info.game_code}-r{info.revision}-{sha1[:8]}.gba"
    shutil.move(str(source), str(preferred))
    return preferred


def _is_blank_save(data: bytes) -> bool:
    values = set(data)
    return values <= {0x00} or values <= {0xFF}


def _read_info(
    backend: CartBackend,
    report: Callable[[str], None],
    attempts: int = 3,
    delay: float = 2.0,
) -> CartInfo:
    last_error: Exception | None = None
    for attempt in range(attempts):
        result = backend.info()
        if getattr(result, "ok", True):
            try:
                return parse_flashgbx_info(getattr(result, "stdout", ""))
            except CartError as error:
                last_error = error
        else:
            summary = getattr(result, "summary", None)
            detail = summary() if callable(summary) else str(result)
            last_error = CartError(f"could not read cartridge information: {detail}")
        if attempt + 1 < attempts:
            report("cartridge header read failed; retrying")
            time.sleep(delay)
    raise last_error or CartError("could not read cartridge information")


def _read_save(
    backend: CartBackend,
    path: Path,
    report: Callable[[str], None],
    attempts: int = 3,
    delay: float = 2.0,
) -> bytes:
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            backend.backup_save(path)
            data = path.read_bytes()
            if len(data) not in (CART_SAVE_SIZE, BOT_SAVE_SIZE):
                raise CartError(
                    f"save must be {CART_SAVE_SIZE} or {BOT_SAVE_SIZE} bytes, got {len(data)}"
                )
            return data
        except CartError:
            raise
        except Exception as error:
            last_error = error
            if attempt + 1 < attempts:
                report("save read failed; retrying")
                time.sleep(delay)
    raise CartError(f"could not read save: {last_error}")


def refresh_profile_from_cart(
    data_dir: Path,
    label: str,
    backend: CartBackend,
    *,
    status: Callable[[str], None] | None = None,
) -> CartProfile:
    """Re-read the cart save and make it the new profile baseline. Read-only on the cart."""
    data_dir = Path(data_dir)
    profile = load_profile(data_dir, label)
    report = status or (lambda message: None)

    info = _read_info(backend, report)
    if (info.game_code, info.revision) != (profile.game_code, profile.revision):
        raise CartError(
            f"cartridge is {info.game_code}-{info.revision}, "
            f"profile expects {profile.game_code}-{profile.revision}"
        )

    temporary_root = data_dir / "tmp"
    temporary_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temporary_root) as temporary_name:
        save_path = Path(temporary_name) / "save.sav"
        report("reading save")
        save_data = _read_save(backend, save_path, report)

    cart_data = cart_save_from_backup(save_data)
    if _is_blank_save(cart_data):
        raise CartError("cartridge save is blank; create a save on hardware first")

    try:
        fingerprint = save_fingerprint(cart_data, profile.game_code)
    except SaveIdentityError as error:
        raise CartError(f"cannot read cartridge save identity: {error}") from error

    if profile.fingerprint is None:
        stored_path = profile_dir(data_dir, label) / "cart-save.sav"
        try:
            stored_core = cart_save_from_backup(stored_path.read_bytes())
            stored_fingerprint = save_fingerprint(stored_core, profile.game_code)
        except (OSError, ValueError) as error:
            raise CartError(
                "profile has no fingerprint and no valid stored save; re-add the cartridge"
            ) from error
        if stored_fingerprint != fingerprint:
            raise CartError(
                "save identity mismatch: this is a different cartridge or a new game. "
                "Refuse. Create a new label for this save."
            )
    elif profile.fingerprint != fingerprint:
        raise CartError(
            "save identity mismatch: this is a different cartridge or a new game. "
            "Refuse. Create a new label for this save."
        )

    core_sha256 = sha256_bytes(cart_data)
    updated = replace(
        profile,
        save_sha256=core_sha256,
        save_size=len(save_data),
        has_rtc=rtc_trailer_from_backup(save_data) is not None,
        last_synced_sha256=core_sha256,
        fingerprint=fingerprint,
    )
    (profile_dir(data_dir, label) / "cart-save.sav").write_bytes(save_data)
    write_profile(updated, data_dir)
    return updated


def add_cart(
    data_dir: Path,
    roms_dir: Path,
    label: str,
    backend: CartBackend,
    *,
    allow_unknown_rom: bool = False,
    allow_bad_rom_checksum: bool = False,
    progress: Callable[[int, int | None], None] | None = None,
    status: Callable[[str], None] | None = None,
) -> CartProfile:
    """Read a cartridge and create a profile. This path never writes the cartridge."""
    label = validate_label(label)
    data_dir = Path(data_dir)
    roms_dir = Path(roms_dir)
    target_dir = profile_dir(data_dir, label)
    if target_dir.exists():
        raise CartError(f"cart profile already exists: {label}")

    report = status or (lambda message: None)
    cart_info = _read_info(backend, report)

    if cart_info.game_code not in SUPPORTED_GAMES and not allow_unknown_rom:
        raise CartError(
            f"unsupported game code {cart_info.game_code}; "
            "pass --allow-unknown-rom only if you trust the cartridge"
        )

    data_dir.mkdir(parents=True, exist_ok=True)
    temporary_root = data_dir / "tmp"
    temporary_root.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=temporary_root) as temporary_name:
        temporary = Path(temporary_name)
        cached = find_cached_rom(roms_dir, cart_info.game_code, cart_info.revision)

        # Read the save first: it is quick, and a long ROM dump can leave the
        # GBxCart firmware in a bad state until the reader is reset.
        save_path = temporary / "save.sav"
        report("reading save")
        save_data = _read_save(backend, save_path, report)
        cart_data = cart_save_from_backup(save_data)
        if _is_blank_save(cart_data):
            raise CartError("cartridge save is blank; create a save on hardware first")

        try:
            fingerprint = save_fingerprint(cart_data, cart_info.game_code)
        except SaveIdentityError as error:
            raise CartError(f"cannot read cartridge save identity: {error}") from error

        save_sha256 = sha256_bytes(cart_data)
        has_rtc = rtc_trailer_from_backup(save_data) is not None

        if cached is not None:
            rom_path, rom_header = cached
            rom_source = "cached"
            report(f"using cached ROM {rom_path.name}")
        else:
            report("reading ROM")
            dumped = temporary / "rom.gba"
            result = backend.backup_rom(
                dumped,
                expected_size=cart_info.rom_size,
                progress=progress,
            )
            if not dumped.is_file() or dumped.stat().st_size < HEADER_MIN_SIZE:
                raise CartError("ROM dump is missing or too small")
            try:
                with dumped.open("rb") as handle:
                    rom_header = parse_rom_header(handle.read(HEADER_MIN_SIZE))
            except (OSError, RomHeaderError) as error:
                raise CartError(f"cannot parse ROM header: {error}") from error
            if (rom_header.game_code, rom_header.revision) != (
                cart_info.game_code,
                cart_info.revision,
            ):
                raise CartError(
                    "cartridge header changed during the ROM dump; re-seat the cartridge and retry"
                )
            if not allow_bad_rom_checksum and _has_checksum_warning(result):
                raise CartError(
                    "ROM dump checksum did not match the known database; "
                    "clean the contacts and retry, or pass --allow-bad-rom-checksum"
                )
            rom_path = _place_rom(dumped, roms_dir, cart_info, sha1_file(dumped))
            rom_source = "dumped"

        if not rom_header.is_supported and not allow_unknown_rom:
            raise CartError(
                f"unsupported game code {rom_header.game_code}; "
                "pass --allow-unknown-rom only if you trust the cartridge"
            )

        try:
            target_dir.mkdir(parents=True)
            (target_dir / "cart-save.sav").write_bytes(save_data)
            profile = CartProfile(
                label=label,
                created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                platform="gba",
                rom_sha1=sha1_file(rom_path),
                rom_file=rom_path.name,
                rom_source=rom_source,
                game_code=rom_header.game_code,
                game_title=rom_header.title,
                game_name=rom_header.game_name or cart_info.game_name or None,
                maker_code=rom_header.maker_code,
                revision=rom_header.revision,
                save_sha256=save_sha256,
                save_size=len(save_data),
                has_rtc=has_rtc,
                last_synced_sha256=save_sha256,
                fingerprint=fingerprint,
                writable=rom_header.is_supported,
            )
            write_profile(profile, data_dir)
        except Exception:
            shutil.rmtree(target_dir, ignore_errors=True)
            raise

        return profile
