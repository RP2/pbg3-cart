# Hardware smoke

Release gate. Run against a real GBxCart RW and a test cartridge you own. Do not run destructive tests on a save you care about.

## Prerequisites

- Linux test machine with the release binary.
- GBxCart RW connected; `pbg3 doctor` sees it.
- Test GBA cartridge you own (or a blank flash cartridge loaded with a ROM you legally own), with a supported English Gen 3 game and a save you can replace.
- A second backup of the save, stored outside the test machine.
- `pbg3 backup` verified before any destructive step.

## Test cases

### 1. Reader and permissions

- Run `pbg3 doctor`.
- Expected: reader detected, udev/dialout correct, FlashGBX reports the device, no root required.

### 2. Cartridge backup

- Run `pbg3 backup --out before.sav`.
- Run it again to `before-2.sav`.
- Expected: identical SHA-256, exit code 0, no cartridge write.

### 3. ROM dump and cache

- Pair the cartridge.
- Expected: ROM dumped, header validated, allowlist checked.
- Pair again.
- Expected: cache hit, no second dump, noticeably faster.

### 4. Read-only session

- Run `pbg3 run --mode Manual`.
- Confirm health, fps, bot fraction, profile, unique HTTP port.
- Stop with Ctrl+C.
- Expected: graceful stop, cartridge save hash unchanged.

### 5. In-game save sync

- Run a session, perform one in-game save in the emulator.
- Expected: snapshot detected within ~3 seconds, pre-write backup created, cartridge written, readback hash matches, rolling backups pruned to ten.
- Verify the save by loading it on hardware or via FlashGBX readback.

### 6. Checkpoint

- Run a grind mode that does not save in-game.
- Stop with `pbg3 stop`.
- Expected: SaveAndQuit reaches the overworld, saves in-game, snapshot syncs, cartridge contains the progress.
- Repeat with a mode that cannot reach the overworld.
- Expected: timeout abort, cartridge unchanged, state retains progress, report is explicit.

### 7. State mismatch

- Start a session, stop, then change the cartridge save on hardware.
- Start again.
- Expected: cartridge wins, stale state archived, cartridge imported, log names the branch.

### 8. Abort paths

- Remove the cartridge before a sync write. Expected: abort, cartridge unchanged, recovery paths printed.
- Corrupt the snapshot file. Expected: verification failure, no write.
- Fill the backup volume. Expected: refuse to write.
- Kill the bot process mid-session. Expected: cartridge untouched, state available for resume.
- Simulate a readback mismatch (temporary test build or modified snapshot). Expected: abort, pre-write backup retained.

### 9. Shiny handoff

Hardware does not need to produce a real shiny. Use an injected HTTP sequence against the watcher.

- Expected: bot stays alive, one notification, no auto-exit.
- Perform a manual in-game save. Expected: sync, cartridge contains the save.
- Stop without saving. Expected: warning that the cartridge lacks the shiny; no write.

### 10. Soak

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
uv / Python:
Bot commit:

[ ] 1 Reader and permissions
[ ] 2 Backup
[ ] 3 ROM dump and cache
[ ] 4 Read-only session
[ ] 5 In-game save sync
[ ] 6 Checkpoint
[ ] 7 State mismatch
[ ] 8 Abort paths
[ ] 9 Shiny handoff
[ ] 10 Soak

Failures:
Notes:
```

Attach the hardware report to the release. Do not attach saves or ROMs.
