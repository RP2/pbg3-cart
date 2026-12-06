# ADR 0010: Run the pokebot GUI for shiny handoff; not headless

- Status: Accepted
- Date: 2026-12-06

## Context

pokebot's headless mode uses a GUI object with no window. On a shiny, pokebot switches to Manual, enables video, sets 1× speed, and starts audio if audio is enabled. In headless mode the sound can still play, but there is no window in which the user can catch the Pokémon and save manually. Attaching a GUI later is not possible in the same process.

## Decision

v1 launches pokebot with its normal GUI at speed 0, video off, and audio on. On a shiny, pokebot's default Manual transition enables video and audio and slows to 1×. The user catches and saves in the bot window. The CLI supervises the bot through its HTTP API and syncs the resulting save.

## Consequences

- The shiny handoff matches the workflow the user already uses.
- A display is required. Server-only or headless operation is not a v1 goal.
- The wrapper must keep the bot GUI process alive and handle its window.
- The bot's own audio is the primary shiny alert. No webhook or separate notification service is required.
- A headless-plus-web-UI catch flow can be added later if needed.
