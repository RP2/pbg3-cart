# ADR 0007: Bundle the checkpoint mode as a plugin

- Status: Accepted
- Date: 2026-11-25

## Context

Grind modes do not perform in-game saves. The bot already exposes `save_the_game()` and a plugin extension point, but no built-in save-and-exit mode. Requiring an upstream change adds review latency and an external release dependency. Periodic in-mode saves fight the active mode's controller stack.

## Decision

Ship a small pokebot plugin that adds a `SaveAndQuit` mode. It waits for the overworld, calls the existing in-game save routine, and exits. The CLI installs the plugin into the pinned bot generation and invokes the mode only on explicit stop, never automatically after a shiny.

## Consequences

- No fork and no upstream dependency for v1.
- Checkpoint behavior is limited to explicit stop and modes that can reach the overworld.
- The plugin must be re-applied after each runtime update.
- If the mode cannot reach a safe save point, it aborts without writing the cartridge.
