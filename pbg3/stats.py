"""Live pokebot stats formatting and polling."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .saves import cart_save_from_backup, sha256_bytes

STATS_INTERVAL = 5.0


def _number(value) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "?"


def format_duration(start: str | None, end: str | None = None) -> str:
    if not start:
        return "?"
    try:
        start_dt = datetime.fromisoformat(start)
        if end:
            end_dt = datetime.fromisoformat(end)
        else:
            end_dt = datetime.now(start_dt.tzinfo or timezone.utc)
        seconds = max(0, int((end_dt - start_dt).total_seconds()))
    except (TypeError, ValueError):
        return "?"
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def format_stats(stats: dict, emulator: dict) -> str:
    phase = stats.get("current_phase", {})
    totals = stats.get("totals", {})
    return (
        f"[stats] phase {_number(phase.get('encounters'))} encounters | "
        f"total {_number(totals.get('total_encounters'))} | "
        f"shiny {_number(totals.get('shiny_encounters'))} | "
        f"mode {emulator.get('bot_mode', '?')} | "
        f"fps {emulator.get('current_fps', '?')} | "
        f"phase time {format_duration(phase.get('start_time'))}"
    )


_STAT_KEYS = (
    ("hp", "HP"),
    ("attack", "Atk"),
    ("defence", "Def"),
    ("special_attack", "SpA"),
    ("special_defence", "SpD"),
    ("speed", "Spe"),
)


def _format_stat_values(values, labeled: bool = False) -> str:
    if not isinstance(values, dict):
        return "?"
    if labeled:
        return " ".join(
            f"{label} {values.get(key, '?')}" for key, label in _STAT_KEYS
        )
    return "/".join(str(values.get(key, "?")) for key, _ in _STAT_KEYS)


def _dict_name(value, default: str = "?") -> str:
    if isinstance(value, dict):
        return str(value.get("name") or default)
    if value is None:
        return default
    return str(value)


def format_filter_match(entry: dict) -> str:
    pokemon = entry.get("pokemon", {})
    if not isinstance(pokemon, dict):
        pokemon = {}
    species = pokemon.get("species", {})
    species_name = _dict_name(species, "")
    if not species_name or species_name == "?":
        species_name = str(
            pokemon.get("species_name_for_stats")
            or pokemon.get("name")
            or "Pokémon"
        )
    parts = [
        f"[FILTER] {species_name}",
        f"match {entry.get('matching_custom_catch_filters') or 'custom filter'}",
    ]
    if pokemon.get("level") is not None:
        parts.append(f"Lv {pokemon.get('level')}")
    parts.append(_dict_name(pokemon.get("nature")))
    parts.append(_dict_name(pokemon.get("ability")))
    item = _dict_name(pokemon.get("held_item"), "")
    if item:
        parts.append(f"Item {item}")
    parts.append("IVs " + _format_stat_values(pokemon.get("ivs"), labeled=True))
    parts.append("EVs " + _format_stat_values(pokemon.get("evs"), labeled=True))
    parts.append("Stats " + _format_stat_values(pokemon.get("stats"), labeled=True))
    hp_type = _dict_name(pokemon.get("hidden_power_type"), "")
    if hp_type:
        hp_damage = pokemon.get("hidden_power_damage")
        parts.append(
            f"HP {hp_type}" + (f" {hp_damage}" if hp_damage is not None else "")
        )
    if pokemon.get("shiny_value") is not None:
        parts.append(f"SV {pokemon.get('shiny_value')}")
    return " | ".join(parts)


def format_hit_marker(entry: dict) -> str:
    data = dict(entry)
    if not data.get("matching_custom_catch_filters"):
        data["matching_custom_catch_filters"] = data.get("value") or "hit"
    line = format_filter_match(data)
    if line.startswith("[FILTER] "):
        return "[HIT] " + line[len("[FILTER] ") :]
    return line


def format_shiny(entry: dict) -> str:
    phase = entry.get("phase", {})
    pokemon = entry.get("shiny_encounter", {}).get("pokemon", {})
    species = pokemon.get("species", {})
    name = (
        species.get("name")
        or pokemon.get("species_name_for_stats")
        or pokemon.get("name")
        or "Shiny"
    )
    nature = pokemon.get("nature", {})
    nature_name = nature.get("name") if isinstance(nature, dict) else None
    ability = pokemon.get("ability", {})
    ability_name = ability.get("name") if isinstance(ability, dict) else None
    ivs = pokemon.get("ivs", {})
    iv_sum = sum(ivs.values()) if isinstance(ivs, dict) and all(
        isinstance(value, int) for value in ivs.values()
    ) else None
    gender = pokemon.get("gender")
    shiny_value = pokemon.get("shiny_value")
    details = [str(name)]
    if gender:
        details.append(str(gender))
    if nature_name:
        details.append(str(nature_name))
    if ability_name:
        details.append(str(ability_name))
    if iv_sum is not None:
        details.append(f"IV {iv_sum}")
    if shiny_value is not None:
        details.append(f"SV {shiny_value}")
    details.append(f"{_number(phase.get('encounters'))} encounters")
    details.append(format_duration(phase.get("start_time"), phase.get("end_time")))
    return "[SHINY] " + " | ".join(details)


def fetch_json(port: int, path: str, timeout: float = 2.0):
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}{path}", timeout=timeout
        ) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None


def latest_shiny_end(entry: dict) -> datetime | None:
    end = entry.get("phase", {}).get("end_time")
    if not end:
        return None
    try:
        value = datetime.fromisoformat(str(end))
    except ValueError:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value


def _snapshot_rows(saves_dir: Path, last_synced: str):
    rows = []
    saves_dir = Path(saves_dir)
    if not saves_dir.is_dir():
        return rows
    for path in saves_dir.glob("*.sav"):
        try:
            data = path.read_bytes()
            core = cart_save_from_backup(data)
            digest = sha256_bytes(core)
            modified = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
        except Exception:
            continue
        rows.append((path, digest, modified))
    return rows


def shiny_warning(
    shiny_log,
    saves_dir: Path,
    last_synced_sha256: str,
) -> str | None:
    """Warn when the latest synced snapshot predates the latest shiny."""
    if not isinstance(shiny_log, list) or not shiny_log:
        return None
    entry = shiny_log[-1]
    end = latest_shiny_end(entry)
    if end is None:
        return None

    rows = _snapshot_rows(saves_dir, last_synced_sha256)
    synced = [row for row in rows if row[1] == last_synced_sha256]
    latest = max(rows, key=lambda row: row[2], default=None)
    latest_synced = max(synced, key=lambda row: row[2], default=None)

    if latest_synced is not None and latest_synced[2] >= end:
        return None

    summary = format_shiny(entry)
    if latest is not None and latest[2] >= end and latest[1] != last_synced_sha256:
        return (
            f"WARNING: {summary} — a newer save exists but is not synced; "
            "reconnect the cart and run pbg3 sync before disconnecting."
        )
    return (
        f"WARNING: {summary} — the latest synced save predates this shiny; "
        "the cartridge likely does not contain it."
    )


def _max_encounter_id(entries) -> int | None:
    if not isinstance(entries, list):
        return None
    ids = [
        entry["encounter_id"]
        for entry in entries
        if isinstance(entry, dict) and isinstance(entry.get("encounter_id"), int)
    ]
    return max(ids, default=None)


class LiveStats:
    """Print bot stats and new shiny entries while a session runs."""

    def __init__(
        self,
        port: int,
        interval: float = STATS_INTERVAL,
        output: Callable[[str], None] | None = None,
        shiny_log_path: Path | None = None,
    ):
        self.port = port
        self.interval = interval
        self.output = output or print
        self.shiny_log_path = shiny_log_path
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_shiny_count: int | None = None
        self._last_encounter_id: int | None = None

    def start(self) -> None:
        shiny_log = fetch_json(self.port, "/shiny_log")
        self._last_shiny_count = len(shiny_log) if isinstance(shiny_log, list) else 0
        encounter_log = fetch_json(self.port, "/encounter_log")
        if isinstance(encounter_log, list):
            self._last_encounter_id = _max_encounter_id(encounter_log) or 0
        self._thread = threading.Thread(
            target=self._run, name="pbg3-live-stats", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3)

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            self.tick()

    def tick(self) -> None:
        emulator = fetch_json(self.port, "/emulator")
        stats = fetch_json(self.port, "/stats")
        if isinstance(emulator, dict) and isinstance(stats, dict):
            self.output(format_stats(stats, emulator))
        shiny_log = fetch_json(self.port, "/shiny_log")
        if isinstance(shiny_log, list):
            if self._last_shiny_count is None:
                self._last_shiny_count = len(shiny_log)
            elif len(shiny_log) > self._last_shiny_count:
                for entry in shiny_log[self._last_shiny_count :]:
                    line = format_shiny(entry)
                    self.output("\a" + line)
                    self._append_shiny_log(line)
                self._last_shiny_count = len(shiny_log)
        encounter_log = fetch_json(self.port, "/encounter_log")
        if isinstance(encounter_log, list):
            latest_id = _max_encounter_id(encounter_log)
            if self._last_encounter_id is None:
                self._last_encounter_id = latest_id or 0
            elif latest_id is not None and latest_id > self._last_encounter_id:
                new_entries = [
                    entry
                    for entry in encounter_log
                    if isinstance(entry, dict)
                    and isinstance(entry.get("encounter_id"), int)
                    and entry["encounter_id"] > self._last_encounter_id
                ]
                new_entries.sort(key=lambda entry: entry["encounter_id"])
                for entry in new_entries:
                    if entry.get("matching_custom_catch_filters"):
                        self.output(format_filter_match(entry))
                self._last_encounter_id = latest_id

    def _append_shiny_log(self, line: str) -> None:
        if self.shiny_log_path is None:
            return
        try:
            self.shiny_log_path.parent.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
            with self.shiny_log_path.open("a", encoding="utf-8") as handle:
                handle.write(f"{stamp} {line}\n")
        except OSError:
            pass
