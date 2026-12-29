# pbg3-cart — v1 Plan

Status: S7 save fingerprint implemented. Full hardware smoke next.

## Goal

A Python CLI that drives the existing pokebot-gen3 and FlashGBX installs to make one cartridge-backed session safe, automated, and one-command. Insert cartridge, run, let it hunt or grind, stop, unplug with a verified save on the cartridge.

## Non-goals (v1 guardrails)

- No runtime downloader, pinned manifest, generation manager, or updater. Use existing installs.
- No Rust workspace.
- No live cartridge RAM access, input injection, or real-hardware botting.
- No parallel cart-backed sessions and no multi-reader support.
- No Windows or macOS in v1.
- No fork of pokebot-gen3 or FlashGBX.
- No reimplementation of the GBxCart protocol or mGBA.
- No ROM, BIOS, or save distribution.
- No own GUI. The pokebot GUI is used.
- No webhooks. Terminal, desktop, and pokebot audio only.
- No auto-catching shinies.
- No mode-specific gameplay changes.

## Architecture

- Python 3.11+ package `pbg3`, standard library only.
- `pbg3 doctor` checks tools, reader permissions, display, disk, and data directory.
- `pbg3 init` records the FlashGBX AppImage and pokebot directory paths.
- FlashGBX subprocess for all cartridge I/O.
- pokebot GUI subprocess for the session. Not headless.
- Small pokebot plugin for `SaveAndQuit`.
- HTTP polling for health, Manual transition, and shiny log growth.
- XDG config and data directories.

Dependency direction: CLI and doctor modules depend on thin adapters. Pure save/hash logic stays independent of subprocesses.

## Upstream contracts (verified against installed versions)

- FlashGBX 5.2.1 CLI: `--cli --mode agb --action backup-rom|backup-save|restore-save`.
- Treat FlashGBX exit codes as advisory. Many failures print an error and return 0.
- Pass explicit paths. `restore-save` prompts unless `--overwrite` is passed.
- Do not use `--store-rtc` for Gen 3 by default.
- Cartridge save: 128 KiB (`131072` bytes).
- pokebot/mGBA save: 128 KiB + 16-byte RTC trailer (`131088` bytes).
- pokebot headless has no window and cannot open one later. Use the GUI for shiny handoff.
- pokebot resolves `profiles/` and `roms/` relative to its own directory.
- HTTP server is disabled by default; enable it per profile with a free port.

## Slices

| Slice | Deliverable | Cart I/O | Hardware gate | Status |
|---|---|---|---|---|
| S0 | Python package, config, `doctor`, save/hash helpers, tests | none | none | done |
| S1 | Read-only probe: reuse or dump ROM, read save, parse header, cart profile | read | reader + Emerald | done |
| S2 | Write proof: backup, restore identical bytes, readback compare | write, no-op | reader + sacrificial Emerald | done |
| S3 | Import cart save into bot profile, launch GUI bot, health, stop | none | local ROM/save copies | done |
| S4 | Watch `saves/`, verified sync, rolling backups, manual `sync` | write real | reader + sacrificial Emerald | done |
| S5 | `SaveAndQuit` plugin and `stop --checkpoint` | write real | reader + writable cart | done |
| S6 | Shiny watcher, manual-save sync, terminal/desktop notify | write on save | injected HTTP + GUI smoke | done |
| S7 | Fingerprint, multi-cart profiles, prune, polish | mixed | read Ruby/Sapphire/FRLG; write Emerald only | fingerprinted; same-game cart test pending |

### S0 — Scaffold and doctor

Deliverables:

- `pbg3` package with CLI, config loader, tool probes, doctor, save normalization, hashing.
- `.venv` for the project; no system installs.
- `pbg3 doctor` reports platform, Python, FlashGBX, pokebot, reader, display, disk, config.
- `pbg3 init` writes tool paths.

Acceptance:

- `./.venv/bin/python -m unittest discover -s tests -v` passes.
- `pbg3 doctor` finds the installed FlashGBX 5.2.1, pokebot 20261128.0, and `/dev/ttyUSB0`.
- No cartridge write path exists.

### S1 — Read-only probe

Deliverables:

- FlashGBX runner with isolated config and explicit output paths.
- Reuse a ROM in the bot's `roms/` folder that matches game code and revision; dump once only if absent.
- GBA-only guardrails: platform, boot logo, and header checksum must validate.
- Read the save before any ROM dump. Capture RTC when present.
- Save dump, size check, cartridge header parse.
- Cart profile create/load with label, ROM hash, save hash.
- `pbg3 add LABEL`, `pbg3 carts`.

Acceptance:

- First probe reuses an existing ROM and reads the save; second probe is fast.
- The ROM is dumped only when no matching ROM exists; a checksum-mismatched dump is refused.
- Save is exactly 128 KiB; wrong size refuses.
- No write path exists.
- Cartridge removal during read produces a clean error.

### S2 — Write proof

Deliverables:

- Pre-write backup, verified against the profile's core hash.
- Restore the exact save core read in S1. Core only; no RTC write.
- Read back and compare hashes.
- Abort and report on any mismatch.
- `pbg3 write-test --cart LABEL` is a dry run; `--confirm` performs the restore.

Acceptance:

- Cartridge core is byte-identical after the no-op restore.
- Injected failure leaves the backup intact.
- Backup path is printed.

### S3 — Bot profile and launch

Deliverables:

- Import cart save into a pokebot profile; append the 16-byte trailer.
- On cart-wins, archive `current_state.ss1` and `current_save.sav`, then import the cart save. No manual deletion.
- Generate profile metadata, HTTP config with a free port, and ROM placement.
- Launch pokebot GUI at speed 0 with video off and audio on.
- `--mode` sets the initial mode only; default Manual. The GUI mode selector remains available.
- HTTP health, `status`, graceful stop.

