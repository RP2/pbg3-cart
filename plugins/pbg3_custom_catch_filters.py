"""Bundled competitive catch targets for all Gen 3 games.

pbg3 copies this file into each bot profile as `customcatchfilters.py`.
Tune KEY_IV and SUPPORT_IV to make hunts stricter or looser.
Shiny encounters are handled by pokebot separately and are not filtered here.
Set PBG3_COMPETITIVE_FILTER=0 (pbg3 catch-filter --off) for shiny-only hunts.
"""

import os

KEY_IV = 30
SUPPORT_IV = 24


def _build(
    natures,
    abilities=None,
    hidden_power=None,
    min_hp_damage=70,
    **ivs,
):
    return {
        "natures": frozenset(natures),
        "abilities": frozenset(abilities) if abilities else None,
        "hidden_power": frozenset(hidden_power) if hidden_power else None,
        "min_hp_damage": min_hp_damage,
        "ivs": ivs,
    }


# Species targets audited against Smogon ADV OU/UU analyses and Battle Frontier
# viability lists. Ability and Hidden Power requirements only enforce standard
# competitive choices; builds with multiple viable options allow alternatives.
# One entry can have several builds, for example physical and special sets.
TARGETS = {
    # Battle Frontier-legal legends and roamers
    "Latios": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Latias": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
        _build(("Bold", "Calm"), hp=KEY_IV, defence=KEY_IV, special_defence=SUPPORT_IV),
    ],
    "Regice": [
        _build(("Bold", "Calm"), hp=KEY_IV, defence=KEY_IV, special_defence=KEY_IV),
    ],
    "Registeel": [
        _build(("Impish", "Careful"), hp=KEY_IV, defence=KEY_IV, special_defence=KEY_IV),
    ],
    "Regirock": [
        _build(
            ("Impish", "Careful"),
            attack=SUPPORT_IV,
            hp=KEY_IV,
            defence=KEY_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    # Hoenn starters and early/gift targets
    "Sceptile": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Blaziken": [
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
        _build(
            ("Naive", "Hasty", "Rash"),
            attack=KEY_IV,
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Swampert": [
        _build(
            ("Relaxed", "Impish", "Adamant"),
            attack=KEY_IV,
            hp=KEY_IV,
            defence=KEY_IV,
            special_defence=SUPPORT_IV,
        ),
        _build(
            ("Bold", "Modest", "Rash"),
            special_attack=KEY_IV,
            hp=KEY_IV,
            defence=KEY_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Metagross": [
        _build(
            ("Adamant", "Jolly"),
            attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
            defence=SUPPORT_IV,
        ),
    ],
    "Salamence": [
        _build(
            ("Adamant", "Jolly"),
            hidden_power=("Flying",),
            attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
            defence=SUPPORT_IV,
        ),
        _build(
            ("Naive", "Hasty", "Rash"),
            hidden_power=("Grass",),
            attack=KEY_IV,
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
        _build(("Bold",), hp=KEY_IV, defence=KEY_IV, special_defence=SUPPORT_IV),
    ],
    "Gardevoir": [
        _build(
            ("Timid", "Modest"),
            abilities=("Trace",),
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Breloom": [
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Slaking": [
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Wobbuffet": [
        _build(("Bold", "Calm"), hp=KEY_IV, defence=KEY_IV, special_defence=SUPPORT_IV),
    ],
    "Milotic": [
        _build(
            ("Bold", "Calm"),
            hp=KEY_IV,
            defence=KEY_IV,
            special_defence=SUPPORT_IV,
            special_attack=SUPPORT_IV,
        ),
    ],
    "Gyarados": [
        _build(
            ("Adamant", "Jolly"),
            hidden_power=("Flying", "Ghost", "Rock"),
            attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Starmie": [
        _build(
            ("Timid", "Modest"),
            abilities=("Natural Cure",),
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Heracross": [
        _build(
            ("Adamant", "Jolly"),
            abilities=("Guts", "Swarm"),
            attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Flygon": [
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Kingdra": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Ludicolo": [
        _build(
            ("Modest", "Calm"),
            abilities=("Swift Swim", "Rain Dish"),
            special_attack=KEY_IV,
            hp=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Hariyama": [
        _build(
            ("Adamant",),
            abilities=("Guts",),
            attack=KEY_IV,
            hp=SUPPORT_IV,
            defence=SUPPORT_IV,
        ),
        _build(
            ("Impish",),
            abilities=("Thick Fat",),
            hp=KEY_IV,
            defence=KEY_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    # Kanto/Johto targets available in FRLG or by trade
    "Venusaur": [
        _build(
            ("Modest", "Calm"),
            special_attack=KEY_IV,
            hp=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
        _build(("Timid",), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Charizard": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Blastoise": [
        _build(
            ("Bold", "Calm"),
            special_attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Tyranitar": [
        _build(
            ("Adamant", "Jolly"),
            attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
        _build(
            ("Quiet", "Modest"),
            attack=SUPPORT_IV,
            special_attack=KEY_IV,
            hp=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Skarmory": [
        _build(
            ("Impish", "Careful"),
            abilities=("Keen Eye", "Sturdy"),
            hp=KEY_IV,
            defence=KEY_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Snorlax": [
        _build(
            ("Adamant", "Careful"),
            abilities=("Thick Fat", "Immunity"),
            attack=KEY_IV,
            hp=KEY_IV,
            special_defence=SUPPORT_IV,
            defence=SUPPORT_IV,
        ),
    ],
    "Blissey": [
        _build(
            ("Bold", "Calm"),
            abilities=("Natural Cure",),
            hp=KEY_IV,
            defence=KEY_IV,
            special_defence=KEY_IV,
        ),
    ],
    "Gengar": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Zapdos": [
        _build(
            ("Timid", "Modest"),
            hidden_power=("Ice", "Grass"),
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
        _build(
            ("Calm",),
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=KEY_IV,
            speed=SUPPORT_IV,
        ),
    ],
    "Suicune": [
        _build(
            ("Bold", "Calm", "Modest"),
            special_attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Raikou": [
        _build(
            ("Timid", "Modest"),
            hidden_power=("Ice", "Grass"),
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Moltres": [
        _build(
            ("Timid", "Modest"),
            hidden_power=("Grass",),
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Magneton": [
        _build(
            ("Modest", "Timid"),
            abilities=("Magnet Pull",),
            hidden_power=("Ice", "Fire"),
            special_attack=KEY_IV,
            hp=KEY_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Dugtrio": [
        _build(
            ("Adamant", "Jolly"),
            abilities=("Arena Trap",),
            attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Aerodactyl": [
        _build(
            ("Adamant", "Jolly"),
            abilities=("Rock Head",),
            attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Jolteon": [
        _build(
            ("Timid", "Modest"),
            hidden_power=("Ice", "Grass"),
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Vaporeon": [
        _build(
            ("Bold", "Calm"),
            special_attack=KEY_IV,
            hp=KEY_IV,
            defence=KEY_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Umbreon": [
        _build(("Bold", "Careful"), hp=KEY_IV, defence=KEY_IV, special_defence=SUPPORT_IV),
    ],
    "Porygon2": [
        _build(
            ("Bold", "Calm"),
            special_attack=KEY_IV,
            hp=KEY_IV,
            defence=KEY_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Forretress": [
        _build(("Relaxed", "Impish"), hp=KEY_IV, defence=KEY_IV, attack=SUPPORT_IV),
    ],
    "Cloyster": [
        _build(("Bold", "Relaxed"), hp=KEY_IV, defence=KEY_IV, special_defence=SUPPORT_IV),
    ],
    "Claydol": [
        _build(("Bold", "Relaxed"), hp=KEY_IV, defence=KEY_IV, special_defence=SUPPORT_IV),
    ],
    "Weezing": [
        _build(
            ("Bold", "Relaxed"),
            hp=KEY_IV,
            defence=KEY_IV,
            special_attack=SUPPORT_IV,
        ),
    ],
    "Houndoom": [
        _build(
            ("Timid", "Modest", "Hasty"),
            abilities=("Flash Fire",),
            hidden_power=("Grass", "Fighting"),
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Scizor": [
        _build(
            ("Adamant",),
            attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Machamp": [
        _build(
            ("Adamant", "Brave"),
            attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Alakazam": [
        _build(
            ("Timid", "Modest"),
            abilities=("Synchronize",),
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Medicham": [
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Dragonite": [
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
        _build(
            ("Naive", "Hasty"),
            attack=KEY_IV,
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
    ],
    "Steelix": [
        _build(
            ("Impish", "Relaxed"),
            abilities=("Rock Head", "Sturdy"),
            attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Marowak": [
        _build(
            ("Adamant", "Brave"),
            abilities=("Rock Head",),
            attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Rhydon": [
        _build(
            ("Adamant", "Impish"),
            abilities=("Rock Head",),
            attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
}


# Base encounter species that hatch from eggs, come as starters/gifts, or are
# caught in the wild. Middle evolutions are omitted because breeding and
# starter resets produce the base form.
ENCOUNTER_TARGETS = {
    "Bulbasaur": ("Venusaur",),
    "Charmander": ("Charizard",),
    "Squirtle": ("Blastoise",),
    "Treecko": ("Sceptile",),
    "Torchic": ("Blaziken",),
    "Mudkip": ("Swampert",),
    "Beldum": ("Metagross",),
    "Bagon": ("Salamence",),
    "Ralts": ("Gardevoir",),
    "Shroomish": ("Breloom",),
    "Slakoth": ("Slaking",),
    "Wynaut": ("Wobbuffet",),
    "Feebas": ("Milotic",),
    "Magikarp": ("Gyarados",),
    "Staryu": ("Starmie",),
    "Trapinch": ("Flygon",),
    "Horsea": ("Kingdra",),
    "Lotad": ("Ludicolo",),
    "Makuhita": ("Hariyama",),
    "Larvitar": ("Tyranitar",),
    "Chansey": ("Blissey",),
    "Gastly": ("Gengar",),
    "Magnemite": ("Magneton",),
    "Diglett": ("Dugtrio",),
    "Eevee": ("Jolteon", "Vaporeon", "Umbreon"),
    "Porygon": ("Porygon2",),
    "Pineco": ("Forretress",),
    "Shellder": ("Cloyster",),
    "Baltoy": ("Claydol",),
    "Koffing": ("Weezing",),
    "Houndour": ("Houndoom",),
    "Scyther": ("Scizor",),
    "Machop": ("Machamp",),
    "Abra": ("Alakazam",),
    "Meditite": ("Medicham",),
    "Dratini": ("Dragonite",),
    "Onix": ("Steelix",),
    "Cubone": ("Marowak",),
    "Rhyhorn": ("Rhydon",),
}


_STAT_NAMES = {
    "hp": "HP",
    "attack": "Atk",
    "defence": "Def",
    "speed": "Spe",
    "special_attack": "SpA",
    "special_defence": "SpD",
}
_STAT_ORDER = (
    "hp",
    "attack",
    "defence",
    "speed",
    "special_attack",
    "special_defence",
)


def _format_builds(builds):
    parts = []
    for build in builds:
        nature_text = "/".join(sorted(build["natures"]))
        stats = " ".join(
            f"{_STAT_NAMES[stat]}>={build['ivs'][stat]}"
            for stat in _STAT_ORDER
            if stat in build["ivs"]
        )
        extras = []
        if build["abilities"]:
            extras.append("Ability " + "/".join(sorted(build["abilities"])))
        if build["hidden_power"]:
            extras.append(
                "HP "
                + "/".join(sorted(build["hidden_power"]))
                + f" {build['min_hp_damage']}+"
            )
        suffix = f" [{'; '.join(extras)}]" if extras else ""
        parts.append(f"{nature_text}: {stats}{suffix}")
    return " | ".join(parts)


def _build_matches(build, pokemon, nature, ivs):
    if nature not in build["natures"]:
        return False
    if not all(
        getattr(ivs, stat) >= minimum
        for stat, minimum in build["ivs"].items()
    ):
        return False
    if build["abilities"] is not None:
        ability = getattr(pokemon, "ability", None)
        if getattr(ability, "name", None) not in build["abilities"]:
            return False
    if build["hidden_power"] is not None:
        hidden_power = getattr(pokemon, "hidden_power_type", None)
        if getattr(hidden_power, "name", None) not in build["hidden_power"]:
            return False
        damage = getattr(pokemon, "hidden_power_damage", 0)
        if not isinstance(damage, int) or damage < build["min_hp_damage"]:
            return False
    return True


def custom_catch_filters(pokemon):
    """Return a target message when the encounter meets a competitive build."""
    try:
        if os.environ.get("PBG3_COMPETITIVE_FILTER", "1") == "0":
            return False
        species = pokemon.species.name
        target_names = ENCOUNTER_TARGETS.get(species, (species,))
        nature = pokemon.nature.name
        ivs = pokemon.ivs
        matches = []
        for target_name in target_names:
            builds = TARGETS.get(target_name)
            if builds is None:
                continue
            matched_builds = [
                build for build in builds if _build_matches(build, pokemon, nature, ivs)
            ]
            if matched_builds:
                matches.append((target_name, matched_builds))

        if matches:
            segments = []
            for target_name, matched_builds in matches:
                if len(matches) == 1 and target_name == species:
                    label = species
                else:
                    label = f"{species} -> {target_name}"
                segments.append(f"{label} [{_format_builds(matched_builds)}]")
            return (
                f"Competitive {' / '.join(segments)} "
                f"({nature}, IV sum {ivs.sum()})"
            )

        iv_total = pokemon.ivs.sum()
        if iv_total == 6 * 31:
            return "Pokémon with perfect IVs"
        if iv_total == 0:
            return "Pokémon with all 0 IVs"
        values = (
            pokemon.ivs.hp,
            pokemon.ivs.attack,
            pokemon.ivs.defence,
            pokemon.ivs.speed,
            pokemon.ivs.special_attack,
            pokemon.ivs.special_defence,
        )
        if all(value == values[0] for value in values):
            return "Pokémon with 6 identical IVs of any value"
        return False
    except Exception:
        return False
