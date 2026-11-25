# pbg3-cart

## Problem Statement

Running pokebot-gen3 against a physical cartridge currently means manual file juggling: dump the ROM, find and copy the save, keep the bot's profile in sync, remember which save is newer, and write the result back without corrupting anything. The setup is Python-heavy, the workflow is unsafe by hand, and there is no reliable link between an emulator session and the cartridge.

The user wants to insert a cartridge, run one command, let the bot hunt or grind at emulator speed, and unplug with the cartridge containing the resulting save. A shiny must stop automation, notify the user, and sync after the user catches and saves.

## Solution

A Linux CLI that owns a single cartridge-backed bot session.

The CLI dumps and caches the cartridge ROM, dumps the cartridge save, creates the bot profile, runs pokebot headless at unthrottled speed, and streams completed in-game saves back to the cartridge with verification. At session start the cartridge is authoritative. At session end the CLI optionally performs an in-game checkpoint before syncing. A shiny switches the bot to Manual, notifies the user, and waits for the user's manual save.

The user interacts only with the CLI. Python, uv, FlashGBX, and pokebot versions are provisioned from a pinned manifest and can be updated or rolled back atomically.

## User Stories

1. As a cartridge owner, I want to insert a cartridge and run one command, so that the bot uses the cartridge's ROM and save without me managing files.
2. As a shiny hunter, I want the bot to run overnight at emulator speed, so that I get more encounters per hour than on hardware.
3. As a shiny hunter, I want a notification and a Manual-mode bot when a shiny appears, so that I can catch it myself.
4. As a shiny hunter, I want my manual in-game save to reach the cartridge automatically, so that I can unplug and continue on hardware.
5. As a grinder, I want an explicit checkpoint before unplugging, so that levels and other progress are not stranded in an emulator save state.
6. As a user who plays on hardware between sessions, I want the cartridge save to win over a stale emulator state, so that hardware progress is never lost.
7. As a cautious user, I want every cartridge write backed up and verified, and aborted on any mismatch, so that a bad sync cannot destroy my save.
8. As a user, I want `doctor` to explain reader permissions, missing runtimes, and cartridge problems, so that setup failures are actionable.
9. As a user, I want atomic updates and rollback, so that an upstream change cannot strand me.
10. As a contributor, I want CI to validate logic without hardware, and a hardware smoke suite to gate releases, so that contributions are safe and reviewable.
11. As a maintainer, I want the project to orchestrate upstream tools instead of forking them, so that upstream fixes flow in and support does not split.

## Implementation Decisions

### Seams (provisional — confirm before BUILD)

1. **CartBackend** — detect cartridge, read ROM, read save, write save, verify readback. Real implementation shells out to FlashGBX. Test double returns canned process results and asserts call order. No GBxCart protocol reimplementation.
2. **BotRuntime** — provision a runtime generation, start the bot, report health, stop gracefully, run the checkpoint mode. Real implementation uses uv and a pinned pokebot checkout. Test double records lifecycle calls.
3. **SyncPolicy** — pure decision layer: fingerprinting, reconciliation, backup plan, prune plan, verification rules. No I/O. Highest-value unit-test target.
4. **ShinyWatcher** — polls the bot HTTP API for Manual transition and shiny log growth. Test double injects sequences.

These four are the minimum. Process boundaries already exist; no additional internal seams until a phase needs one.

### Components

- **CLI / session orchestrator** — parses commands, acquires the session lock, composes the components, reports status.
- **Manifest and updater** — resolves the pinned component set, verifies checksums, stages a runtime generation, activates it, and rolls back.
- **Cartridge backend** — wraps FlashGBX, serializes all cartridge I/O, normalizes errors, and verifies writes.
- **Bot runtime** — provisions uv, Python, pokebot, libmgba, and the bundled plugin; launches headless sessions; owns graceful shutdown.
- **Sync engine** — watches completed in-game save snapshots, debounces, backs up, writes, verifies, and prunes.
- **Shiny watcher** — polls the bot API, detects the handoff, and never auto-stops.
- **Notifier** — terminal, desktop, and optional webhook delivery with retry and redaction.
- **Store** — XDG configuration, data, cache, logs, locks, and per-cartridge profiles.
- **Checkpoint plugin** — adds a `SaveAndQuit` bot mode that waits for the overworld, saves in-game, and exits.

