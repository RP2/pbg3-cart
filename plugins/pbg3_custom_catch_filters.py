"""Bundled competitive catch targets for all Gen 3 games.

pbg3 copies this file into each bot profile as `customcatchfilters.py`.
Tune KEY_IV and SUPPORT_IV to make hunts stricter or looser.
Shiny encounters are handled by pokebot separately and are not filtered here.
"""

KEY_IV = 28
SUPPORT_IV = 20


def _build(natures, **ivs):
    return frozenset(natures), ivs


# Species: list of (accepted natures, minimum IVs).
# One entry can have several builds, for example physical and special sets.
TARGETS = {
    # Hoenn legends and roamers
    "Latios": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Latias": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
        _build(("Bold", "Calm"), hp=KEY_IV, defence=KEY_IV, special_defence=SUPPORT_IV),
    ],
    "Kyogre": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Groudon": [
        _build(
            ("Adamant", "Impish"),
            attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Rayquaza": [
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
        _build(
            ("Naive", "Hasty"),
            attack=KEY_IV,
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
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
            attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
            defence=SUPPORT_IV,
        ),
        _build(
            ("Naive", "Hasty", "Rash"),
            attack=KEY_IV,
            special_attack=KEY_IV,
            speed=KEY_IV,
            hp=SUPPORT_IV,
        ),
        _build(("Bold",), hp=KEY_IV, defence=KEY_IV, special_defence=SUPPORT_IV),
    ],
    "Gardevoir": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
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
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Starmie": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Heracross": [
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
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
            special_attack=KEY_IV,
            hp=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Hariyama": [
        _build(
            ("Adamant", "Careful"),
            attack=KEY_IV,
            hp=KEY_IV,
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
        _build(("Impish", "Careful"), hp=KEY_IV, defence=KEY_IV, special_defence=SUPPORT_IV),
    ],
    "Snorlax": [
        _build(
            ("Adamant", "Careful"),
            attack=KEY_IV,
            hp=KEY_IV,
            special_defence=SUPPORT_IV,
            defence=SUPPORT_IV,
        ),
    ],
    "Blissey": [
        _build(("Bold", "Calm"), hp=KEY_IV, defence=KEY_IV, special_defence=KEY_IV),
    ],
    "Gengar": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Zapdos": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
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
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Moltres": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Mewtwo": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Celebi": [
        _build(
            ("Timid", "Bold", "Calm"),
            special_attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Jirachi": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Magneton": [
        _build(
            ("Modest", "Timid"),
            special_attack=KEY_IV,
            hp=KEY_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Dugtrio": [
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Aerodactyl": [
        _build(("Adamant", "Jolly"), attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
    ],
    "Jolteon": [
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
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
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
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
        _build(("Timid", "Modest"), special_attack=KEY_IV, speed=KEY_IV, hp=SUPPORT_IV),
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
            attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Marowak": [
        _build(
            ("Adamant", "Brave"),
            attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
    "Rhydon": [
        _build(
            ("Adamant", "Impish"),
            attack=KEY_IV,
            hp=KEY_IV,
            defence=SUPPORT_IV,
            special_defence=SUPPORT_IV,
        ),
    ],
}


# Encounter species that evolve into (or hatch from) a target final form.
# This makes starters, eggs, gifts, and wild base forms work with one table.
ENCOUNTER_TARGETS = {
    "Bulbasaur": ("Venusaur",),
    "Ivysaur": ("Venusaur",),
    "Charmander": ("Charizard",),
    "Charmeleon": ("Charizard",),
    "Squirtle": ("Blastoise",),
    "Wartortle": ("Blastoise",),
    "Treecko": ("Sceptile",),
    "Grovyle": ("Sceptile",),
    "Torchic": ("Blaziken",),
    "Combusken": ("Blaziken",),
    "Mudkip": ("Swampert",),
    "Marshtomp": ("Swampert",),
    "Beldum": ("Metagross",),
    "Metang": ("Metagross",),
    "Bagon": ("Salamence",),
    "Shelgon": ("Salamence",),
    "Ralts": ("Gardevoir",),
    "Kirlia": ("Gardevoir",),
    "Shroomish": ("Breloom",),
    "Slakoth": ("Slaking",),
    "Vigoroth": ("Slaking",),
    "Wynaut": ("Wobbuffet",),
    "Feebas": ("Milotic",),
    "Magikarp": ("Gyarados",),
    "Staryu": ("Starmie",),
    "Trapinch": ("Flygon",),
    "Vibrava": ("Flygon",),
    "Horsea": ("Kingdra",),
    "Seadra": ("Kingdra",),
    "Lotad": ("Ludicolo",),
    "Lombre": ("Ludicolo",),
    "Makuhita": ("Hariyama",),
    "Larvitar": ("Tyranitar",),
    "Pupitar": ("Tyranitar",),
    "Chansey": ("Blissey",),
    "Gastly": ("Gengar",),
    "Haunter": ("Gengar",),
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
    "Machoke": ("Machamp",),
    "Abra": ("Alakazam",),
    "Kadabra": ("Alakazam",),
    "Meditite": ("Medicham",),
    "Dratini": ("Dragonite",),
    "Dragonair": ("Dragonite",),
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
    for natures, minimums in builds:
        nature_text = "/".join(sorted(natures))
        stats = " ".join(
            f"{_STAT_NAMES[stat]}>={minimums[stat]}"
            for stat in _STAT_ORDER
            if stat in minimums
        )
        parts.append(f"{nature_text}: {stats}")
    return " | ".join(parts)


def custom_catch_filters(pokemon):
    """Return a target message when the encounter meets a competitive build."""
    try:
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
                (natures, minimums)
                for natures, minimums in builds
                if nature in natures
                and all(
                    getattr(ivs, stat) >= minimum
                    for stat, minimum in minimums.items()
                )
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
