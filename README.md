# pbg3-cart

Status: design scaffold. Repository private until v0.1. No code yet.

An unofficial Linux CLI for running [pokebot-gen3](https://github.com/40Cakes/pokebot-gen3) against a physical Game Boy Advance cartridge through a [GBxCart RW](https://www.gbxcart.com/) and [FlashGBX](https://github.com/Lesserkuma/FlashGBX).

Insert the cartridge, run one command, let the bot hunt or grind at emulator speed, then unplug with a verified save on the cartridge.

## Why

The bot is excellent, but using it with a real cartridge currently means dumping ROMs, copying saves, tracking which save is newer, and writing back by hand. That is slow and easy to get wrong.

pbg3-cart treats the cartridge as the source of truth:

- Dumps and caches the ROM once.
- Creates the bot profile automatically.
- Runs the bot headless at unthrottled speed.
- Streams completed in-game saves to the cartridge with verification.
- On a shiny, keeps the bot alive in Manual, notifies you, and syncs after you catch and save.
- On an explicit stop, optionally runs an in-game checkpoint before syncing.
- Refuses to write when the cartridge and emulator state disagree in a dangerous way.

## Safety model

- Every write is preceded by a verified cartridge backup.
- Every write is read back and hash-checked.
- Any mismatch aborts and leaves the cartridge as it was.
- Stale emulator states are archived, never silently discarded.
- One cartridge, one session, one serialized I/O queue.

## Supported

Planned v1:

- Linux only.
- GBxCart RW via FlashGBX.
- English Pokémon Ruby, Sapphire, Emerald, FireRed, and LeafGreen.
- One cartridge at a time.
- Unthrottled emulation, headless.
- Terminal, desktop, and optional webhook notifications.

Not supported: live cartridge RAM access, input injection on real hardware, parallel cart-backed hunts, Windows, macOS, GUI, auto-catching shinies.

## Planned usage

```
pbg3 doctor
pbg3 init
pbg3 carts
pbg3 run --cart emerald --mode "Static Soft Resets" --speed 0
pbg3 stop
pbg3 status
pbg3 update
pbg3 rollback
```

## Architecture

- Rust CLI and supervisor.
- FlashGBX subprocess for cartridge I/O.
- uv-managed Python runtime and pinned pokebot checkout.
- Pinned manifest for pokebot, FlashGBX, uv, Python, libmgba, and the wrapper.
- Small pokebot plugin for the `SaveAndQuit` checkpoint mode.
- HTTP polling for shiny handoff and health.

No fork of pokebot. No reimplementation of FlashGBX or mGBA.

## Documentation

- `CONTEXT.md` — glossary.
- `docs/specs/pbg3-cart.md` — behavior and contracts.
- `docs/plan.md` — phases, acceptance criteria, risks.
- `docs/adr/` — hard decisions.
- `docs/hardware-smoke.md` — release gate.
- `docs/publishing.md` — private-until-v0.1 gate and redaction checklist.

## Legal and provenance

- You must own the cartridge and use a legally obtained ROM. Do not distribute ROMs, BIOS files, or saves.
- Dumping, save transfer, and modification rules vary by jurisdiction. This is not legal advice; check your local law.
- Saves produced by an emulator and written to a cartridge are not the same as saves obtained on hardware. Community standards vary. This tool does not claim otherwise.
- Unofficial. Not affiliated with pokebot-gen3, FlashGBX, mGBA, Nintendo, or their maintainers.
- License: GPL-3.0. See `LICENSE`.

## Contributing

See `CONTRIBUTING.md`. Cartridge-touching changes need a hardware smoke report. Pure-logic tests run in CI without hardware.
