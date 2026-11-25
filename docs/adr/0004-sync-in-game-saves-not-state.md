# ADR 0004: Sync in-game saves, never emulator save states

- Status: Accepted
- Date: 2026-11-25

## Context

pokebot keeps most progress in `current_state.ss1`, not in the cartridge save. Most bot modes never perform an in-game save. Copying `current_save.sav` at exit therefore often writes stale data. Copying a save state to a cartridge is impossible; the formats differ.

## Decision

The only input to save sync is a completed in-game save snapshot from the bot's timestamped `saves/` directory. The CLI watches that directory, debounces for file stability, verifies the snapshot, and writes it to the cartridge. It never syncs `current_state.ss1`.

When progress exists only in the state, the CLI must either run an explicit checkpoint (SaveAndQuit) or warn that the cartridge does not contain that progress.

## Consequences

- Sync is meaningful only when the game saves.
- Hunt modes that never save do not update the cartridge. This is correct; a shiny that is not caught and saved is not on the cartridge.
- Grind modes need an explicit checkpoint before unplugging.
- Save states remain useful for resume and shiny recovery, but are archived, not synced.
