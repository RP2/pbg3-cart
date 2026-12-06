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


if __name__ == "__main__":
    unittest.main()
