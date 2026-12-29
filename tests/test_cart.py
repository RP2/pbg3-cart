import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from pbg3.cart import (
    CartError,
    add_cart,
    list_profiles,
    load_profile,
    parse_flashgbx_info,
    refresh_profile_from_cart,
    remove_cart,
    set_competitive_filter,
    set_pause_on_hit,
)
from pbg3.save_identity import save_fingerprint
from pbg3.saves import BOT_SAVE_SIZE, CART_SAVE_SIZE, sha256_bytes
from tests.save_factory import make_core
from tests.test_rom import make_rom


def make_save() -> bytes:
    return make_core()


def make_save_with_rtc() -> bytes:
    trailer = b"\xaa" * (BOT_SAVE_SIZE - CART_SAVE_SIZE)
    return make_save() + trailer


def make_info(
    game_code: str = "BPEE",
    revision: int = 0,
    rom_size_mib: int = 16,
    rtc: str = "2026-12-06 10:00:00",
    game_name: str = "Pokemon - Emerald Version (USA, Europe)",
    platform: str = "Game Boy Advance",
    boot_logo: str = "OK",
    header_checksum: str = "Valid (0x72)",
) -> str:
    return (
        f"Platform:                {platform}\n"
        f"Game Name:               {game_name}\n"
        f"Game Code and Revision:  AGB-{game_code}-{revision}\n"
        f"Real Time Clock:         {rtc}\n"
        f"Boot Logo:               {boot_logo}\n"
        f"Header Checksum:         {header_checksum}\n"
        f"ROM Size:                {rom_size_mib} MiB\n"
        f"Save Type:               1M FLASH (128 KiB)\n"
    )


class FakeBackend:
    def __init__(
        self,
        rom: bytes,
        save: bytes,
        info: str | None = None,
        warning: str = "",
        fail_rom: bool = False,
    ):
        self.rom = rom
        self.save = save
        self.info_text = info if info is not None else make_info()
        self.warning = warning
        self.fail_rom = fail_rom
        self.rom_calls = 0

    def info(self):
        return SimpleNamespace(ok=True, stdout=self.info_text, stderr="")

    def backup_rom(self, path: Path, expected_size=None, progress=None) -> object:
        self.rom_calls += 1
        if self.fail_rom:
            raise AssertionError("ROM dump should not run")
        path.write_bytes(self.rom)
        if progress:
            progress(len(self.rom), expected_size)
        return SimpleNamespace(ok=True, stdout=self.warning, stderr="")

    def backup_save(self, path: Path) -> object:
        path.write_bytes(self.save)
        return SimpleNamespace(ok=True, stdout="", stderr="")


class CartInfoTests(unittest.TestCase):
    def test_parses_emerald_info(self):
        info = parse_flashgbx_info(make_info())
        self.assertEqual(info.game_code, "BPEE")
        self.assertEqual(info.revision, 0)
        self.assertEqual(info.rom_size, 16 * 1024 * 1024)
        self.assertTrue(info.has_rtc)
        self.assertEqual(info.rtc_time, datetime(2026, 12, 6, 10, 0, 0))
        self.assertEqual(info.platform, "Game Boy Advance")

    def test_rtc_not_available(self):
        info = parse_flashgbx_info(make_info(rtc="Not available"))
        self.assertFalse(info.has_rtc)
        self.assertIsNone(info.rtc_time)

    def test_rejects_dmg_platform(self):
        with self.assertRaises(CartError):
            parse_flashgbx_info(make_info(platform="Game Boy or Game Boy Color"))

    def test_rejects_invalid_boot_logo(self):
        with self.assertRaises(CartError):
            parse_flashgbx_info(make_info(boot_logo="Invalid"))

    def test_rejects_invalid_header_checksum(self):
        with self.assertRaises(CartError):
            parse_flashgbx_info(make_info(header_checksum="Invalid (0x00)"))

    def test_missing_game_code_is_an_error(self):
        text = make_info().replace("Game Code and Revision:  AGB-BPEE-0\n", "")
        with self.assertRaises(CartError):
            parse_flashgbx_info(text)


