# pbg3-cart — Implementation Plan

Status: design scaffold. No code until the seams are confirmed.

## Goal

A Linux CLI that makes one cartridge-backed pokebot session safe, automated, and one-command. Insert cartridge, run, let it hunt or grind, stop, unplug with a verified save on the cartridge.

## Non-goals (guardrails)

- No live cartridge RAM access, input injection, or real-hardware botting.
- No parallel cart-backed sessions and no multi-reader support.
- No Windows or macOS in v1. Keep OS-specific code behind adapters.
- No fork of pokebot-gen3 or FlashGBX.
- No reimplementation of the GBxCart protocol or mGBA.
- No ROM, BIOS, or save distribution.
- No GUI.
- No auto-catching shinies.
- No mode-specific gameplay changes.

## Seams to confirm before BUILD

1. **CartBackend** — detect, read ROM, read save, write save, verify readback. Real: FlashGBX subprocess. Stub: canned results and call-order assertions.
2. **BotRuntime** — provision generation, start, health, stop, checkpoint. Real: uv + pinned pokebot. Stub: lifecycle recorder.
3. **SyncPolicy** — pure fingerprint, reconciliation, backup, prune, verification decisions. No I/O.
4. **ShinyWatcher** — HTTP poll for Manual transition and shiny log growth. Stub injects sequences.

If a phase needs another seam, add it there with a one-paragraph justification. Do not pre-build interfaces.

## Rust workspace (proposed)

Three crates, split only along real boundaries:

- `pbg3-core` — pure domain: manifest types, cart identity, reconciliation, sync policy, error taxonomy, traits. No filesystem, process, network, or time access except injected values.
- `pbg3-adapters` — FlashGBX backend, uv/pokebot runtime, HTTP client, notifier, XDG store, process supervisor, lock.
- `pbg3-cli` — `clap` surface, session orchestrator, status output, control socket.

Plus `plugins/pbg3_save_and_quit.py`, installed into each runtime generation.

Dependency direction: cli → adapters → core. Core depends on nothing project-specific.

## Repo layout

```
pbg3-cart/
├── Cargo.toml                  # workspace
├── rust-toolchain.toml
├── crates/
│   ├── pbg3-core/
│   ├── pbg3-adapters/
│   └── pbg3-cli/
├── plugins/
│   └── pbg3_save_and_quit.py
├── scripts/
│   ├── install.sh
│   └── hw-smoke.sh
├── tests/
│   └── fixtures/               # synthetic only
├── docs/
│   ├── adr/
│   ├── specs/
│   ├── plan.md
│   └── hardware-smoke.md
├── .github/workflows/
│   ├── ci.yml
│   └── release.yml
├── CONTEXT.md
├── README.md
├── CONTRIBUTING.md
├── SECURITY.md
├── LICENSE
└── .gitignore
```

## Phase 0 — Confirm and freeze

Deliverables:
- Confirm seams, repo location, and crate split.
- Accept ADRs 0001–0008 or amend before code.
- Add `LICENSE` (GPL-3.0), `README`, `CONTRIBUTING`, `SECURITY`, `.gitignore`.
- Keep the repository private until v0.1. Raw notes and filled hardware reports never enter git.
- Initialize git only after confirmation.

Acceptance:
- No unresolved decision that changes the session lifecycle, sync semantics, or data ownership.

## Phase 1 — Foundation, doctor, manifest, runtime

Deliverables:
- CLI skeleton with `doctor`, `init`, `update --check`, `update`, `rollback`, `status --json`.
- XDG store, lock file, config loading, logging.
- Pinned manifest parser and checksum verification.
- uv bootstrap: download pinned uv, install pinned Python, stage a generation.
- FlashGBX standalone binary fetch and staging.
- `doctor` checks: distro, serial device, udev/dialout, FlashGBX, uv, Python, disk, lock, runtime generation.
- CI: fmt, clippy, unit tests.

Acceptance:
- On a clean Linux user account, `doctor` explains every missing prerequisite with an exact fix.
- `update --check` reports current vs available generation without changing anything.
- `update` is atomic; a killed update leaves the previous generation active.
- `rollback` activates the previous generation.
- Corrupt checksum aborts before activation.
- No root required; no system Python touched.

Tests:
- Manifest parsing, checksum failure, generation activation/rollback, lock contention, config precedence.
- One stub process runner for command-order tests.

## Phase 2 — Cartridge read path and identity

