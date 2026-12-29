import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from pbg3.saves import sha256_bytes
from pbg3.stats import (
    LiveStats,
    format_duration,
    format_filter_match,
    format_hit_marker,
    format_shiny,
    format_stats,
    shiny_warning,
)
from tests.test_cart import make_save, make_save_with_rtc


SAMPLE_SHINY = {
    "phase": {
        "encounters": 3537,
        "start_time": "2026-12-06T19:51:16.939232+00:00",
        "end_time": "2026-12-06T20:34:42.444575+00:00",
    },
    "shiny_encounter": {
        "pokemon": {
            "species": {"name": "Treecko"},
            "nature": {"name": "Mild"},
            "ability": {"name": "Overgrow"},
            "gender": "female",
            "ivs": {
                "hp": 20,
                "attack": 25,
                "defence": 13,
                "speed": 27,
                "special_attack": 22,
                "special_defence": 11,
            },
            "shiny_value": 6,
        }
    },
}


SAMPLE_FILTER_ENTRY = {
    "encounter_id": 51,
    "matching_custom_catch_filters": "Competitive Latios (Timid, IV sum 170)",
    "pokemon": {
        "species": {"name": "Latios"},
        "level": 40,
        "nature": {"name": "Timid"},
        "ability": {"name": "Levitate"},
        "held_item": None,
        "ivs": {
            "hp": 31,
            "attack": 30,
            "defence": 31,
            "special_attack": 31,
            "special_defence": 30,
            "speed": 31,
        },
        "evs": {
            "hp": 0,
            "attack": 0,
            "defence": 0,
            "special_attack": 0,
            "special_defence": 0,
            "speed": 0,
        },
        "stats": {
            "hp": 121,
            "attack": 90,
            "defence": 100,
            "special_attack": 130,
            "special_defence": 110,
            "speed": 110,
        },
        "hidden_power_type": {"name": "Ice"},
        "hidden_power_damage": 70,
        "shiny_value": 1234,
    },
}


