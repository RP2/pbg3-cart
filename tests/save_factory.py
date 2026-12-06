import struct

from pbg3.save_identity import SECTION_SIZES, SIGNATURE

BLOCK_SIZE = 0xE000
SECTION_SIZE = 0x1000
TRAILER = 0x4000


def _checksum(data: bytes) -> int:
    total = 0
    for (value,) in struct.iter_unpack("<I", data):
        total = (total + value) & 0xFFFFFFFF
    return ((total >> 16) + (total & 0xFFFF)) & 0xFFFF


def make_block(
    save_index: int,
    name: bytes = b"RILEY",
    trainer_id: int = 12345,
    secret_id: int = 54321,
    marker: int = 0,
    rotation: list[int] | None = None,
) -> bytes:
    block = bytearray(BLOCK_SIZE)
    padded_name = name[:8].ljust(8, b"\xff")
    order = rotation if rotation is not None else list(range(14))
    for physical_index in range(14):
        section_id = order[physical_index]
        offset = physical_index * SECTION_SIZE
        data = bytearray(SECTION_SIZES[section_id])
        if section_id == 0:
            data[0:8] = padded_name
            data[8] = 0
            struct.pack_into("<H", data, 0x0A, trainer_id)
            struct.pack_into("<H", data, 0x0C, secret_id)
            if marker:
                data[0x100] = marker
        block[offset : offset + len(data)] = data
        struct.pack_into("<H", block, offset + 0xFF4, section_id)
        struct.pack_into("<H", block, offset + 0xFF6, _checksum(bytes(data)))
        block[offset + 0xFF8 : offset + 0xFFC] = SIGNATURE
        if physical_index == 13:
            struct.pack_into("<I", block, offset + 0xFFC, save_index)
    return bytes(block)


def make_core(
    save_index: int = 1,
    name: bytes = b"RILEY",
    trainer_id: int = 12345,
    secret_id: int = 54321,
    marker: int = 0,
) -> bytes:
    block0 = make_block(0, name, trainer_id, secret_id, marker)
    block1 = make_block(save_index, name, trainer_id, secret_id, marker)
    return block0 + block1 + b"\x00" * TRAILER


def make_core_from_blocks(block0: bytes, block1: bytes) -> bytes:
    return block0 + block1 + b"\x00" * TRAILER