Deliverables:
- `CartBackend` trait + FlashGBX implementation.
- Cartridge detection, header parsing, ROM dump and cache by hash.
- Save dump, size/type checks, save fingerprint.
- Cartridge profile create/load, label pairing, fingerprint mismatch refusal.
- ROM allowlist enforcement and `--allow-unknown-rom` recording.
- Refusal on blank/new save.
- `pbg3 carts`, `pbg3 backup`, `pbg3 doctor` cartridge section.

Acceptance:
- First run dumps ROM; second run reuses cache and is fast.
- Two cartridges of the same game produce distinct profiles via fingerprint and label.
- Unknown ROM is refused unless explicitly allowed; allow path validates header and records the hash.
- Blank save is refused with a clear "create a save on hardware first" message.
- No write path exists yet.
- Cartridge removal during read produces a clean error.

Tests:
- Header parsing, hash cache hit/miss, fingerprint stability, fingerprint mismatch, unknown-ROM policy, blank-save refusal.
- Backend stub for FlashGBX failure modes.

## Phase 3 — Bot runtime and session start

Deliverables:
- `BotRuntime` trait + uv/pokebot implementation.
- Runtime generation layout, bot checkout, dependency sync, libmgba resolution, plugin install.
- Bot profile generation: metadata, per-profile HTTP config with a free port, config templates.
- Headless launch, HTTP readiness, health polling, graceful stop.
- Foreground supervisor, Ctrl+C handling, control socket for `pbg3 stop`.
- `pbg3 run --mode Manual` end-to-end without cartridge writes.

Acceptance:
- `run` starts the bot headless, reaches HTTP health, and reports fps, bot fraction, mode, and profile.
- Ctrl+C and `pbg3 stop` both converge on the same graceful path.
- Bot exit code and stderr are captured and surfaced.
- Port collision is impossible within a session.
- Cartridge untouched.
- Runtime provisioning is reproducible from the manifest.

Tests:
- BotRuntime stub lifecycle, stop timeout, crash classification, port allocation, profile YAML validity.
- One real local smoke with a test ROM only if available; not in CI.

## Phase 4 — Sync engine

Deliverables:
- Watch the bot's save-snapshot directory.
- Debounce until file size and hash are stable.
- Pre-write cartridge backup, write through FlashGBX, readback verify.
- Rolling backup retention (10) plus pre-write backup.
- Sync queue with one cartridge operation at a time.
- Abort on cartridge removal, readback mismatch, disk full, or hash change.
- `pbg3 sync` manual trigger for the latest completed snapshot.

Acceptance:
- An in-game save reaches the cartridge within ~3 seconds of stability.
- Readback hash matches the snapshot hash.
- Injected write failure leaves the cartridge unchanged.
- Cartridge removal mid-write aborts and reports recovery paths.
- Backups prune to ten; pre-write backup never pruned.
- `current_state.ss1` and `current_save.sav` are never used as sync input.

Tests:
- Prune policy, stability/debounce, verification, failure injection, removal, queue serialization.
- No mock of FlashGBX internals; stub only at `CartBackend`.

## Phase 5 — Reconciliation and state archive

Deliverables:
- Last-synced hash in cartridge profile.
- Reconciliation matrix implementation.
- State archive on mismatch, with reason and timestamp.
- Import path for cartridge save into bot profile.
- Startup report: cart wins, state resumed, or refusal.

Acceptance:
- Hardware play between sessions is detected and never overwritten.
- Unchanged cartridge resumes state.
- Missing state imports cartridge save.
- New/blank save refuses.
- Archived states are never deleted automatically.
- Logs state exactly which branch ran and why.

Tests:
- Full matrix, hash edge cases, archive naming, idempotent restarts.

## Phase 6 — Checkpoint mode

Deliverables:
- Bundled `SaveAndQuit` plugin.
- Explicit-stop flow: stop automation, invoke checkpoint, wait for in-game save, sync, exit.
- Timeout and unsafe-state abort.
- `pbg3 save-now`.
- Per-cartridge checkpoint setting, default off for hunts.

Acceptance:
- On a grind mode, `pbg3 stop` produces a cart save containing the session's progress.
- If the overworld cannot be reached, the cartridge is not written and the state retains progress.
- The plugin loads after every runtime update.
- No automatic checkpoint after a shiny.

Tests:
- Plugin load check, stop timeout, unsafe state abort, sync-after-checkpoint ordering.
- Hardware smoke verifies the resulting save on a real cartridge.

