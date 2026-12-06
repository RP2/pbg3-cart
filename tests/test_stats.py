import unittest
from datetime import datetime

from pbg3.stats import format_duration, format_shiny, format_stats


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


if __name__ == "__main__":
    unittest.main()
