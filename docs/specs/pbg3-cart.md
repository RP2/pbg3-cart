# pbg3-cart — v1 Spec

## Problem Statement

Running pokebot-gen3 against a physical cartridge currently means manual file juggling: dump the ROM, find and copy the save, keep the bot profile in sync, remember which save is newer, and write the result back without corrupting anything. The setup is Python-heavy, the workflow is unsafe by hand, and there is no reliable link between an emulator session and the cartridge.

The user wants to insert a cartridge, run one command, let the bot hunt or grind at emulator speed, and unplug with the cartridge containing the resulting save. A shiny must stop automation, notify the user, and sync after the user catches and saves manually.

## Solution

A Python CLI that owns a single cartridge-backed bot session and drives the existing pokebot-gen3 and FlashGBX installs.

The CLI reuses the ROM already in the bot's `roms/` folder when it matches the cartridge, reads the cartridge save, creates the bot profile, runs pokebot with its GUI at unthrottled speed, and streams completed in-game saves back to the cartridge with readback verification. It dumps the ROM once only when no matching ROM is present. At session start the cartridge is authoritative. At session end the CLI optionally performs an in-game checkpoint before syncing. A shiny switches the bot to Manual, enables video and audio, and waits for the user's manual save.

The user interacts with the CLI and the pokebot window. FlashGBX and pokebot are not forked or reimplemented. No runtime downloader or updater exists in v1.

## User Stories

1. As a cartridge owner, I want to insert a cartridge and run one command, so that the bot uses the cartridge's ROM and save without me managing files.
2. As a shiny hunter, I want the bot to run overnight at emulator speed, so that I get more encounters per hour than on hardware.
3. As a shiny hunter, I want the bot to switch to Manual with sound and video, so that I can catch the shiny myself.
4. As a shiny hunter, I want my manual in-game save to reach the cartridge automatically, so that I can unplug and continue on hardware.
5. As a grinder, I want an explicit checkpoint before unplugging, so that levels and other progress are not stranded in an emulator save state.
6. As a user who plays on hardware between sessions, I want the cartridge save to win over a stale emulator state, so that hardware progress is never lost.
7. As a cautious user, I want every cartridge write backed up and verified, and aborted on any mismatch, so that a bad sync cannot destroy my save.
8. As a user, I want `doctor` to explain reader permissions, missing tools, and cartridge problems, so that setup failures are actionable.
9. As a contributor, I want CI to validate logic without hardware, and a hardware smoke suite to gate releases, so that contributions are safe and reviewable.
10. As a maintainer, I want the project to orchestrate upstream tools instead of forking them, so that upstream fixes flow in and support does not split.

## Implementation Decisions

### Stack

- Python 3.11+.
- Standard library only for v1.
- Project development uses `.venv`; no system Python packages.
- Existing pokebot-gen3 install and its `.venv`.
- Existing FlashGBX AppImage or binary.

### Seams

1. **CartBackend** — detect cartridge, read ROM, read save, write save, verify readback. Real implementation shells out to FlashGBX. Test double returns canned process results and asserts call order. No GBxCart protocol reimplementation.
2. **BotRuntime** — start the bot, report health, stop, run the checkpoint mode. Real implementation launches the existing pokebot GUI. Test double records lifecycle calls.
3. **SyncPolicy** — pure decisions: save normalization, fingerprinting, reconciliation, backup plan, prune plan, verification rules. No I/O.
4. **ShinyWatcher** — polls the bot HTTP API for Manual transition and shiny log growth. Test double injects sequences.

### Components

- **CLI / session orchestrator** — parses commands, acquires the session lock, composes the components, reports status.
- **Config and doctor** — records tool paths, checks tools, reader access, display, disk, and data directory.
- **Cartridge backend** — wraps FlashGBX, serializes all cartridge I/O, normalizes errors, verifies writes.
- **Bot runtime** — prepares the bot profile, launches pokebot GUI, owns graceful shutdown.
- **Sync engine** — watches completed in-game save snapshots, debounces, backs up, writes, verifies, and prunes.- **Shiny watcher** — polls the bot API, detects the handoff, and never auto-stops.
- **Notifier** — terminal output and pokebot's own audio/desktop notification. No webhook.
- **Store** — XDG configuration, data, backups, locks, and per-cartridge profiles.
- **Checkpoint plugin** — adds a `SaveAndQuit` bot mode that waits for the overworld, saves in-game, and exits.

### Upstream facts that shape the contracts

