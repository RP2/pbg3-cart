# pbg3-cart — Context

Glossary only. No implementation details. No spec.

## Cartridge

The physical Game Boy Advance game cartridge. It contains ROM and cartridge save memory. It is not a live device; it cannot expose console work RAM.

## Cartridge save

The save data stored in the cartridge's save memory (SRAM or flash). In this project, only the cartridge save is written back to hardware. Do not call an emulator save state a "save" in this project.

## In-game save

The game's own save routine writing its save sections. This is the only event that changes the cartridge save. It is detected by the bot's `savedata_updated` callback, which creates a timestamped snapshot.

## Emulator save state

The full mGBA snapshot stored by pokebot as `current_state.ss1`. It contains work RAM, save RAM, and emulator state. It is for resuming bot sessions. It is not a cartridge save and is never written to the cartridge.

## Progress

Game progress that the user wants to keep. Progress only becomes durable in the cartridge save after an in-game save. Progress held only in an emulator save state is not durable on hardware.

## Cartridge session

One run of the CLI that owns one bot process and one cartridge. A session starts with cartridge reconciliation and ends with a graceful stop, optional checkpoint, and sync. One cartridge has at most one session at a time.

## Cartridge identity

The stable identity of a specific cartridge. Derived from a save fingerprint plus a user-assigned label. ROM hash alone is insufficient because two cartridges of the same game share it.

## Save fingerprint

A stable value derived from trainer data in the cartridge save (trainer ID, secret ID, trainer name hash, game code). Used to distinguish cartridges and detect a new game. Not a security mechanism.

## Cartridge profile

The per-cartridge state kept by this project: label, fingerprint, cached ROM reference, last synced cartridge save hash, pinned runtime generation, and per-cart settings.

## Bot profile

pokebot's own profile directory. Contains `metadata.yml`, `current_save.sav`, `current_state.ss1`, per-profile configuration, and timestamped save snapshots.

## Checkpoint

An in-game save performed on request so that progress leaves the emulator save state and enters the cartridge save. Implemented by a bundled `SaveAndQuit` bot mode. A checkpoint is not an emulator save state.

## Save sync

Writing a completed in-game save snapshot to the cartridge, then reading it back and verifying it. Sync never writes an emulator save state, and never writes from a file the emulator may still be modifying.

## Shiny handoff

The moment the bot detects a shiny, creates a shiny save state, and switches to Manual mode. The user then catches and saves manually. The CLI stays alive, notifies, and syncs the resulting in-game save.

## Pinned manifest

The tested set of component versions: pokebot commit, FlashGBX version, uv version, Python version, and wrapper version. Updates are atomic across the set and can be rolled back as one generation.

## Runtime generation

An immutable installed set of components produced from a pinned manifest. The CLI activates one generation at a time and keeps the previous generation for rollback.

## ROM cache

A dumped and verified copy of a cartridge's ROM, keyed by hash, reused across sessions. The user never manages ROM files directly.

## Pre-write backup

A copy of the cartridge save taken immediately before a sync write. Kept separately from rolling backups and never pruned automatically.

## Rolling backup

One of a bounded set of recent cartridge save snapshots. Default retention is ten.

## Hardware smoke

A release-gating test run against a real GBxCart and a disposable reproduction cartridge. It covers dump, backup, restore, verification, abort paths, and cartridge removal. It is not a CI substitute for pure-logic tests.

## Process-boundary stub

A test double for the `CartBackend` or `BotRuntime` boundary. It returns canned process results and asserts orchestration order. It does not emulate the GBxCart protocol or mGBA.

## Do not confuse

- Cartridge save vs emulator save state.
- In-game save vs checkpoint vs save sync vs save state.
- Cartridge identity vs ROM hash.
- Bot profile vs cartridge profile.
- Runtime generation vs pinned manifest.
