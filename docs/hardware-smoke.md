# Hardware smoke

Release gate. Run against a real GBxCart RW and a test cartridge you own. Do not run destructive tests on a save you care about.

## Prerequisites

- Linux test machine with the project `.venv`.
- GBxCart RW connected; `python pbg3.py doctor` sees it.
- Test GBA cartridge you own, with a supported English Gen 3 game and a save you can replace.
- A second backup of the save, stored outside the test machine.
- A supported Gen 3 cartridge profile is write-enabled by default. `protect` can make it read-only. Every write still takes a pre-write backup and readback.
- A verified pre-write backup before any destructive step.

## Test cases

### 1. Reader and permissions

- Run `python pbg3.py doctor`.
- Expected: reader detected, udev permissions correct, FlashGBX and pokebot found.
- If the FlashGBX GUI is connected, `doctor` warns that the port is in use.

### 2. Cartridge profile and read path

- Run `python pbg3.py add LABEL` (or `refresh` for an existing profile).
- Expected: GBA platform, valid boot logo, valid header checksum.
- Expected: ROM reused from the bot `roms/` folder when present; dumped once only when missing.
- Expected: 128 KiB save core read; RTC captured when present; save is `131072` or `131088` bytes.
- Expected: save fingerprint stored; a different same-game cartridge or a new game under the same label is refused.
- Run again. Expected: no second ROM dump.

### 3. RTC status

- Run `python pbg3.py rtc --cart LABEL`.
- Expected: cart RTC and system time reported, with delta.
- Expected: no write unless `--confirm` is passed.
- `--confirm` writes the identical save core plus a corrected RTC trailer, then verifies readback.

### 4. Backup and explicit restore

- Run `python pbg3.py backup --cart LABEL`.
- Expected: read-only backup file, size `131072` or `131088`, no cartridge write.
- Run `python pbg3.py restore --cart LABEL FILE --confirm` with a save that matches the profile fingerprint.
- Expected: pre-write backup, core written, readback verified, rolling backup created.
- A mismatched fingerprint or missing `--confirm` must refuse.

### 5. No-op write proof

- Run `python pbg3.py write-test --cart LABEL`.
- Expected: pre-write backup created and verified; no write.
- Run with `--confirm`.
- Expected: identical 128 KiB core restored, no RTC trailer written, readback matches.
- Expected: this consumes one flash write cycle. Use the sacrificial cartridge.

### 6. Read-only session

- Run `python pbg3.py run --cart LABEL --mode Manual --smoke`.
- Expected: bot profile prepared, GUI launched at 1× with video on, HTTP health reached.
- Expected: no cartridge write.
- Run `python pbg3.py status` while a full session is active.
- Stop with `python pbg3.py stop`.
- Expected: graceful stop, session state removed.

### 7. Session start refresh and state archive

- Stop a session, then change the cartridge save on hardware.
- Start again.
- Expected: cartridge wins, stale bot state and save archived, cartridge save imported.
- Expected: no manual file deletion.

### 8. In-game save sync (core sync passed; full abort/soak pending)

- Run a session, perform one in-game save in the emulator, or complete a checkpoint.
- Expected: snapshot detected after stability, pre-write backup created, core written, readback hash matches.
- Expected: rolling backups pruned to ten; pre-write backups retained.
- Expected: `current_state.ss1` and `current_save.sav` are never used as sync input.
- Expected: safe to disconnect during a hunt; a failed sync keeps the snapshot for retry.

### 9. Checkpoint (core checkpoint passed; cold boot retest pending)

- Run a grind mode that does not save in-game, or start from a cold boot.
- Stop with checkpoint.
- Expected: `SaveAndQuit` passes the title/main menu, reaches the overworld, saves in-game, snapshot syncs, cartridge contains progress.
- Repeat with a mode that cannot reach the overworld.
- Expected: timeout abort, cartridge unchanged, progress remains in the state.

### 10. Abort paths

- Remove the cartridge before a sync write. Expected: abort, cartridge unchanged, recovery paths printed.
- Corrupt the snapshot file. Expected: verification failure, no write.
- Fill the backup volume. Expected: refuse to write.
- Kill the bot process mid-session. Expected: cartridge untouched, state available for resume.
- Simulate a readback mismatch (test build or modified snapshot). Expected: abort, pre-write backup retained.

### 11. Shiny handoff

- The bot switches to Manual and enables audio on a shiny. Confirm the GUI stays alive.
- Confirm exactly one `[SHINY]` line per new entry.
- Perform a manual in-game save. Expected: the save watcher syncs it.
- Stop without saving. Expected: a warning that the cartridge lacks the shiny; no write.

### 12. Soak

- Run a multi-hour hunt or grind.
- Expected: bounded RSS, bounded logs, bounded backups, no lost syncs, no spuriously written cartridges.

## Pass criteria

- Every successful sync has a matching readback hash.
- Every aborted write leaves the cartridge byte-identical to the pre-write backup.
- No test requires manual file editing.
- Logs identify the reconciliation branch, sync outcome, and recovery paths.
- The cartridge still boots and loads the save on hardware after the suite.

## Report template

```
Version:
Commit:
Date:
Reader:
Cartridge:
Game / revision:
Distro / kernel:
FlashGBX version:
pokebot version:
Python / venv:

[ ] 1 Reader and permissions
[ ] 2 Cartridge profile and read path
[ ] 3 RTC status
[ ] 4 Backup and explicit restore
[ ] 5 No-op write proof
[ ] 6 Read-only session
[ ] 7 Session start refresh and state archive
[ ] 8 In-game save sync
[ ] 9 Checkpoint
[ ] 10 Abort paths
[ ] 11 Shiny handoff
[ ] 12 Soak

Failures:
Notes:
```

Attach the hardware report to the release. Do not attach saves or ROMs.