- FlashGBX 5.2.1 CLI actions: `info`, `backup-rom`, `backup-save`, `restore-save`, `erase-save`.
- The wrapper supports Game Boy Advance cartridges only. It always passes `--mode agb` and requires `Platform: Game Boy Advance`, a valid boot logo, and a valid header checksum. DMG/GBC carts are refused.
- Each FlashGBX action is a fresh CLI connection: connect, select AGB, read or write, disconnect. It does not rely on the FlashGBX GUI's connection state. If the GUI is connected, the port is busy; close or disconnect the GUI first.
- FlashGBX exit codes are not trustworthy for save backup/restore. Many failures print an error and return 0. The wrapper verifies output files and readback.
- `restore-save` prompts before overwriting unless `--overwrite` is passed.
- `backup-save` prompts if the target exists unless `--overwrite` is passed. Use a fresh path per backup.
- Do not use `--store-rtc` for Gen 3 by default.
- A cartridge save is `131072` bytes.
- A cartridge save is `131072` bytes. FlashGBX backups include a 16-byte RTC trailer only when the cartridge has a working RTC, so a backup can be `131072` or `131088` bytes. Hash the first `131072` bytes for change detection; preserve the trailer for sync.
- The save is read before any ROM dump. A long ROM dump can leave the GBxCart firmware in a transient bad state; reading the save first avoids it. Read retries are safe; writes are not.
- The cartridge ROM is never written. Only `info`, `backup-rom`, and `backup-save` are used.
- A pokebot/mGBA save is `131088` bytes: `131072` save + 16-byte RTC trailer.
- pokebot headless (`-hl`) has no window and cannot open one later. The shiny handoff needs the GUI.
- pokebot switches to Manual on a shiny, enables video, sets 1× speed, and starts audio if audio is enabled.
- pokebot resolves `profiles/` and `roms/` relative to its own directory.
- The HTTP server is disabled by default. Enable it per profile with a free port.

### Save identity

- Parse the active Gen 3 save block by section footer IDs, not physical order.
- Fingerprint the game code, trainer ID, secret ID, and raw trainer-name bytes.
- Store only a hash in the cartridge profile; no raw trainer data in logs.
- `add` writes the fingerprint. `refresh`/`run` verify it before importing. `sync` verifies every snapshot before writing.
- A mismatch refuses the operation. A new game on the same cartridge needs a new label; a same-game cartridge under the wrong label is refused.

### Session lifecycle

1. Acquire the session lock. Refuse a second cart-backed session.
2. Detect the cartridge and read its header.
3. Resolve the ROM: reuse a ROM in the bot's `roms/` folder that matches the cartridge game code and revision. Dump, validate, and store a ROM only when no match exists. The cartridge ROM is never written.
4. Read the cartridge save. Refuse new or blank saves until the user has created a save on hardware.
5. Derive the save fingerprint and resolve the cartridge profile. On fingerprint mismatch, refuse and ask for a relabel. A new game on the same cart requires a new label.
6. Reconcile the cartridge save with the last synced hash.
7. Prepare a bot profile, unique HTTP port, per-cartridge configuration, and the bundled competitive catch filter.
8. Start the bot GUI using the selected initial mode. Manual starts at 1× with video on; hunt modes start at speed 0 with video off. Audio stays on. Wait for HTTP health; attach the watcher.
9. Run until explicit stop, signal, or fatal error.
10. On stop, optionally run the `SaveAndQuit` checkpoint, wait for the in-game save snapshot, sync it, verify, and report.
11. Release the lock and leave the cartridge in a verified state.

### Reconciliation matrix

| Cartridge save vs last synced | Emulator state | Action |
|---|---|---|
| Unchanged | Present | Resume state. No cartridge write. |
| Changed | Present | Cartridge wins. Archive state, import cartridge save, log. |
| Unchanged | Missing | Import cartridge save. |
| Changed | Missing | Import cartridge save. |
| No save | Any | Refuse. Require a hardware-created save. |

When the cartridge wins, archive the existing `current_state.ss1` and `current_save.sav` to dated paths before writing the cartridge save into the bot profile. A state archive is never deleted automatically. Existing `saves/` snapshots are left alone. The session report names the branch and archive paths.

A cartridge profile is reused across hunts. Changing the bot mode does not create a new profile. The GUI mode selector remains available, and `--mode` only sets the initial mode. A new game on the same cartridge changes the save fingerprint and requires a new label; it does not silently reuse the old profile. A different cartridge of the same game has a different fingerprint and is refused under the wrong label.

### Save sync