class CartProfileTests(unittest.TestCase):
    def test_add_cart_dumps_once_and_creates_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            roms = root / "roms"
            backend = FakeBackend(make_rom(), make_save())
            profile = add_cart(root / "data", roms, "emerald", backend)

            self.assertEqual(profile.label, "emerald")
            self.assertEqual(profile.game_code, "BPEE")
            self.assertEqual(profile.platform, "gba")
            self.assertEqual(profile.rom_source, "dumped")
            self.assertEqual(profile.save_size, CART_SAVE_SIZE)
            self.assertFalse(profile.has_rtc)
            self.assertTrue(profile.writable)
            self.assertEqual(profile.fingerprint, save_fingerprint(make_save(), "BPEE"))
            self.assertTrue((roms / profile.rom_file).is_file())
            self.assertTrue((root / "data" / "carts" / "emerald" / "cart-save.sav").is_file())
            self.assertEqual(load_profile(root / "data", "emerald"), profile)
            self.assertEqual(len(list_profiles(root / "data")), 1)

    def test_reuses_cached_rom_without_dumping(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            roms = root / "roms"
            roms.mkdir()
            cached = roms / "Pokemon - Emerald Version (USA, Europe).gba"
            cached.write_bytes(make_rom())
            backend = FakeBackend(make_rom(), make_save(), fail_rom=True)

            profile = add_cart(root / "data", roms, "emerald", backend)

            self.assertEqual(profile.rom_source, "cached")
            self.assertEqual(profile.rom_file, cached.name)
            self.assertEqual(backend.rom_calls, 0)

    def test_second_add_reuses_first_dump(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            roms = root / "roms"
            add_cart(root / "data", roms, "emerald", FakeBackend(make_rom(), make_save()))
            backend = FakeBackend(make_rom(), make_save(), fail_rom=True)
            profile = add_cart(root / "data", roms, "emerald-2", backend)
            self.assertEqual(profile.rom_source, "cached")
            self.assertEqual(backend.rom_calls, 0)

    def test_add_cart_preserves_rtc_trailer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            save = make_save_with_rtc()
            profile = add_cart(root / "data", root / "roms", "emerald", FakeBackend(make_rom(), save))

            self.assertTrue(profile.has_rtc)
            self.assertEqual(profile.save_size, BOT_SAVE_SIZE)
            self.assertEqual(profile.save_sha256, sha256_bytes(make_save()))
            self.assertEqual(
                (root / "data" / "carts" / "emerald" / "cart-save.sav").read_bytes(), save
            )

    def test_duplicate_label_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backend = FakeBackend(make_rom(), make_save())
            add_cart(root / "data", root / "roms", "emerald", backend)
            with self.assertRaises(CartError):
                add_cart(root / "data", root / "roms", "emerald", backend)

    def test_wrong_save_size_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            backend = FakeBackend(make_rom(), make_save()[:-1])
            with self.assertRaises(CartError):
                add_cart(Path(directory) / "data", Path(directory) / "roms", "emerald", backend)

    def test_blank_save_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            for blank in (b"\x00" * CART_SAVE_SIZE, b"\xff" * CART_SAVE_SIZE):
                with self.assertRaises(CartError):
                    add_cart(
                        Path(directory) / "data",
                        Path(directory) / "roms",
                        "emerald",
                        FakeBackend(make_rom(), blank),
                    )

    def test_unknown_game_is_refused_by_default(self):
        with tempfile.TemporaryDirectory() as directory:
            backend = FakeBackend(
                make_rom(game_code="XXXX"),
                make_save(),
                info=make_info(game_code="XXXX"),
            )
            with self.assertRaises(CartError):
                add_cart(Path(directory) / "data", Path(directory) / "roms", "unknown", backend)

    def test_unknown_game_can_be_allowed(self):
        with tempfile.TemporaryDirectory() as directory:
            backend = FakeBackend(
                make_rom(game_code="XXXX"),
                make_save(),
                info=make_info(game_code="XXXX"),
            )
            profile = add_cart(
                Path(directory) / "data",
                Path(directory) / "roms",
                "unknown",
                backend,
                allow_unknown_rom=True,
            )
            self.assertEqual(profile.game_code, "XXXX")
            self.assertFalse(profile.writable)

    def test_bad_rom_checksum_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            warning = "The ROM backup is complete, but the checksum doesn’t match the known database entry.\n"
            backend = FakeBackend(make_rom(), make_save(), warning=warning)
            with self.assertRaises(CartError):
                add_cart(Path(directory) / "data", Path(directory) / "roms", "emerald", backend)

    def test_invalid_label_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(CartError):
                add_cart(
                    Path(directory) / "data",
                    Path(directory) / "roms",
                    "../escape",
                    FakeBackend(make_rom(), make_save()),
                )


class RefreshTests(unittest.TestCase):
    def test_refresh_updates_baseline_and_saved_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backend = FakeBackend(make_rom(), make_save_with_rtc())
            add_cart(root / "data", root / "roms", "emerald", backend)

            new_core = make_core(save_index=2)
            new_save = new_core + b"\xbb" * 16
            backend.save = new_save
            updated = refresh_profile_from_cart(root / "data", "emerald", backend)

            self.assertEqual(updated.save_sha256, sha256_bytes(new_core))
            self.assertEqual(updated.last_synced_sha256, sha256_bytes(new_core))
            self.assertEqual(
                (root / "data" / "carts" / "emerald" / "cart-save.sav").read_bytes(),
                new_save,
            )

    def test_refresh_refuses_new_game_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backend = FakeBackend(make_rom(), make_save_with_rtc())
            add_cart(root / "data", root / "roms", "emerald", backend)
            backend.save = make_core(trainer_id=60000) + b"\xbb" * 16

            with self.assertRaises(CartError):
                refresh_profile_from_cart(root / "data", "emerald", backend)

    def test_refresh_refuses_wrong_game(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backend = FakeBackend(make_rom(), make_save_with_rtc())
            add_cart(root / "data", root / "roms", "emerald", backend)
            backend.info_text = make_info(game_code="BPRE")

            with self.assertRaises(CartError):
                refresh_profile_from_cart(root / "data", "emerald", backend)

    def test_refresh_refuses_blank_save(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            backend = FakeBackend(make_rom(), make_save_with_rtc())
            add_cart(root / "data", root / "roms", "emerald", backend)
            backend.save = b"\xff" * CART_SAVE_SIZE

            with self.assertRaises(CartError):
                refresh_profile_from_cart(root / "data", "emerald", backend)


class CompetitiveFilterSettingTests(unittest.TestCase):
    def test_competitive_filter_defaults_off_and_can_toggle_on(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            backend = FakeBackend(make_rom(), make_save_with_rtc())
            profile = add_cart(data, root / "roms", "emerald", backend)
            self.assertFalse(profile.competitive_filter)

            updated = set_competitive_filter(data, "emerald", True)

            self.assertTrue(updated.competitive_filter)
            self.assertTrue(load_profile(data, "emerald").competitive_filter)
            raw = profile.to_dict()
            raw.pop("competitive_filter")
            from pbg3.cart import CartProfile

            self.assertFalse(CartProfile.from_dict(raw).competitive_filter)
            self.assertTrue(profile.pause_on_hit)
            updated = set_pause_on_hit(data, "emerald", False)
            self.assertFalse(updated.pause_on_hit)
            self.assertFalse(load_profile(data, "emerald").pause_on_hit)
            raw = profile.to_dict()
            raw.pop("pause_on_hit")
            self.assertTrue(CartProfile.from_dict(raw).pause_on_hit)


class RemoveCartTests(unittest.TestCase):
    def test_remove_cart_deletes_profile_bot_profile_and_matching_logs_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            bot = root / "pokebot"
            backend = FakeBackend(make_rom(), make_save_with_rtc())
            add_cart(data, bot / "roms", "ruby", backend)
            add_cart(data, bot / "roms", "ruby-2", backend)

            bot_profile = bot / "profiles" / "pbg3-ruby-2"
            bot_profile.mkdir(parents=True)
            logs = data / "logs"
            logs.mkdir()
            duplicate_log = logs / "pbg3-ruby-2-20261228T122525.log"
            duplicate_log.write_text("duplicate")
            original_log = logs / "pbg3-ruby-20261228T122525.log"
            original_log.write_text("original")
            unrelated_log = logs / "pbg3-ruby-2-not-a-log.log"
            unrelated_log.write_text("keep")

            removed = remove_cart(data, "ruby-2", bot)

            self.assertFalse((data / "carts" / "ruby-2").exists())
            self.assertFalse(bot_profile.exists())
            self.assertFalse(duplicate_log.exists())
            self.assertTrue((data / "carts" / "ruby").is_dir())
            self.assertTrue(original_log.exists())
            self.assertTrue(unrelated_log.exists())
            self.assertTrue((bot / "roms").is_dir())
            self.assertNotIn(bot / "roms", removed)

    def test_remove_cart_keeps_prefixed_other_profile_logs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            bot = root / "pokebot"
            backend = FakeBackend(make_rom(), make_save_with_rtc())
            add_cart(data, bot / "roms", "ruby", backend)
            add_cart(data, bot / "roms", "ruby-2", backend)
            logs = data / "logs"
            logs.mkdir()
            other_log = logs / "pbg3-ruby-2-20261228T122525.log"
            other_log.write_text("other")

            remove_cart(data, "ruby")

            self.assertTrue(other_log.exists())

    def test_remove_missing_cart_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(CartError):
                remove_cart(Path(directory) / "data", "missing")


if __name__ == "__main__":
    unittest.main()