Acceptance:

- Bot boots from the imported cart save.
- `/emulator` returns fps, mode, profile, and game.
- Stop exits cleanly.
- Cartridge untouched.

### S4 — Verified sync

Deliverables:

- In-game saves stay local during the session; no per-save cartridge writes.
- One final sync of the latest completed snapshot created during this session on clean close/stop; pre-existing snapshots are never selected automatically.
- Failed final/checkpoint syncs persist a pending-sync marker; the next run retries it before preparing the profile, and manual sync prefers it.
- Manual `pbg3 sync` for the latest snapshot.
- Debounce on size and repeatable hash.
- Pre-write backup, write first 128 KiB, readback verify.
- Rolling backups (10) plus never-pruned pre-write backup.
- Record last synced hash.
- `pbg3 sync`.

Acceptance:

- A manual in-game save reaches the cartridge within about 3 seconds of stability.
- Readback hash matches the cartridge portion of the snapshot.
- Failure leaves the cartridge unchanged.
- `current_state.ss1` and `current_save.sav` are never sync inputs.

### S5 — Checkpoint

Deliverables:

- `plugins/pbg3_save_and_quit.py`.
- `pbg3 stop --checkpoint`: switch bot mode via HTTP, wait for the in-game save snapshot, sync, stop.
- Cold-boot handling: press A through the intro/title and main menu, then wait for the overworld. Presses are bounded; hardware cold-boot pass complete.
- Timeout and unsafe-state abort.

Acceptance:

- On a grind mode, stop produces a cart save containing the session's progress.
- If the overworld cannot be reached, the cartridge is not written and the state is reported.
- No automatic checkpoint after a shiny.

### S6 — Shiny handoff

Deliverables:

- Poll `/emulator` for Manual transition and `/shiny_log` for new entries.
- Keep the bot alive, notify, wait for the user's manual in-game save, sync it.
- Warn on stop if the last in-game save predates the shiny.

Acceptance:

- Injected sequence produces exactly one notification per shiny.
- Manual save syncs.
- Stop without save warns.
- No notification contains ROM or save contents.

### S7 — Profiles and polish

Deliverables:

- Save fingerprint from trainer data.
- Fingerprint mismatch refusal and new-game refusal.
- Multi-cart profiles, backup pruning, `backup`, `restore`, `logs`, better errors.

Acceptance:

- Two cartridges of the same game are distinct.
- Wrong cartridge for a profile is refused.
- Restore requires `--confirm`, a matching fingerprint, a pre-write backup, and readback.
- Hardware smoke checklist passes on writable test cartridges.

## Hardware schedule

- S1: reader + Emerald, read-only.
- S2: reader + sacrificial Emerald, first write. No-op restore only.
- S4/S5: reader + sacrificial Emerald, real save writes.
- S7: read Ruby, Sapphire, Emerald, FireRed/LeafGreen; write Emerald only.

## RTC correction

- Status command reports cart RTC vs system time; FireRed/LeafGreen refused.
- `--confirm` takes a pre-write backup, verifies the save core, writes the identical core plus a corrected RTC trailer, and verifies both on readback.
- No silent RTC writes. Implemented alongside S2.

## Session control

- `python pbg3.py` with no command opens the interactive terminal menu.
- TUI **Run session** runs in the foreground, starts pokebot in Manual mode so the GUI can show location-compatible hunt modes, shows the normal live output, and tells you to press Ctrl+C to stop and return to the menu.
- `pbg3 run` acquires an exclusive session lock and writes `run/session.json`.
- Supported Gen 3 Pokémon profiles are write-enabled by default. Unknown ROMs are read-only until `allow-writes --confirm`; `protect` opts any profile out of writes.
- Read-only sessions hunt and play but do not sync. Checkpoint is refused on a read-only profile.
- `pbg3 status` reads the session state and pings the bot HTTP endpoint if available.
- `pbg3 stop` sends SIGTERM to the run process; the run process terminates the bot gracefully, stops the sync watcher, and releases the lock.
- A separate short cart I/O lock serializes FlashGBX. Read-only `rtc` status can run during a hunt; cart-writing commands are refused while a run owns the session.
- Single entry point: `python pbg3.py <command>`; no command opens the menu.
- TUI **Advanced** submenu holds write test, local cartridge profile removal, the per-cartridge competitive catch filter toggle, and the pause-on-hit toggle. Removal requires typing the profile label and never touches the physical cartridge or shared ROMs. Filter defaults off (shiny-only). Pause on hit defaults on.

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Cartridge save corruption | Critical | Pre-write backup, readback verify, abort, sacrificial cart |
| FlashGBX exit code lies | High | Verify file size/hash and readback; never trust exit code alone |
| Save trailer mismatch | High | Normalize 131072/131088; test import/export on real cart |
| Stale state overwrites hardware progress | High | Cart wins matrix, archived states, hash guard |
| Shiny notification missed | Medium | Poll Manual transition and shiny log; idempotent detection |
| Checkpoint cannot reach overworld | Medium | Timeout abort; keep progress in state |
| udev/permissions friction | Medium | Doctor with exact rule; no silent sudo |
| User unplugs mid-write | High | Removal detection, abort, backups, recovery docs |

## Open questions

1. Whether mGBA writes a fresh 16-byte trailer when loading a 128 KiB cart save, or needs one supplied.
2. Exact save fingerprint offsets for English RSE/FRLG.
3. Which bot modes reliably reach the overworld for checkpointing. Build an allowlist.
4. Save-snapshot filename collisions within one second.
5. Checkpoint plugin exit semantics after the in-game save.
