# ADR 0002: Orchestrate upstream tools as pinned subprocesses; do not fork

- Status: Accepted
- Date: 2026-11-25

## Context

pokebot-gen3 (GPL-3.0, Python) and FlashGBX (GPL-3.0, Python) already implement the bot and cartridge I/O. Reimplementing either would take months and create a parity treadmill. Forking pokebot would duplicate maintenance and split support.

## Decision

The wrapper is a separate program. It invokes pokebot and FlashGBX as subprocesses, pinned by a manifest. It does not import their Python modules, patch their source, or ship a fork.

Small additive integration is allowed through documented extension points:

- a bundled pokebot plugin for the `SaveAndQuit` checkpoint mode
- generated pokebot profiles and configuration
- the bot's HTTP API

## Consequences

- Upstream updates are adopted by changing the manifest, not by rebasing a fork.
- The wrapper is limited to documented interfaces and must parse CLI output defensively.
- A FlashGBX CLI change is a compatibility event; the manifest update must verify it.
- The wrapper remains independently licensable, but is GPL-3.0 by choice for ecosystem simplicity.
