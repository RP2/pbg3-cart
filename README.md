# pbg3-cart

Status: alpha. The read path, no-op write proof, bot launch, RTC correction, live stats, shiny save sync, checkpoint save, stop-without-save warning, backup/restore/logs, and save fingerprint are implemented. Full hardware smoke and a same-game second-cart test remain.

> **Alpha warning:** this tool writes to real cartridges. Not every abort path has hardware coverage. Keep a separate backup of any save you care about. Use a cartridge you can restore for destructive testing. Report bugs through GitHub Issues; report security issues privately as described in `SECURITY.md`.

An unofficial Linux CLI for running [pokebot-gen3](https://github.com/40Cakes/pokebot-gen3) against a physical Game Boy Advance cartridge through a [GBxCart RW](https://www.gbxcart.com/) and [FlashGBX](https://github.com/Lesserkuma/FlashGBX).

Insert the cartridge, run one command, let the bot hunt or grind at emulator speed, then unplug with a verified save on the cartridge.

## Prerequisites

- Linux with a desktop session for the pokebot GUI.
- A GBxCart RW and a supported English Gen 3 GBA cartridge you own.
- [FlashGBX](https://github.com/Lesserkuma/FlashGBX) 5.x (AppImage or binary).
- [pokebot-gen3](https://github.com/40Cakes/pokebot-gen3) with its `.venv` already created.
- Python 3.11+ for this project.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate

python pbg3.py init
python pbg3.py doctor
python pbg3.py
```

`python pbg3.py` with no arguments opens the interactive terminal menu:

- doctor, carts, add/refresh
- run, status, stop (`Run session` starts Manual; choose a compatible hunt mode in the pokebot GUI)
- sync, RTC status/set
- advanced: write test, remove cartridge profile, toggle competitive filter, toggle pause on hit

The same commands are available non-interactively:

```bash
python pbg3.py add emerald
python pbg3.py run --cart emerald --mode "Starters"
python pbg3.py status
python pbg3.py stats
python pbg3.py stop
python pbg3.py sync --cart emerald
python pbg3.py rtc --cart emerald
python pbg3.py catch-filter --cart emerald --off
python pbg3.py pause-on-hit --cart emerald --off
python pbg3.py backup --cart emerald
python pbg3.py logs --tail 40
```

Supported Gen 3 Pokémon profiles are write-enabled by default. Every write still takes a pre-write backup and readback. Use `protect` to make a profile read-only; `allow-writes --confirm` re-enables verified writes, including for unknown ROMs.

`pbg3.py` is the single entry point. The console script `pbg3` is also available if you install the project into `.venv`, but it is not required.

## What works

- `doctor`, `init`, cart profiles, cached ROM reuse.
- Read-only cartridge probe with GBA platform, boot logo, and header checks.
- Save import into a dedicated pokebot profile.
- Bot launch at the selected speed, with Manual starting at 1× and video on.
- Session lock, `status`, and graceful `stop`.
- Verified no-op write test, pre-write backups, and readback checks.
- Supported Gen 3 Pokémon profiles are write-enabled by default; unknown ROMs stay read-only until explicitly enabled.
- Every write takes a pre-write backup and readback. `protect` makes a profile read-only.
- RTC status and explicit RTC correction.
- Local save snapshots during the session; no automatic cart write on every in-game save.
- One final verified sync on clean close/stop, or manual `sync`/`stop --checkpoint`, with core-only writes and rolling backups. Final sync only uses saves created during the current session; old snapshots are never silently written back.
- Failed final syncs remember the unsynced snapshot. The next `run`, `sync`, `restore`, or successful checkpoint retry clears the pending marker; `pbg3 carts` shows `pending-sync` while unresolved.
- Live terminal stats every 5s and a `[SHINY]` summary with the completed phase count. Each shiny line is also appended to `data/logs/shiny-<cart>.log` with an ISO timestamp; `pbg3 stats` shows the current phase and recent shiny counts.
- One shiny notification per new entry; old entries are not replayed.
- Stop-without-save warning when the latest synced save predates the shiny.
- Stable save fingerprint from trainer ID, secret ID, and trainer name; wrong same-game carts and new games are refused.
- `stats` command for the current phase and recent shiny entries.
- `backup`, `restore`, and `logs` commands. Restore requires `--confirm`, a matching fingerprint, a pre-write backup, and readback.
- Real shiny save sync verified on the sacrificial cartridge, with pre-write backup and readback.
- `SaveAndQuit` checkpoint and `stop --checkpoint` verified on hardware, including cold boot through the intro/title. The mode is also available in the pokebot GUI dropdown.
- Automatic cart refresh at `run` start; stale bot state is archived.
- Bundled competitive catch filter in `plugins/pbg3_custom_catch_filters.py`, copied into every bot profile as `customcatchfilters.py`. Targets audited against Smogon ADV OU/UU and Battle Frontier viability, Battle Frontier-legal only; key IVs default to 30+ and secondary IVs to 24+, plus standard competitive abilities and Hidden Power type/damage where relevant (`KEY_IV` / `SUPPORT_IV` in the repo file). Off by default (shiny-only). Toggle per cartridge in TUI Advanced or with `catch-filter --on/--off`. Match messages show the final target's nature, IVs, ability, and Hidden Power requirements; the terminal prints a `[FILTER]` line with all IVs, EVs, stats, nature, ability, and Hidden Power. Shinies are still caught independently.
- Pause on hit is on by default. Shiny or competitive-filter hits freeze the emulator process at that frame, save state, print full stats, and prompt in the TUI: Enter resumes, Ctrl+C stops the session. Toggle per cartridge in TUI Advanced or with `pause-on-hit --on/--off`.
- `Daycare` keeps hatched eggs matching the filter.

Pending:

- Full hardware smoke: abort paths, removal, and soak.
- Same-game second-cart hardware test.

## Safety model

- Every write is preceded by a verified cartridge backup.
- Every save write is read back and hash-checked.
- Any mismatch aborts and leaves the cartridge as it was.
- Supported Gen 3 Pokémon profiles are write-enabled by default. Unknown ROMs are read-only until `allow-writes --confirm`. `protect` makes any profile read-only. Every write takes a pre-write backup and readback.
- The cartridge ROM is never written. Only `backup-rom` is used.
- Sync writes the 128 KiB save core only. The RTC trailer is not written during sync.
- RTC correction is explicit and uses `--confirm`.
- `restore` is explicit, requires `--confirm`, a matching save fingerprint, a pre-write backup, and readback verification. It writes the save core only.
- The cartridge is only needed at session start and during save sync. It is safe to disconnect while the bot is hunting; saves stay local. Reconnect before closing/stopping or before `pbg3 sync`. Never disconnect during an active write.
- No automatic write on each in-game save. The wrapper syncs the latest completed save on a clean close/stop, on explicit `sync`, or via `stop --checkpoint`.
- `rtc` status is read-only and can run while a hunt is active. Cart writes are refused while a run owns the session.
- Stale emulator states are archived, never silently discarded.
- One cartridge, one session, one serialized I/O queue.

## Supported

- Linux only.
- Game Boy Advance only. DMG/GBC cartridges are out of scope.
- GBxCart RW via FlashGBX.
- English Pokémon Ruby, Sapphire, Emerald, FireRed, and LeafGreen.
- One cartridge at a time.
- Unthrottled emulation with the pokebot GUI available for manual shiny catching.
- Terminal output and pokebot's own audio/desktop shiny notification. No webhooks in v1.

Not supported: live cartridge RAM access, input injection on real hardware, parallel cart-backed hunts, Windows, macOS, our own GUI, auto-catching shinies.

## Architecture

- Python 3.11+ CLI, standard library only.
- Existing pokebot-gen3 install and its `.venv`; existing FlashGBX AppImage.
- FlashGBX subprocess for all cartridge I/O. Every action is a fresh CLI connection that explicitly selects AGB mode.
- pokebot GUI subprocess; not headless.
- Small pokebot plugin for the `SaveAndQuit` checkpoint mode.
- HTTP polling for health, status, live stats, and shiny log detection.
- Save normalization: cartridge saves are 128 KiB; pokebot/mGBA saves are 128 KiB plus a 16-byte RTC trailer.

No fork of pokebot. No reimplementation of FlashGBX or mGBA. No runtime downloader or updater in v1.

## Documentation

- `CONTEXT.md` — glossary.
- `docs/specs/pbg3-cart.md` — behavior and contracts.
- `docs/plan.md` — slices, acceptance criteria, risks.
- `docs/adr/` — hard decisions.
- `docs/udev.md` — reader permissions.
- `docs/hardware-smoke.md` — release gate.
- `docs/publishing.md` — public-release checklist.

## Legal and provenance

- You must own the cartridge and use a legally obtained ROM. Do not distribute ROMs, BIOS files, or saves.
- Dumping, save transfer, and modification rules vary by jurisdiction. This is not legal advice; check your local law.
- Saves produced by an emulator and written to a cartridge are not the same as saves obtained on hardware. Community standards vary. This tool does not claim otherwise.
- Unofficial. Not affiliated with pokebot-gen3, FlashGBX, mGBA, Nintendo, or their maintainers.
- License: GPL-3.0-or-later. See `LICENSE`.

## Contributing

See `CONTRIBUTING.md`. Cartridge-touching changes need a hardware smoke report. Pure-logic tests run in CI without hardware.
