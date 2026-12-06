# ADR 0003: uv-managed Python runtime; no system Python requirement

- Status: Deferred for v1 (see ADR 0009)
- Date: 2026-11-25

## Context

pokebot requires a supported Python version, a set of native dependencies, and a matching libmgba build. The current install path is the main source of user pain. Asking users to install Python, Tk, libmgba, and pip packages reintroduces that pain.

## Decision

The CLI downloads a pinned `uv` binary and uses it to install a pinned Python version into a private cache, then syncs pokebot's dependencies into an isolated environment inside a runtime generation. The user never installs or activates Python.

FlashGBX is consumed as its standalone release binary, not as a Python package.

## Consequences

- One-command setup is possible without root and without touching system Python.
- The wrapper owns runtime provisioning, cache layout, and rollback.
- Downloads must be checksum-verified.
- Offline use requires a prepared runtime generation.
- The manifest must pin uv, Python, pokebot, libmgba, and FlashGBX together.
