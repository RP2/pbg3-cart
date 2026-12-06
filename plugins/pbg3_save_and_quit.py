"""pokebot plugin: save the game in the overworld, then return to Manual."""

from typing import Generator

from modules.context import context
from modules.memory import GameState, get_game_state
from modules.modes import BotMode
from modules.modes.util import save_the_game
from modules.plugin_interface import BotPlugin


class SaveAndQuitMode(BotMode):
    @staticmethod
    def name() -> str:
        return "SaveAndQuit"

    def run(self) -> Generator:
        while get_game_state() is not GameState.OVERWORLD:
            yield
        yield from save_the_game()
        context.set_manual_mode(enable_video_and_slow_down=False)


class Pbg3SaveAndQuitPlugin(BotPlugin):
    def get_additional_bot_modes(self):
        return [SaveAndQuitMode]
