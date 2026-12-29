import importlib.util
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


def load_filter():
    path = (
        Path(__file__).resolve().parents[1] / "plugins" / "pbg3_custom_catch_filters.py"
    )
    spec = importlib.util.spec_from_file_location("pbg3_custom_catch_filters", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module.custom_catch_filters


class FakeIvs:
    def __init__(
        self,
        hp=31,
        attack=31,
        defence=31,
        speed=31,
        special_attack=31,
        special_defence=31,
    ):
        self.hp = hp
        self.attack = attack
        self.defence = defence
        self.speed = speed
        self.special_attack = special_attack
        self.special_defence = special_defence

    def sum(self):
        return (
            self.hp
            + self.attack
            + self.defence
            + self.speed
            + self.special_attack
            + self.special_defence
        )


def make_pokemon(
    species: str,
    nature: str,
    ivs: FakeIvs,
    *,
    ability: str | None = None,
    hidden_power: str | None = None,
    hidden_power_damage: int = 70,
):
    return SimpleNamespace(
        species=SimpleNamespace(name=species),
        nature=SimpleNamespace(name=nature),
        ivs=ivs,
        ability=SimpleNamespace(name=ability) if ability else None,
        hidden_power_type=SimpleNamespace(name=hidden_power) if hidden_power else None,
        hidden_power_damage=hidden_power_damage,
    )


class CustomCatchFilterTests(unittest.TestCase):
    def setUp(self):
        self.filter = load_filter()

    def test_matches_competitive_metagross(self):
        pokemon = make_pokemon("Metagross", "Adamant", FakeIvs())
        result = self.filter(pokemon)
        self.assertIn("Competitive Metagross", result)

    def test_rejects_wrong_nature_or_low_key_iv(self):
        ivs = FakeIvs(hp=30, attack=31, defence=30, speed=31, special_attack=30, special_defence=30)
        self.assertFalse(self.filter(make_pokemon("Metagross", "Modest", ivs)))
        self.assertFalse(
            self.filter(
                make_pokemon("Metagross", "Adamant", FakeIvs(attack=20, speed=31))
            )
        )
        self.assertFalse(
            self.filter(
                make_pokemon("Metagross", "Adamant", FakeIvs(attack=29, speed=31))
            )
        )

    def test_matches_roamer_when_competitive_filter_enabled(self):
        with patch.dict(os.environ, {"PBG3_COMPETITIVE_FILTER": "1"}):
            result = self.filter(make_pokemon("Latios", "Timid", FakeIvs()))
        self.assertIn("Competitive Latios", result)

    def test_environment_toggle_disables_competitive_matches(self):
        with patch.dict(os.environ, {"PBG3_COMPETITIVE_FILTER": "0"}):
            self.assertFalse(
                self.filter(make_pokemon("Metagross", "Adamant", FakeIvs()))
            )
            self.assertFalse(
                self.filter(make_pokemon("Latios", "Timid", FakeIvs()))
            )

    def test_matches_base_form_for_starters_gifts_and_eggs(self):
        charmander = make_pokemon("Charmander", "Timid", FakeIvs())
        self.assertIn("Charmander -> Charizard", self.filter(charmander))

        beldum = make_pokemon("Beldum", "Adamant", FakeIvs())
        self.assertIn("Beldum -> Metagross", self.filter(beldum))

        feebas = make_pokemon("Feebas", "Bold", FakeIvs())
        self.assertIn("Feebas -> Milotic", self.filter(feebas))

    def test_middle_evolutions_are_not_hunted(self):
        ivs = FakeIvs(
            hp=30,
            attack=30,
            defence=30,
            speed=31,
            special_attack=31,
            special_defence=30,
        )
        self.assertFalse(self.filter(make_pokemon("Charmeleon", "Timid", ivs)))

    def test_battle_frontier_banned_pokemon_are_not_targets(self):
        ivs = FakeIvs(
            hp=30,
            attack=30,
            defence=30,
            speed=31,
            special_attack=31,
            special_defence=30,
        )
        banned = {
            "Mewtwo": "Timid",
            "Celebi": "Timid",
            "Jirachi": "Timid",
            "Kyogre": "Timid",
            "Groudon": "Adamant",
            "Rayquaza": "Adamant",
        }
        for species, nature in banned.items():
            self.assertFalse(self.filter(make_pokemon(species, nature, ivs)))

    def test_eevee_can_match_multiple_evolution_targets(self):
        jolteon = make_pokemon("Eevee", "Timid", FakeIvs(), hidden_power="Ice")
        self.assertIn("Eevee -> Jolteon", self.filter(jolteon))

        shared = make_pokemon("Eevee", "Bold", FakeIvs())
        result = self.filter(shared)
        self.assertIn("Vaporeon", result)
        self.assertIn("Umbreon", result)
        self.assertIn("SpA>=30", result)
        self.assertIn("HP>=30", result)
        self.assertIn("Def>=30", result)

        umbreon = make_pokemon(
            "Eevee", "Careful", FakeIvs(special_attack=10)
        )
        result = self.filter(umbreon)
        self.assertIn("Umbreon", result)
        self.assertNotIn("Vaporeon", result)

    def test_keeps_perfect_iv_fallback_only(self):
        perfect = make_pokemon("Pidgey", "Hardy", FakeIvs())
        self.assertIn("perfect IVs", self.filter(perfect))
        zero = make_pokemon("Pidgey", "Hardy", FakeIvs(0, 0, 0, 0, 0, 0))
        self.assertFalse(self.filter(zero))
        identical = make_pokemon("Pidgey", "Hardy", FakeIvs(12, 12, 12, 12, 12, 12))
        self.assertFalse(self.filter(identical))

    def test_returns_false_for_ordinary_encounter(self):
        ivs = FakeIvs(10, 12, 11, 9, 13, 8)
        self.assertFalse(self.filter(make_pokemon("Zigzagoon", "Modest", ivs)))

    def test_ability_requirement(self):
        ivs = FakeIvs(hp=30, attack=30, defence=30, speed=31, special_attack=31, special_defence=30)
        good = make_pokemon("Starmie", "Timid", ivs, ability="Natural Cure")
        result = self.filter(good)
        self.assertIn("Competitive Starmie", result)
        self.assertIn("Ability Natural Cure", result)
        bad = make_pokemon("Starmie", "Timid", ivs, ability="Illuminate")
        self.assertFalse(self.filter(bad))

    def test_hidden_power_requirement(self):
        ivs = FakeIvs(hp=30, attack=30, defence=30, speed=31, special_attack=31, special_defence=30)
        good = make_pokemon(
            "Zapdos", "Timid", ivs, hidden_power="Ice", hidden_power_damage=70
        )
        result = self.filter(good)
        self.assertIn("Competitive Zapdos", result)
        self.assertIn("HP Grass/Ice 70+", result)
        wrong_type = make_pokemon(
            "Zapdos", "Timid", ivs, hidden_power="Water", hidden_power_damage=70
        )
        self.assertFalse(self.filter(wrong_type))
        weak = make_pokemon(
            "Zapdos", "Timid", ivs, hidden_power="Ice", hidden_power_damage=60
        )
        self.assertFalse(self.filter(weak))

    def test_calm_rest_zapdos_does_not_require_hidden_power(self):
        ivs = FakeIvs(
            hp=31,
            attack=30,
            defence=30,
            speed=30,
            special_attack=30,
            special_defence=31,
        )
        pokemon = make_pokemon("Zapdos", "Calm", ivs)
        result = self.filter(pokemon)
        self.assertIn("Competitive Zapdos", result)
        self.assertIn("Calm", result)

    def test_audited_ability_and_optional_hidden_power_variants(self):
        ivs = FakeIvs(
            hp=31,
            attack=30,
            defence=31,
            speed=31,
            special_attack=31,
            special_defence=30,
        )
        skarmory = make_pokemon("Skarmory", "Impish", ivs, ability="Keen Eye")
        self.assertIn("Competitive Skarmory", self.filter(skarmory))

        houndoom = make_pokemon(
            "Houndoom",
            "Hasty",
            ivs,
            ability="Flash Fire",
            hidden_power="Fighting",
            hidden_power_damage=70,
        )
        self.assertIn("Competitive Houndoom", self.filter(houndoom))
        houndoom_other_hp = make_pokemon(
            "Houndoom",
            "Hasty",
            ivs,
            ability="Flash Fire",
            hidden_power="Water",
            hidden_power_damage=60,
        )
        self.assertIn("Competitive Houndoom", self.filter(houndoom_other_hp))

        gyarados = make_pokemon(
            "Gyarados",
            "Adamant",
            ivs,
            hidden_power="Water",
            hidden_power_damage=60,
        )
        self.assertIn("Competitive Gyarados", self.filter(gyarados))

        magneton = make_pokemon(
            "Magneton",
            "Modest",
            ivs,
            ability="Magnet Pull",
            hidden_power="Grass",
            hidden_power_damage=70,
        )
        self.assertIn("Competitive Magneton", self.filter(magneton))


if __name__ == "__main__":
    unittest.main()