class StatsFormatTests(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(
            format_duration(
                "2026-12-06T19:51:16.939232+00:00",
                "2026-12-06T20:34:42.444575+00:00",
            ),
            "00:43:25",
        )

    def test_stats_line(self):
        line = format_stats(
            {
                "current_phase": {"encounters": 1234, "start_time": "2026-12-06T19:51:16+00:00"},
                "totals": {"total_encounters": 5678, "shiny_encounters": 1},
            },
            {"bot_mode": "Starters", "current_fps": 0},
        )
        self.assertIn("phase 1,234 encounters", line)
        self.assertIn("total 5,678", line)
        self.assertIn("shiny 1", line)
        self.assertIn("mode Starters", line)

    def test_shiny_line(self):
        line = format_shiny(SAMPLE_SHINY)
        self.assertIn("Treecko", line)
        self.assertIn("female", line)
        self.assertIn("Mild", line)
        self.assertIn("Overgrow", line)
        self.assertIn("IV 118", line)
        self.assertIn("SV 6", line)
        self.assertIn("3,537 encounters", line)
        self.assertIn("00:43:25", line)

    def test_filter_line_includes_all_stats(self):
        line = format_filter_match(SAMPLE_FILTER_ENTRY)
        self.assertIn("[FILTER] Latios", line)
        self.assertIn("Competitive Latios", line)
        self.assertIn("Timid", line)
        self.assertIn("Levitate", line)
        self.assertIn("IVs HP 31 Atk 30 Def 31 SpA 31 SpD 30 Spe 31", line)
        self.assertIn("EVs HP 0 Atk 0 Def 0 SpA 0 SpD 0 Spe 0", line)
        self.assertIn("Stats HP 121 Atk 90 Def 100 SpA 130 SpD 110 Spe 110", line)
        self.assertIn("HP Ice 70", line)
        self.assertIn("SV 1234", line)

    def test_hit_marker_line_uses_hit_prefix_and_value_fallback(self):
        entry = dict(SAMPLE_FILTER_ENTRY)
        entry["matching_custom_catch_filters"] = None
        entry["value"] = "Shiny"
        line = format_hit_marker(entry)
        self.assertIn("[HIT] Latios", line)
        self.assertIn("Shiny", line)


class ShinyWarningTests(unittest.TestCase):
    def _snapshot(self, directory: Path, when: datetime) -> tuple[Path, str]:
        core = make_save()
        snapshot = directory / "snapshot.sav"
        snapshot.write_bytes(make_save_with_rtc())
        stamp = when.timestamp()
        os.utime(snapshot, (stamp, stamp))
        return snapshot, sha256_bytes(core)

    def test_synced_save_after_shiny_is_quiet(self):
        with tempfile.TemporaryDirectory() as directory:
            saves = Path(directory)
            _, digest = self._snapshot(saves, datetime(2026, 12, 6, 21, 0, tzinfo=timezone.utc))
            self.assertIsNone(shiny_warning([SAMPLE_SHINY], saves, digest))

    def test_synced_save_before_shiny_warns(self):
        with tempfile.TemporaryDirectory() as directory:
            saves = Path(directory)
            _, digest = self._snapshot(saves, datetime(2026, 12, 6, 20, 0, tzinfo=timezone.utc))
            warning = shiny_warning([SAMPLE_SHINY], saves, digest)
            self.assertIsNotNone(warning)
            self.assertIn("predates this shiny", warning)

    def test_newer_unsynced_save_warns(self):
        with tempfile.TemporaryDirectory() as directory:
            saves = Path(directory)
            self._snapshot(saves, datetime(2026, 12, 6, 21, 0, tzinfo=timezone.utc))
            warning = shiny_warning([SAMPLE_SHINY], saves, "0" * 64)
            self.assertIsNotNone(warning)
            self.assertIn("not synced", warning)

    def test_shiny_notification_is_not_duplicated(self):
        emulator = {"bot_mode": "Manual", "current_fps": 60}
        stats = {
            "current_phase": {"encounters": 0},
            "totals": {"total_encounters": 3537, "shiny_encounters": 1},
        }

        def fake_fetch(port, path, timeout=2.0):
            if path == "/emulator":
                return emulator
            if path == "/stats":
                return stats
            if path == "/shiny_log":
                return [SAMPLE_SHINY]
            return None

        output: list[str] = []
        with patch("pbg3.stats.fetch_json", side_effect=fake_fetch):
            live = LiveStats(1, output=output.append)
            live._last_shiny_count = 0
            live.tick()
            live.tick()

        self.assertEqual(sum(1 for line in output if "[SHINY]" in line), 1)

    def test_shiny_event_is_appended_to_persistent_log_once(self):
        with tempfile.TemporaryDirectory() as directory:
            log_path = Path(directory) / "shiny-ruby.log"
            emulator = {"bot_mode": "Manual", "current_fps": 60}
            stats = {
                "current_phase": {"encounters": 0},
                "totals": {"total_encounters": 3537, "shiny_encounters": 1},
            }

            def fake_fetch(port, path, timeout=2.0):
                if path == "/emulator":
                    return emulator
                if path == "/stats":
                    return stats
                if path == "/shiny_log":
                    return [SAMPLE_SHINY]
                return None

            output: list[str] = []
            with patch("pbg3.stats.fetch_json", side_effect=fake_fetch):
                live = LiveStats(1, output=output.append, shiny_log_path=log_path)
                live._last_shiny_count = 0
                live.tick()
                live.tick()

            content = log_path.read_text()
            self.assertEqual(content.count("[SHINY] Treecko"), 1)
            self.assertIn("3,537 encounters", content)

    def test_filter_match_prints_once_with_all_stats(self):
        emulator = {"bot_mode": "Manual", "current_fps": 60}
        stats = {
            "current_phase": {"encounters": 0},
            "totals": {"total_encounters": 10, "shiny_encounters": 0},
        }
        old_entry = {"encounter_id": 50, "matching_custom_catch_filters": None, "pokemon": {}}

        def fake_fetch(port, path, timeout=2.0):
            if path == "/emulator":
                return emulator
            if path == "/stats":
                return stats
            if path == "/shiny_log":
                return []
            if path == "/encounter_log":
                return [SAMPLE_FILTER_ENTRY, old_entry]
            return None

        output: list[str] = []
        with patch("pbg3.stats.fetch_json", side_effect=fake_fetch):
            live = LiveStats(1, output=output.append)
            live._last_shiny_count = 0
            live._last_encounter_id = 50
            live.tick()
            live.tick()

        lines = [line for line in output if "[FILTER]" in line]
        self.assertEqual(len(lines), 1)
        self.assertIn("IVs HP 31 Atk 30 Def 31 SpA 31 SpD 30 Spe 31", lines[0])
        self.assertIn("Stats HP 121", lines[0])


if __name__ == "__main__":
    unittest.main()