### Session lifecycle

1. Acquire the session lock. Refuse a second cart-backed session.
2. Detect the cartridge and read its header. Verify it is a supported Game Boy Advance cartridge.
3. Resolve the ROM: reuse a verified cached dump by hash, otherwise dump, validate, and cache.
4. Enforce the bot's ROM allowlist. If unknown, refuse unless explicitly allowed; when allowed, validate header and record the hash for the bot.
5. Read the cartridge save. Refuse new or blank saves until the user has created a save on hardware.
6. Derive the save fingerprint and resolve the cartridge profile. On fingerprint mismatch, refuse and ask for a relabel.
7. Reconcile the cartridge save with the last synced hash (see matrix).
8. Prepare a bot profile, unique HTTP port, and per-cartridge configuration.
9. Start the bot headless, wait for HTTP health, and attach the watcher.
10. Run until explicit stop, signal, or fatal error.
11. On stop, optionally run the `SaveAndQuit` checkpoint, wait for the in-game save snapshot, sync it, verify, and report.
12. Release the lock and leave the cartridge in a verified state.

### Reconciliation matrix

| Cartridge save vs last synced | Emulator state | Action |
|---|---|---|
| Unchanged | Present | Resume state. No cartridge write. |
| Changed | Present | Cartridge wins. Archive state, import cartridge save, log. |
| Unchanged | Missing | Import cartridge save. |
| Changed | Missing | Import cartridge save. |
| No save | Any | Refuse. Require a hardware-created save. |

A state archive is never deleted automatically. It is moved to a dated archive and reported.

### Save sync

- Trigger only on a new completed snapshot in the bot profile's save-snapshot directory.
- Wait for two seconds of file stability and a repeatable hash.
- Take a pre-write cartridge backup. Verify it.
- Write through FlashGBX. Read back. Compare hashes.
- On success, record the new last-synced hash and prune rolling backups to ten.
- On any failure, leave the cartridge as it was, keep the snapshot and pre-write backup, and report exact paths.
- Never sync `current_state.ss1` or a file the emulator may still be writing.
- Serialize cartridge I/O through one queue. One FlashGBX process at a time.

### Checkpoint

- Only on explicit stop. Never automatically after a shiny.
- Invoke the bundled `SaveAndQuit` mode with the existing bot profile and state.
- Wait for the overworld, perform the in-game save, and exit.
- If no safe save point is reached before timeout, abort without writing the cartridge and report that progress remains in the emulator state.
- Checkpoint is opt-in per cartridge, default off for hunt modes.

### Shiny handoff

- Poll the bot's emulator endpoint for the Manual transition and the shiny log for a new entry.
- On detection, keep the bot alive, snapshot the cartridge save and shiny state, and notify.
- Wait for the user's manual in-game save; sync it automatically.
- Do not auto-exit. Do not auto-catch. If the user stops without saving, warn that the cartridge does not contain the shiny.

### Runtime and updates

- One manifest pins pokebot commit, FlashGBX version, uv version, Python version, libmgba build, and wrapper version.
- `update` downloads and verifies a new generation, runs compatibility checks, activates it atomically, and keeps the previous generation.
- `rollback` activates the previous generation.
- Compatibility checks cover FlashGBX CLI actions, pokebot CLI startup, ROM allowlist presence, and plugin loading.
- No automatic upstream updates. A check may notify; applying is explicit.

### CLI surface

