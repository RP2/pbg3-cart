import hashlib
import tempfile
import unittest
from pathlib import Path

from pbg3.saves import (
    BOT_SAVE_SIZE,
    CART_SAVE_SIZE,
    EMPTY_RTC_TRAILER,
    RTC_TRAILER_SIZE,
    SaveFormatError,
    bot_save_from_cart,
    cart_save_from_backup,
    cart_save_from_bot,
    rtc_trailer_from_backup,
    rtc_trailer_from_bot,
    sha256_bytes,
    sha256_file,
)


def make_cart_save() -> bytes:
    return bytes(range(256)) * (CART_SAVE_SIZE // 256)


class SaveFormatTests(unittest.TestCase):
    def test_cart_save_from_bot_strips_rtc_trailer(self):
        cart = make_cart_save()
        trailer = b"\x12" * RTC_TRAILER_SIZE
        self.assertEqual(len(cart + trailer), BOT_SAVE_SIZE)
        self.assertEqual(cart_save_from_bot(cart + trailer), cart)

    def test_rtc_trailer_from_bot_returns_last_16_bytes(self):
        cart = make_cart_save()
        trailer = bytes(range(RTC_TRAILER_SIZE))
        self.assertEqual(rtc_trailer_from_bot(cart + trailer), trailer)

    def test_bot_save_from_cart_appends_explicit_trailer(self):
        cart = make_cart_save()
        trailer = b"\xab" * RTC_TRAILER_SIZE
        self.assertEqual(bot_save_from_cart(cart, trailer), cart + trailer)

    def test_bot_save_from_cart_defaults_to_empty_trailer(self):
        cart = make_cart_save()
        self.assertEqual(bot_save_from_cart(cart), cart + EMPTY_RTC_TRAILER)

    def test_wrong_sizes_are_rejected(self):
        with self.assertRaises(SaveFormatError):
            cart_save_from_bot(make_cart_save())
        with self.assertRaises(SaveFormatError):
            rtc_trailer_from_bot(make_cart_save())
        with self.assertRaises(SaveFormatError):
            bot_save_from_cart(make_cart_save()[:-1])
        with self.assertRaises(SaveFormatError):
            bot_save_from_cart(make_cart_save(), b"\x00" * (RTC_TRAILER_SIZE - 1))

    def test_backup_without_rtc_has_no_trailer(self):
        cart = make_cart_save()
        self.assertEqual(cart_save_from_backup(cart), cart)
        self.assertIsNone(rtc_trailer_from_backup(cart))

    def test_backup_with_rtc_keeps_trailer(self):
        cart = make_cart_save()
        trailer = b"\xab" * RTC_TRAILER_SIZE
        self.assertEqual(cart_save_from_backup(cart + trailer), cart)
        self.assertEqual(rtc_trailer_from_backup(cart + trailer), trailer)

    def test_backup_rejects_other_sizes(self):
        with self.assertRaises(SaveFormatError):
            cart_save_from_backup(make_cart_save()[:-1])
        with self.assertRaises(SaveFormatError):
            rtc_trailer_from_backup(b"")


class HashTests(unittest.TestCase):
    def test_sha256_bytes_matches_known_digest(self):
        self.assertEqual(
            sha256_bytes(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )

    def test_sha256_file_matches_bytes(self):
        data = b"pbg3-cart\n"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.bin"
            path.write_bytes(data)
            self.assertEqual(sha256_file(path), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    unittest.main()
