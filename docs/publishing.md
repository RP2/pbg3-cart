# Publishing

Status: repository stays private until v0.1.

Default assumption: every tracked file and commit message is public. Write as if the repository is already public, even while it is private.

## Purpose

Publish the project's contract, not the working material. A private repo becomes public with its entire history, so anything committed now is permanent unless history is rewritten.

## Public at v0.1

- `CONTEXT.md`
- `docs/adr/`
- `docs/specs/`
- `docs/plan.md`
- `docs/hardware-smoke.md` (template and pass/fail summary)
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

## v0.1 gate

v0.1 is the first runnable release, not the finished product:

- `pbg3 doctor` works on a clean Linux account.
- Pinned runtime provisioning and rollback work.
- Read-only cartridge path works: detect, ROM dump/cache, save dump, fingerprint, profile.
- No cartridge write path is exposed yet.

Publishing before v0.1 is allowed only if you want collaborators and accept the history rule above.

## Pre-publish checklist

- [ ] `git status` clean; no untracked private files.
- [ ] `git ls-files` contains no ROMs, saves, states, logs, reports, or secrets.
- [ ] `git grep -i` for tokens, webhook URLs, serial numbers, save hashes, home paths.
- [ ] Secret scan (`gitleaks` or `trufflehog`) on the full history.
- [ ] ADRs read neutrally: no personal commentary, no upstream politics.
- [ ] README states status, scope, safety, legal, and license.
- [ ] Hardware smoke summary is redacted and attached to the release.
- [ ] `cargo fmt`, `cargo clippy -D warnings`, `cargo test` pass.
- [ ] Install script and checksums work on a clean machine.
- [ ] Release notes list pinned component versions and the hardware report.
