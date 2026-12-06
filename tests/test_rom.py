import unittest

from pbg3.rom import RomHeaderError, parse_rom_header


def make_rom(game_code: str = "BPEE", title: str = "POKEMON EMER", size: int = 0x1000) -> bytes:
    data = bytearray(size)
    encoded_title = title.encode("ascii")
    data[0xA0 : 0xA0 + len(encoded_title)] = encoded_title
    data[0xAC:0xB0] = game_code.encode("ascii")
    data[0xB0:0xB2] = b"01"
    data[0xBC] = 0
    data[0xBD] = (-(0x19 + sum(data[0xA0:0xBD]))) & 0xFF
    return bytes(data)


class RomHeaderTests(unittest.TestCase):
    def test_parses_known_header(self):
        header = parse_rom_header(make_rom())
        self.assertEqual(header.title, "POKEMON EMER")
        self.assertEqual(header.game_code, "BPEE")
        self.assertEqual(header.maker_code, "01")
        self.assertEqual(header.revision, 0)
        self.assertTrue(header.is_supported)
        self.assertEqual(header.game_name, "Pokemon Emerald (USA, Europe)")

    def test_rejects_bad_checksum(self):
        data = bytearray(make_rom())
        data[0xBD] ^= 0xFF
        with self.assertRaises(RomHeaderError):
            parse_rom_header(bytes(data))

    def test_rejects_short_rom(self):
        with self.assertRaises(RomHeaderError):
            parse_rom_header(b"\x00" * 0x10)

    def test_unknown_game_code_is_parsed_but_not_supported(self):
        header = parse_rom_header(make_rom(game_code="XXXX"))
        self.assertEqual(header.game_code, "XXXX")
        self.assertFalse(header.is_supported)
        self.assertIsNone(header.game_name)


if __name__ == "__main__":
    unittest.main()
