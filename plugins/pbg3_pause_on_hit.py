"""pokebot plugin: pause the bot process and record important encounters for pbg3."""

import json
import os
import signal
from pathlib import Path

from modules.context import context
from modules.plugin_interface import BotPlugin


def _write_marker(payload: dict) -> None:
    marker = os.environ.get("PBG3_HIT_MARKER")
    if not marker:
        return
    path = Path(marker)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


class Pbg3PauseOnHitPlugin(BotPlugin):
    def on_logging_encounter(self, encounter) -> None:
        if os.environ.get("PBG3_PAUSE_ON_HIT") != "1":
            return
        if encounter is None or not encounter.is_of_interest:
            return
        if context.emulator is None:
            return

        try:
            value_name = encounter.value.name if encounter.value is not None else "Hit"
            if not getattr(context.config.logging, "create_save_state_for_shiny", False):
                context.emulator.create_save_state(suffix=f"PBG3Hit_{value_name}")
        except Exception:
            pass

        payload = {
            "value": value_name,
            "matching_custom_catch_filters": encounter.catch_filters_result,
            "pokemon": encounter.pokemon.to_dict(),
            "map": getattr(encounter.map, "pretty_name", None),
        }
        try:
            _write_marker(payload)
            os.kill(os.getpid(), signal.SIGSTOP)
        except OSError:
            pass