```
pbg3 doctor
pbg3 init
pbg3 carts
pbg3 run [--cart LABEL] [--mode MODE] [--speed N] [--checkpoint]
pbg3 stop
pbg3 status [--json]
pbg3 sync
pbg3 save-now
pbg3 backup [--out FILE]
pbg3 restore FILE
pbg3 update [--check]
pbg3 rollback
pbg3 logs
```

`run` is a foreground supervisor. `stop` uses a local control socket to request graceful shutdown. Ctrl+C follows the same path. `--json` is supported on status and doctor.

### Configuration

Global settings and per-cartridge settings. Per-cartridge defaults include bot mode, speed, checkpoint behavior, notification targets, and last synced hash. CLI flags override. Configuration is human-readable and diffable.

### Notifications

- Terminal status line and bell.
- Desktop notification when available.
- Optional generic or Discord-compatible webhook with retry and redaction.
- Events: shiny found, sync success, sync failure, cartridge removed, checkpoint complete, update available, session crash.
- No ROM or save contents in notifications.

### Safety invariants

- No cartridge write without a verified pre-write backup.
- No cartridge write from a file the emulator may still be writing.
- No cartridge write when the current save hash differs from the hash read at session start unless the write is the intended sync.
- No cartridge write after readback mismatch.
- No concurrent cartridge I/O.
- No session without a lock.
- Stale or mismatched state is archived, never deleted.
- Every failure leaves the cartridge in its pre-write state and reports recovery paths.

### Failure handling

- Cartridge removed during write: abort, verify what is present, keep backups, report.
- FlashGBX failure: no retry loop that can double-write; report and stop.
- Bot crash: leave the cartridge untouched; the state may be newer; offer resume and explicit checkpoint.
- Disk full during backup: refuse to write.
- Clock/RTC mismatch: warn; do not block shiny hunts, but document time-based effects.
- Update failure: keep the active generation; rollback is automatic on activation failure.

## Testing Decisions

- **Pure logic in CI**: fingerprint stability, reconciliation matrix, hash and verification rules, backup pruning, manifest verification, CLI parsing.
- **One process-boundary stub**: `CartBackend` and `BotRuntime` fakes assert ordering and abort-before-write. No protocol emulation.
- **Hardware smoke gates releases**: real reader plus disposable reproduction cartridge. Covers dump, backup, restore, readback verification, abort paths, cartridge removal, state mismatch, and checkpoint.
- **No copyrighted fixtures.** Synthetic save blobs for parsing; real cartridge for hardware behavior.
- Shiny handoff is tested with injected HTTP sequences, not by forcing a real shiny.

## Out of Scope

- Live cartridge RAM access or input injection on real hardware.
- Real-hardware botting or vision-based automation.
- Parallel cart-backed sessions or multiple readers.
- Windows and macOS in v1.
- A graphical interface.
- Reimplementing FlashGBX, mGBA, or pokebot.
- Distributing ROMs, BIOS files, or save files.
- Auto-catching shinies.
- Guaranteeing community acceptance of emulator-originated saves.
- Mode-specific bot logic changes.

## Further Notes

- FlashGBX CLI exit codes and output stability need verification before the backend contract is frozen.
- mGBA 0.10+ stores RTC data in save files; FlashGBX uses the agreed trailer. Verify size and round-trip compatibility on a real cartridge before enabling RTC-sensitive modes.
- Save fingerprint offsets and stability need validation against English Ruby, Sapphire, Emerald, FireRed, and LeafGreen saves, including new-game boundaries.
- Checkpoint safety varies by bot mode. Start with an allowlist of modes that reliably reach the overworld.
- Runtime hosting, checksum/signature policy, and update manifest location need a release-engineering decision.
- udev installation requires privileges; `doctor` should print the exact rule and never escalate silently.
- Upstream projects: pokebot-gen3, FlashGBX, libmgba-py, mGBA.
- License: GPL-3.0. Unofficial; not affiliated with upstream maintainers or Nintendo.
