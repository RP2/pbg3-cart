"""Stable Gen 3 save identity from trainer data."""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass

from .saves import CART_SAVE_SIZE

SECTION_SIZE = 0x1000
BLOCK_SIZE = 0xE000
SIGNATURE = b"\x25\x20\x01\x08"
SECTION_SIZES = [3884, 3968, 3968, 3968, 3848, 3968, 3968, 3968, 3968, 3968, 3968, 3968, 3968, 2000]
NAME_SIZE = 8
TRAINER_ID_OFFSET = 0x0A
SECRET_ID_OFFSET = 0x0C


class SaveIdentityError(ValueError):
    """Raised when a save's trainer identity cannot be read safely."""


@dataclass(frozen=True)
class SaveIdentity:
    name_bytes: bytes
    trainer_id: int
    secret_id: int
    save_index: int


def _checksum(data: bytes) -> int:
    total = 0
    for (value,) in struct.iter_unpack("<I", data):
        total = (total + value) & 0xFFFFFFFF
    return ((total >> 16) + (total & 0xFFFF)) & 0xFFFF


def _read_block(block: bytes) -> SaveIdentity | None:
    if len(block) < BLOCK_SIZE:
        return None
    sections: list[bytes | None] = [None] * 14
    save_index = None
    for physical_index in range(14):
        offset = SECTION_SIZE * physical_index
        section_id = struct.unpack_from("<H", block, offset + 0xFF4)[0]
        if section_id < 0 or section_id >= 14:
            return None
        if sections[section_id] is not None:
            return None
        if block[offset + 0xFF8 : offset + 0xFFC] != SIGNATURE:
            return None
        data_size = SECTION_SIZES[section_id]
        data = block[offset : offset + data_size]
        expected_checksum = struct.unpack_from("<H", block, offset + 0xFF6)[0]
        if _checksum(data) != expected_checksum:
            return None
        sections[section_id] = data
        if physical_index == 13:
            save_index = struct.unpack_from("<I", block, offset + 0xFFC)[0]

    section0 = sections[0]
    if section0 is None or save_index is None:
        return None
    name = section0[:NAME_SIZE]
    trainer_id = struct.unpack_from("<H", section0, TRAINER_ID_OFFSET)[0]
    secret_id = struct.unpack_from("<H", section0, SECRET_ID_OFFSET)[0]
    return SaveIdentity(name, trainer_id, secret_id, save_index)


def read_save_identity(core: bytes) -> SaveIdentity:
    if len(core) != CART_SAVE_SIZE:
        raise SaveIdentityError(
            f"save core must be {CART_SAVE_SIZE} bytes, got {len(core)}"
        )
    identities = []
    for block_index in (0, 1):
        start = block_index * BLOCK_SIZE
        identity = _read_block(core[start : start + BLOCK_SIZE])
        if identity is not None:
            identities.append(identity)
    if not identities:
        raise SaveIdentityError("no valid Gen 3 save block found")
    return max(identities, key=lambda identity: identity.save_index)


def save_fingerprint(core: bytes, game_code: str) -> str:
    identity = read_save_identity(core)
    material = (
        b"pbg3-save-v1\0"
        + game_code.encode("ascii", errors="strict")
        + identity.name_bytes
        + struct.pack("<HH", identity.trainer_id, identity.secret_id)
    )
    return hashlib.sha256(material).hexdigest()
