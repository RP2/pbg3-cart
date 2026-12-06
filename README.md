# pbg3-cart

Status: v1 scaffold. S0 (`doctor`, config, save helpers) works. No cartridge writes yet.

An unofficial Linux CLI for running [pokebot-gen3](https://github.com/40Cakes/pokebot-gen3) against a physical Game Boy Advance cartridge through a [GBxCart RW](https://www.gbxcart.com/) and [FlashGBX](https://github.com/Lesserkuma/FlashGBX).

Insert the cartridge, run one command, let the bot hunt or grind at emulator speed, then unplug with a verified save on the cartridge.

## Quick start

```bash
source .venv/bin/activate
python pbg3.py
```

That opens the interactive menu: doctor, carts, add/refresh, run, status, stop, sync, RTC, and the write test.

The same commands are available non-interactively:

```bash
python pbg3.py doctor
python pbg3.py carts
python pbg3.py run --cart emerald --mode "Starters"
python pbg3.py status
python pbg3.py stop
```

`pbg3.py` is the single entry point. The console script `pbg3` is also available if you install the project into `.venv`, but it is not required.

## Why

The bot is excellent, but using it with a real cartridge currently means dumping ROMs, copying saves, tracking which save is newer, and writing back by hand. That is slow and easy to get wrong.

pbg3-cart treats the cartridge as the source of truth:

- Reuses the ROM already in the bot's `roms/` folder when present; dumps once only if missing.
- Creates the bot profile from the cartridge save.
- Runs the bot GUI at unthrottled speed with audio on. Manual starts at 1× with video on so you can play immediately; hunt modes start unthrottled with video off.
- Streams completed in-game saves to the cartridge with readback verification.
- On a shiny, lets pokebot switch to Manual, enable video and play audio; you catch and save, then the save syncs.
- On an explicit stop, optionally runs an in-game checkpoint before syncing.
- Refuses to write when the cartridge and emulator state disagree in a dangerous way.

## Safety model

- Every write is preceded by a verified cartridge backup.
- Every write is read back and hash-checked.
- Any mismatch aborts and leaves the cartridge as it was.
- The cartridge is only needed at session start and during save sync. It is safe to disconnect while the bot is hunting; reconnect before saving or before `pbg3 sync`. Never disconnect during an active write.
- `rtc` status is read-only and can run while a hunt is active. Cart writes (`sync`, RTC set, write-test, refresh, add) are refused while a run owns the session.
- Stale emulator states are archived, never silently discarded.
- One cartridge, one session, one serialized I/O queue.
- FlashGBX exit codes are advisory only. The wrapper verifies files and readback.

## Supported

Planned v1:

- Linux only.
- Game Boy Advance only. DMG/GBC cartridges are out of scope.
- GBxCart RW via FlashGBX.
- English Pokémon Ruby, Sapphire, Emerald, FireRed, and LeafGreen.
- One cartridge at a time.
- Unthrottled emulation with the pokebot GUI available for manual shiny catching.
- Terminal and desktop notifications. No webhooks in v1.

Not supported: live cartridge RAM access, input injection on real hardware, parallel cart-backed hunts, Windows, macOS, our own GUI, auto-catching shinies.

## Planned usage

```text
pbg3 doctor
pbg3 init
pbg3 add emerald
pbg3 carts
pbg3 refresh --cart emerald
pbg3 run --cart emerald --mode "Starters" --speed 0
pbg3 status
pbg3 stop [--checkpoint]
pbg3 sync --cart emerald
pbg3 rtc --cart emerald
pbg3 rtc --cart emerald --confirm
```

## Architecture

- Python 3.11+ CLI, standard library only for v1.
- Existing pokebot-gen3 install and its `.venv`; existing FlashGBX AppImage.
- FlashGBX subprocess for all cartridge I/O. Every action is a fresh CLI connection that explicitly selects AGB mode.
- GBA guardrails: require the `Game Boy Advance` platform, a valid boot logo, and a valid header checksum before accepting a cartridge.
- pokebot GUI subprocess at unthrottled speed; not headless, because the shiny handoff needs the window for manual play.
- A small pokebot plugin for the `SaveAndQuit` checkpoint mode.
- HTTP polling for health, Manual-mode transition, and shiny detection.
- Save normalization: cartridge saves are 128 KiB; pokebot/mGBA saves are 128 KiB plus a 16-byte RTC trailer.

No fork of pokebot. No reimplementation of FlashGBX or mGBA. No runtime downloader or updater in v1.

## Documentation

- `CONTEXT.md` — glossary.
- `docs/specs/pbg3-cart.md` — behavior and contracts.
- `docs/plan.md` — slices, acceptance criteria, risks.
- `docs/adr/` — hard decisions.
- `docs/udev.md` — reader permissions.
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
