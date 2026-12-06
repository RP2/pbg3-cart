import struct
import unittest

from pbg3.save_identity import (
    SaveIdentityError,
    read_save_identity,
    save_fingerprint,
)
from tests.save_factory import make_block, make_core, make_core_from_blocks


class SaveIdentityTests(unittest.TestCase):
    def test_reads_trainer_identity(self):
        identity = read_save_identity(make_core(name=b"RILEY", trainer_id=12345, secret_id=54321))
        self.assertEqual(identity.name_bytes, b"RILEY\xff\xff\xff")
        self.assertEqual(identity.trainer_id, 12345)
        self.assertEqual(identity.secret_id, 54321)

    def test_fingerprint_stable_across_save_progress(self):
        first = save_fingerprint(make_core(save_index=1, marker=0), "BPEE")
        second = save_fingerprint(make_core(save_index=2, marker=99), "BPEE")
        self.assertEqual(first, second)

    def test_fingerprint_changes_with_trainer_data(self):
        first = save_fingerprint(make_core(trainer_id=12345), "BPEE")
        second = save_fingerprint(make_core(trainer_id=60000), "BPEE")
        third = save_fingerprint(make_core(name=b"OTHER"), "BPEE")
        self.assertNotEqual(first, second)
        self.assertNotEqual(first, third)

    def test_fingerprint_includes_game_code(self):
        self.assertNotEqual(
            save_fingerprint(make_core(), "BPEE"),
            save_fingerprint(make_core(), "AXVE"),
        )

    def test_uses_higher_save_index(self):
        core = make_core_from_blocks(
            make_block(1, name=b"OLD"),
            make_block(2, name=b"NEW"),
        )
        identity = read_save_identity(core)
        self.assertEqual(identity.name_bytes, b"NEW\xff\xff\xff\xff\xff")

    def test_rotated_section_order(self):
        rotation = [12, 13, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
        core = make_core_from_blocks(
            make_block(1, name=b"OLD", rotation=rotation),
            make_block(2, name=b"NEW", rotation=rotation),
        )
        identity = read_save_identity(core)
        self.assertEqual(identity.name_bytes, b"NEW\xff\xff\xff\xff\xff")

    def test_invalid_save_is_refused(self):
        data = bytearray(make_core())
        data[0xFF8:0xFFC] = b"BAD!"
        data[0xE000 + 0xFF8 : 0xE000 + 0xFFC] = b"BAD!"
        with self.assertRaises(SaveIdentityError):
            read_save_identity(bytes(data))

    def test_wrong_size_is_refused(self):
        with self.assertRaises(SaveIdentityError):
            read_save_identity(b"\x00" * 100)


if __name__ == "__main__":
    unittest.main()
