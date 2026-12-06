# Publishing

Status: private until the maintainer flips visibility. Target: public alpha, then v0.1.

Default assumption: every tracked file and commit message is public. Write as if the repository is already public, even while it is private.

## Purpose

Publish the project's contract, not the working material. A private repo becomes public with its entire history, so anything committed now is permanent unless history is rewritten.

## Public material

- `CONTEXT.md`
- `docs/adr/`
- `docs/specs/`
- `docs/plan.md`
- `docs/hardware-smoke.md` (template and pass/fail summary)
- `docs/udev.md`
- `README.md`
- `CONTRIBUTING.md`
- `SECURITY.md`
- `LICENSE`
- source code, tests, CI, release artifacts

## Never publish

- Raw interview or grilling transcripts.
- Half-formed alternatives and token/time estimates.
- Personal goals, opinions about maintainers, or upstream commentary.
- Filled hardware reports: reader serials, cart labels, save fingerprints, save hashes, logs, personal paths.
- Webhook URLs, tokens, secrets.
- ROMs, BIOS files, saves, save states.
- Unfixed vulnerability details.

These belong in ignored paths: `notes/`, `docs/private/`, `hardware-reports/`, or outside the repo.

## History rule

If any private material was ever committed, do not simply delete it before publishing. Either:

- rewrite history with `git filter-repo` and re-verify, or
- publish a clean repository with a squashed initial commit.

Never rely on a later commit removing a secret. Assume every committed byte is public.

## Current alpha gate

Implemented:

- `doctor`, `init`, cart profiles, cached ROM reuse.
- Read-only cartridge probe with GBA guardrails.
- Bot profile import, GUI launch, session lock, status, stats, stop.
- Supported Gen 3 Pokémon profiles are write-enabled by default; unknown ROMs are read-only until explicitly enabled. `protect` opts out.
- No-op write proof with backup and readback.
- RTC status and explicit correction.
- Save watcher, local snapshots during the session, core-only final sync on clean close/stop, readback verification, rolling backups.
- Real shiny save sync on the sacrificial cartridge.
- `SaveAndQuit` checkpoint verified on hardware from the overworld.
- Cold-boot checkpoint verified through the intro/title.
- One shiny notification per new entry; stop-without-save warning.
- Save fingerprint from trainer data; same-game/new-game refusal.
- `backup`, `restore`, and `logs` commands.
- Save refresh at session start; stale bot state archived.

Pending:

- Full hardware smoke: abort paths, removal, soak.
- Same-game second-cart hardware test.
- Cold-boot checkpoint retest.

Publishing as alpha is acceptable while the pending items are clearly marked. Publishing as v0.1 waits for a completed hardware smoke report and the cold-boot checkpoint retest.

## Pre-publish checklist

- [ ] `git status` clean; no untracked private files.
- [ ] `git ls-files` contains no ROMs, saves, states, logs, reports, symlinks, or secrets.
- [ ] `git grep -i` for tokens, webhook URLs, serial numbers, save hashes, home paths.
- [ ] Secret scan (`gitleaks` or `trufflehog`) on the full history.
- [ ] ADRs read neutrally: no personal commentary, no upstream politics.
- [ ] README states status, scope, safety, legal, and license.
- [ ] Hardware smoke summary is redacted and attached to the release.
- [ ] `./.venv/bin/python -m unittest discover -s tests -v` passes.
- [ ] CI workflow passes on the target Python versions.
- [ ] License is consistent across README, CONTRIBUTING, ADR 0008, and `pyproject.toml`.
- [ ] Release notes list the FlashGBX and pokebot versions tested.
