# ADR 0001: Cartridge save is the source of truth at session start

- Status: Accepted
- Date: 2026-11-25

## Context

Two persistence layers exist: the cartridge save and pokebot's emulator save state (`current_state.ss1`). The bot loads the state at startup and it overrides the cartridge save. A user may play on hardware between sessions, changing the cartridge save while the state becomes stale.

## Decision

At session start, hash the cartridge save and compare it with the last synced hash recorded in the cartridge profile.

- If the hashes match, the state is still coherent and may be resumed.
- If they differ, the cartridge wins. Archive the stale state, import the cartridge save, and log the reconciliation.
- If no cartridge save exists, do not write to the cartridge. Require the user to create a save on hardware first.

## Consequences

- Hardware progress is never silently discarded.
- The bot occasionally loses a fast resume and replays from the cartridge save. This is acceptable and visible in logs.
- The CLI must maintain a reliable per-cartridge last-synced hash and must archive rather than delete stale states.
