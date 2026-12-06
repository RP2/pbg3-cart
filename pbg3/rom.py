"""GBA ROM header parsing."""

from __future__ import annotations

from dataclasses import dataclass

HEADER_MIN_SIZE = 0xC0
TITLE_START = 0xA0
TITLE_END = 0xAC
GAME_CODE_START = 0xAC
GAME_CODE_END = 0xB0
MAKER_CODE_START = 0xB0
MAKER_CODE_END = 0xB2
REVISION_OFFSET = 0xBC
COMPLEMENT_OFFSET = 0xBD

SUPPORTED_GAMES = {
    "AXVE": "Pokemon Ruby (USA, Europe)",
    "AXPE": "Pokemon Sapphire (USA, Europe)",
    "BPEE": "Pokemon Emerald (USA, Europe)",
    "BPRE": "Pokemon FireRed (USA, Europe)",
    "BPGE": "Pokemon LeafGreen (USA, Europe)",
}


class RomHeaderError(ValueError):
    """Raised when a ROM header is missing or invalid."""


@dataclass(frozen=True)
class RomHeader:
    title: str
    game_code: str
    maker_code: str
    revision: int
    complement_check: int

    @property
    def game_name(self) -> str | None:
        return SUPPORTED_GAMES.get(self.game_code)

    @property
    def is_supported(self) -> bool:
        return self.game_code in SUPPORTED_GAMES


def _ascii_field(data: bytes) -> str:
    return data.decode("ascii", errors="strict")


def parse_rom_header(data: bytes) -> RomHeader:
    if len(data) < HEADER_MIN_SIZE:
        raise RomHeaderError(f"ROM is too small: {len(data)} bytes")

    try:
        title = _ascii_field(data[TITLE_START:TITLE_END]).rstrip("\x00 ")
        game_code = _ascii_field(data[GAME_CODE_START:GAME_CODE_END])
        maker_code = _ascii_field(data[MAKER_CODE_START:MAKER_CODE_END])
    except UnicodeDecodeError as error:
        raise RomHeaderError("ROM header is not ASCII") from error

    revision = data[REVISION_OFFSET]
    complement = data[COMPLEMENT_OFFSET]
    expected = (-(0x19 + sum(data[TITLE_START:COMPLEMENT_OFFSET]))) & 0xFF
    if complement != expected:
        raise RomHeaderError(f"bad header checksum: {complement:#04x} != {expected:#04x}")

    return RomHeader(
        title=title,
        game_code=game_code,
        maker_code=maker_code,
        revision=revision,
        complement_check=complement,
    )