- Trigger only on an explicit sync request: clean close/stop, `pbg3 sync`, or `stop --checkpoint`.
- `run` refreshes the cartridge save at startup. In-game save snapshots stay local during the session; nothing is written on each save.
- On clean close/stop, sync the latest completed snapshot created during this session once. Pre-existing snapshots from earlier sessions are never selected automatically. On a crash, skip the automatic sync and report the local snapshots.
- If a final sync or checkpoint sync fails, record the unsynced snapshot as pending for that cartridge. `run` retries it before starting a new session; `sync` prefers it; a successful sync or restore clears it. `carts` shows `pending-sync`.
- `pbg3 sync` manually syncs the latest completed snapshot. `stop --checkpoint` requests SaveAndQuit, waits for the in-game save, then syncs it before stopping.
- A read-only profile refuses sync and checkpoint. Snapshots stay local. Supported Gen 3 profiles are writable by default; `protect` opts out.
- Wait for two seconds of file stability and a repeatable hash.
- Take a pre-write cartridge backup. Verify its size and hash.
- Write only the first `131072` bytes of the snapshot through FlashGBX.
- Read back. Compare hashes against the written cartridge bytes.
- On success, record the new last-synced hash and prune rolling backups to ten.
- On any failure, leave the cartridge as it was, keep the snapshot and pre-write backup, and report exact paths.
- Never sync `current_state.ss1` or a file the emulator may still be writing.
- Serialize cartridge I/O through one queue. One FlashGBX process at a time.

### Stats

- `run` polls `/stats` and `/emulator` every 5 seconds and prints one `[stats]` line.
- A new `/shiny_log` entry prints a `[SHINY]` line with the completed phase count and duration.
- `pbg3 stats` prints the current phase and recent shiny entries for the active session.
- The bot's current phase resets after a shiny; the completed count is taken from `/shiny_log`.

### RTC correction

- Read the cartridge RTC from FlashGBX `info` and from the 16-byte save trailer.
- Ruby, Sapphire, and Emerald have an RTC. FireRed and LeafGreen do not; refuse RTC commands for them.
- Warn when the RTC is unavailable (battery dry) or more than 5 minutes off system time.
- Never correct silently. `pbg3 rtc --cart LABEL` only reports. `--confirm` performs the write.
- RTC status is read-only and is allowed during an active hunt; it holds only the short cart I/O lock.
- The CLI has no RTC-only action. A confirmed correction takes a pre-write backup, verifies the save core, writes the identical core plus a corrected RTC trailer, then reads back and verifies both core and RTC.
- A confirmed RTC correction consumes one flash write cycle. The pre-write backup is never pruned automatically.

### Checkpoint

- Only on explicit stop. Never automatically after a shiny.
- Refused on a read-only profile. The wrapper stops normally instead.
- Switch the running bot to the bundled `SaveAndQuit` mode via HTTP. The mode is also in the GUI dropdown.
- On a cold boot, press Start at the title and A at the main menu to load the save, then wait for the overworld. Presses are bounded; if the overworld is not reached, abort without writing.
- It never saves from a battle or unrelated menu. Wait for the overworld, perform the in-game save, and wait for the snapshot.
- Sync the snapshot, then stop the bot.
- If no safe save point is reached before timeout, abort without writing the cartridge and report that progress remains in the emulator state.
- Checkpoint is opt-in per cartridge, default off for hunt modes.

### Shiny handoff

- Poll the bot's `/emulator` endpoint for the Manual transition and `/shiny_log` for a new entry.
- One `[SHINY]` notification per new log entry. Do not replay old entries.
- On stop, query `/shiny_log`. If the latest shiny is newer than the latest synced snapshot, warn that the cartridge lacks it. If a newer snapshot exists but is unsynced, warn to run `pbg3 sync`.
- On detection, keep the bot alive, snapshot the cartridge save and shiny state, and notify.
- Wait for the user's manual in-game save; sync it automatically.
- Do not auto-exit. Do not auto-catch. If the user stops without saving, warn that the cartridge does not contain the shiny.
- The pokebot GUI stays available so the user can catch and save manually.

### CLI surface

The single entry point is `python pbg3.py <command>`. With no command and a TTY, it opens the interactive terminal menu.

Implemented: `doctor`, `init`, `add`, `carts`, `remove`, `protect`, `allow-writes`, `catch-filter`, `pause-on-hit`, `refresh`, `run`, `status`, `stats`, `stop`, `sync`, `rtc`, `write-test`, `backup`, `restore`, `logs`.

