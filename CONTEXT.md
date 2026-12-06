# pbg3-cart — Context

Glossary only. No implementation details. No spec.

## Cartridge

The physical Game Boy Advance game cartridge. It contains ROM and cartridge save memory. It is not a live device; it cannot expose console work RAM. DMG/GBC cartridges are out of scope.

## Cartridge save

The save data stored in the cartridge's save memory (SRAM or flash). It is 128 KiB for the supported games. In this project, only the cartridge save is written back to hardware. Do not call an emulator save state a "save" in this project.

## Cart save trailer

The 16-byte RTC trailer that mGBA/pokebot appends to a cartridge save. A bot save is the 128 KiB cartridge save plus this trailer. The trailer is never written to the cartridge.

## In-game save

The game's own save routine writing its save sections. This is the only event that changes the cartridge save. It is detected by the bot's `savedata_updated` callback, which creates a timestamped snapshot.

## Emulator save state

The full mGBA snapshot stored by pokebot as `current_state.ss1`. It contains work RAM, save RAM, and emulator state. It is for resuming bot sessions. It is not a cartridge save and is never written to the cartridge.

## Progress

Game progress that the user wants to keep. Progress only becomes durable in the cartridge save after an in-game save. Progress held only in an emulator save state is not durable on hardware.

## Cartridge session

One run of the CLI that owns one bot process and one cartridge. A session starts with cartridge reconciliation and ends with a graceful stop, optional checkpoint, and sync. One cartridge has at most one session at a time.

## Session lock

An exclusive lock held for the lifetime of a cartridge-backed command. Prevents concurrent runs and cart writes. `pbg3 status` reads the session state; `pbg3 stop` requests a graceful stop. Read-only cart checks use a separate short cart I/O lock and may run during a hunt.

## Cart I/O lock

A short-lived lock around one FlashGBX read or write. Serializes cartridge access between a running session, sync, and read-only checks such as `rtc` status.

## Write policy

A per-cartridge profile setting. Supported Gen 3 Pokémon profiles are write-enabled by default; unknown ROMs are read-only until `allow-writes --confirm`. `protect` makes a profile read-only. Every write still takes a pre-write backup and readback.

## Cartridge identity

The stable identity of a specific cartridge. Derived from a save fingerprint plus a user-assigned label. ROM hash alone is insufficient because two cartridges of the same game share it.

## Save fingerprint

A stable hash derived from trainer data in the active Gen 3 save block: game code, trainer ID, secret ID, and the raw trainer-name bytes. Used to distinguish same-game cartridges and detect a new game. Stored in the cartridge profile; checked on `add`, `refresh`/`run`, and every sync. Not a security mechanism.

## Cartridge profile

The per-cartridge state kept by this project: label, fingerprint, cached ROM reference, last synced cartridge save hash, and per-cart settings.

## Bot profile

pokebot's own profile directory. Contains `metadata.yml`, `current_save.sav`, `current_state.ss1`, per-profile configuration, and timestamped save snapshots.

## Bot mode

A pokebot automation mode selected at session start or in the GUI. It is not tied to the cartridge profile. Changing modes does not create a new cartridge or bot profile.

## Cartridge RTC

The real-time clock registers in the cartridge, used by Ruby, Sapphire, and Emerald for time-based events. FireRed and LeafGreen have no RTC. A wrong or battery-dry RTC is corrected only on explicit request.

## Hunt

A session or phase targeting a specific Pokémon or objective, implemented by a bot mode. Multiple hunts can reuse the same bot profile and cartridge profile.

## Checkpoint

An in-game save performed on request so that progress leaves the emulator save state and enters the cartridge save. Implemented by a bundled `SaveAndQuit` bot mode. A checkpoint is not an emulator save state.

## Save sync

Writing a completed in-game save snapshot to the cartridge, then reading it back and verifying it. Sync happens on explicit request (clean close/stop, `pbg3 sync`, or `stop --checkpoint`), not automatically on every in-game save. Sync never writes an emulator save state, and never writes from a file the emulator may still be modifying.

## Shiny handoff

The moment the bot detects a shiny, creates a shiny save state, and switches to Manual mode. The user then catches and saves manually. The CLI stays alive, notifies, and syncs the resulting in-game save.

## Installed tools

The user-provided FlashGBX and pokebot-gen3 installations. v1 records their paths and does not download, pin, or update them.

## ROM cache

A ROM in the bot's `roms/` folder that matches the cartridge game code and revision. Reused across sessions. A ROM is dumped only when no matching file exists. The user never manages ROM files directly.

## Pre-write backup

A copy of the cartridge save taken immediately before a sync write. Kept separately from rolling backups and never pruned automatically.

## Rolling backup

One of a bounded set of recent cartridge save snapshots. Default retention is ten.

## Hardware smoke

A release-gating test run against a real GBxCart and a test cartridge you own. It covers dump, backup, restore, verification, abort paths, and cartridge removal. It is not a CI substitute for pure-logic tests.

## Process-boundary stub

A test double for the `CartBackend` or `BotRuntime` boundary. It returns canned process results and asserts orchestration order. It does not emulate the GBxCart protocol or mGBA.

## Do not confuse

- Cartridge save vs emulator save state.
- Cartridge save vs cart save trailer vs bot save.
- In-game save vs checkpoint vs save sync vs save state.
- Cartridge identity vs ROM hash.
- Bot profile vs cartridge profile.