## Phase 7 — Shiny watcher and notifications

Deliverables:
- HTTP poller for `/emulator` and `/shiny_log`.
- Handoff state machine: detecting, manual, waiting-for-save, synced, stopped-unsaved.
- Snapshot of cartridge save and shiny state on detection.
- Terminal, desktop, webhook notifiers with retry and redaction.
- Warning on stop when the last in-game save predates the shiny.

Acceptance:
- Injected shiny sequence keeps the bot alive and produces exactly one notification per event.
- Manual save syncs automatically.
- Stop without save warns that the cartridge lacks the shiny.
- No notification contains ROM or save contents.
- Webhook failure never blocks the session.

Tests:
- Injected HTTP sequences, duplicate detection suppression, notifier retry, stop-without-save warning.

## Phase 8 — Hardening and hardware smoke

Deliverables:
- `scripts/hw-smoke.sh` and the checklist in `docs/hardware-smoke.md`.
- Fault injection: removal, corrupt temp, disk full, checksum mismatch, process kill.
- Long soak: multi-hour hunt/grind, RSS, log growth, backup growth.
- Recovery documentation.

Acceptance:
- Full hardware smoke passes on a disposable reproduction cartridge.
- Cartridge is byte-identical after every aborted write.
- Long soak shows bounded memory, disk, and backup growth.
- No manual file editing required in any supported flow.

## Phase 9 — Release and open source

Deliverables:
- Static `x86_64-unknown-linux-musl` binary, checksums, install script.
- GitHub release workflow, CI workflow, issue templates.
- README with safety, legal, and provenance warnings.
- CONTRIBUTING with hardware test expectations.
- SECURITY with supply-chain policy and reporting.
- Versioned manifest published with each release.
- Completed `docs/publishing.md` checklist: clean history, no private material, redacted hardware report.

Acceptance:
- One-line install works on a clean Linux machine.
- `pbg3 doctor` passes or gives actionable fixes.
- Release notes include the hardware smoke report reference.
- No secrets, ROMs, saves, or personal paths in the repo or artifacts.

## Risk register

| Risk | Impact | Mitigation |
|---|---|---|
| Cartridge save corruption | Critical | Pre-write backup, readback verify, abort on mismatch, hardware smoke |
| Stale state overwrites hardware progress | High | Cart wins matrix, archived states, hash guard |
| FlashGBX CLI drift | High | Pinned manifest, compatibility check, rollback |
| pokebot profile/ROM changes | High | Pinned commit, allowlist check, compatibility smoke |
| Save fingerprint wrong | Medium | Validate across five English games, refuse on ambiguity |
| RTC trailer mismatch | Medium | Round-trip test, document time-based effects |
| Checkpoint fights active mode | Medium | Explicit stop only, mode allowlist, timeout abort |
| Shiny event missed | Medium | Poll both emulator state and shiny log; idempotent detection |
| udev/permissions friction | Medium | Doctor with exact rule, no silent sudo |
| User unplugs mid-write | High | Removal detection, abort, backups, recovery docs |
| Supply-chain tampering | High | Checksums, TLS, pinned assets, optional signatures |
| Scope creep into live hardware | High | Non-goals, ADR 0005, no interfaces for it |

## Open questions

1. FlashGBX CLI exit codes, action names, and output stability. Freeze the backend contract after inspection.
2. mGBA 0.10+ RTC data vs FlashGBX trailer: exact size and round-trip behavior on a real cartridge.
3. Save fingerprint offsets and stability for English RSE/FRLG, including new-game and save-corruption cases.
4. Which bot modes reliably reach the overworld for checkpointing. Build an allowlist, not a denylist.
5. Save-snapshot filename collisions when two in-game saves occur in the same second.
6. Cartridge removal detection: serial disappearance vs FlashGBX error classification.
7. Manifest hosting and signing: GitHub release assets now, minisign optional later.
8. Hardware smoke cartridge sourcing and report format. No copyrighted fixtures in the repo.
9. Update compatibility when pokebot changes profile layout or HTTP endpoints.
10. Webhook schema and redaction rules.

## Definition of done for v1

A user can install with one command, insert a supported English Gen 3 cartridge, run an overnight hunt or grind, receive a shiny notification, catch and save manually, and unplug with a verified save on the cartridge. Every failure path leaves the cartridge unchanged and explains recovery. Updates and rollback are atomic. CI covers pure logic; a hardware smoke report gates the release. The project is documented, GPL-3.0, and explicitly unofficial.