```text
pbg3 doctor
pbg3 init
pbg3 add LABEL
pbg3 carts
pbg3 protect --cart LABEL
pbg3 allow-writes --cart LABEL --confirm
pbg3 catch-filter --cart LABEL --on|--off
pbg3 pause-on-hit --cart LABEL --on|--off
pbg3 refresh --cart LABEL
pbg3 run [--cart LABEL] [--mode MODE] [--speed N] [--checkpoint]
pbg3 stop [--checkpoint]
pbg3 status [--json]
pbg3 stats
pbg3 sync
pbg3 backup [--out FILE]
pbg3 restore FILE --confirm
pbg3 logs [--tail N]
pbg3 rtc --cart LABEL [--confirm]
```

`run` is a foreground supervisor. `stop` uses the session state file to send a graceful stop to the run process. Ctrl+C follows the same path. `--json` is supported on status and doctor.

A session lock prevents two cart-backed commands from running at once. `run`, `add`, `refresh`, `write-test`, `rtc --confirm`, and `sync` acquire it. `status` reports the active session; `stop` requests a graceful shutdown.

A separate short-lived cart I/O lock serializes FlashGBX reads and writes. `rtc` status is read-only and may run during a hunt; it only reports busy if a cartridge read or write is in progress. Cart-writing commands are still refused while a run owns the session.

### Configuration

Global settings and per-cartridge settings. Per-cartridge defaults include bot mode, speed, checkpoint behavior, and last synced hash. CLI flags override. Configuration is human-readable and diffable.

v1 config records:

- FlashGBX path.
- pokebot directory.
- XDG data directory.

No package versions are pinned or downloaded.

### Notifications

- Terminal status line and bell.
- Desktop notification when available.
- Bot audio is the primary shiny alert.
- Events: shiny found, sync success, sync failure, cartridge removed, checkpoint complete, session crash.
- No ROM or save contents in notifications.
- No webhooks in v1.

### Safety invariants

- The cartridge ROM is never written. `flash-rom` is not used.
- Supported Gen 3 Pokémon profiles are write-enabled by default. Unknown ROMs are read-only until `allow-writes --confirm`. `protect` opts any profile out of writes. This is a safety guard, not a statement that a cart is expendable.
- A read-only profile may hunt and play, but save sync is disabled and refused.
- Only a writable profile is written. Every write still takes a pre-write backup and readback.
- No cartridge write without a verified pre-write backup.
- `restore` requires `--confirm`, a matching save fingerprint, a pre-write backup, and readback. It writes the 128 KiB save core only.
- No cartridge write from a file the emulator may still be writing.
- No cartridge write when the current save hash differs from the hash read at session start unless the write is the intended sync.
- No cartridge write after readback mismatch.
- The cartridge is only needed at session start and during save sync. The bot hunts from the emulator; disconnecting during a hunt is safe. Reconnect before an in-game save or before `pbg3 sync`. A failed sync keeps the snapshot for retry.
- No concurrent cartridge I/O.
- No session without a lock.
- Stale or mismatched state is archived, never deleted.
- Every failure leaves the cartridge in its pre-write state and reports recovery paths.
- FlashGBX exit code alone is never proof of success.

### Failure handling

- Cartridge removed during write: abort, verify what is present, keep backups, report.
- FlashGBX failure: no retry loop that can double-write; report and stop.
- Bot crash: leave the cartridge untouched; the state may be newer; offer resume and explicit checkpoint.
- Disk full during backup: refuse to write.
- Clock/RTC mismatch: warn; do not block shiny hunts, but document time-based effects.
- Bot cannot reach the overworld for checkpoint: abort without writing; report state path.

## Testing Decisions

- **Pure logic in CI**: save normalization, hashing, fingerprint stability, reconciliation matrix, backup pruning, CLI parsing.
- **One process-boundary stub**: cartridge backend and bot runtime fakes assert ordering and abort-before-write. No protocol emulation.
- **Hardware smoke gates releases**: real reader plus a test cartridge you own. Covers dump, backup, restore, readback verification, abort paths, cartridge removal, state mismatch, and checkpoint.
- **No copyrighted fixtures.** Synthetic save blobs for parsing; real cartridge for hardware behavior.
- Shiny handoff is tested with injected HTTP sequences, not by forcing a real shiny.

## Out of Scope

- Live cartridge RAM access or input injection on real hardware.
- Real-hardware botting or vision-based automation.
- Parallel cart-backed sessions or multiple readers.
- Windows and macOS in v1.
- Our own graphical interface.
- Reimplementing FlashGBX, mGBA, or pokebot.
- Distributing ROMs, BIOS files, or save files.
- Auto-catching shinies.
- Runtime downloader, updater, manifest, or generation manager.
- Webhooks.
- Guaranteeing community acceptance of emulator-originated saves.
- Mode-specific bot logic changes.
