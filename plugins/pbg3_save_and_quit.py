"""pokebot plugin: reach the overworld, save in-game, then return to Manual."""

from typing import Generator

from modules.context import context
from modules.memory import GameState, get_game_state
from modules.modes import BotMode, BotModeError
from modules.modes.util import save_the_game
from modules.modes.util.walking import wait_for_player_avatar_to_be_controllable
from modules.plugin_interface import BotPlugin


class SaveAndQuitMode(BotMode):
    @staticmethod
    def name() -> str:
        return "SaveAndQuit"

    def run(self) -> Generator:
        # A fresh bot profile can cold boot to the title screen. Load the save
        # before attempting an in-game save, but never press buttons in battle
        # or an unrelated menu.
        title_presses = 0
        menu_presses = 0
        while get_game_state() is not GameState.OVERWORLD:
            state = get_game_state()
            if state is GameState.TITLE_SCREEN:
                if title_presses >= 10:
                    raise BotModeError(
                        "Could not pass the title screen to load the save for a checkpoint."
                    )
                context.emulator.press_button("A")
                title_presses += 1
            elif state is GameState.MAIN_MENU:
                if menu_presses >= 3:
                    raise BotModeError(
                        "Could not load the save from the main menu for a checkpoint."
                    )
                context.emulator.press_button("A")
                menu_presses += 1
            yield

        yield from wait_for_player_avatar_to_be_controllable()
        yield from save_the_game()
        context.set_manual_mode(enable_video_and_slow_down=False)


class Pbg3SaveAndQuitPlugin(BotPlugin):
    def get_additional_bot_modes(self):
        return [SaveAndQuitMode]
