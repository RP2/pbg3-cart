# Contributing

Read `CONTEXT.md`, the ADRs, the spec, and the plan before changing behavior. Glossary terms are binding.

## Scope discipline

- No live cartridge RAM or input injection.
- No parallel cart-backed sessions.
- No fork of pokebot-gen3 or FlashGBX.
- No ROMs, BIOS files, or save files in issues, tests, or commits.
- No new seam without a phase justification.

## Development

- Rust workspace; `cargo fmt`, `cargo clippy -- -D warnings`, `cargo test`.
- Pure logic belongs in `pbg3-core` and must not touch filesystem, process, network, or clock directly.
- Adapters may touch the OS. Keep them thin.
- No async runtime unless a measured need appears.
- Conventional Commits. One coherent change per commit.

## Testing

- CI runs pure-logic tests and the process-boundary stub. No hardware required.
- Cartridge-touching changes require a completed hardware smoke report from `docs/hardware-smoke.md`.
- Do not add a fake GBxCart protocol or a fake mGBA. Stub only at `CartBackend` and `BotRuntime`.
- Synthetic save fixtures only. Never commit a real save or ROM.

## Hardware reports

Include:

- reader model, cartridge, game and revision
- distro and kernel
- FlashGBX, uv, Python, pokebot versions
- checklist results and failure logs

Do not include save contents or personal paths.

## Private material

The repository is private until v0.1 and becomes public with its full history. Every tracked file and commit message must be public-safe already; privacy is not a substitute for redaction. Do not commit:

- raw notes, interview transcripts, or opinions about upstream projects
- filled hardware reports, reader serials, cart labels, save fingerprints, or save hashes
- ROMs, saves, save states, logs, webhook secrets, or personal paths

Use the ignored paths `notes/`, `docs/private/`, and `hardware-reports/`. See `docs/publishing.md`.

## Decisions

Behavioral decisions need an ADR when all three hold: hard to reverse, surprising without context, and a real tradeoff. Otherwise document in the spec or plan.

## License

Contributions are GPL-3.0. By contributing you agree to license your work under GPL-3.0.
