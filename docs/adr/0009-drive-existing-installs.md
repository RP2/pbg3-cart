# ADR 0009: Drive existing installs in v1; defer provisioning

- Status: Accepted
- Date: 2026-12-06

## Context

The user already has pokebot-gen3 and FlashGBX installed. Building a downloader, pinned manifest, runtime generation manager, and updater would consume weeks before the first safe cartridge write is proven. The risky part is save transfer, not installation.

## Decision

v1 records the paths to the user's FlashGBX and pokebot-gen3 installations and drives them as subprocesses. The project's own code is a standard-library Python package run from a project `.venv`. There is no downloader, manifest, generation manager, or updater in v1. The wrapper adds only a dedicated pokebot profile and a small plugin.

## Consequences

- The first useful sync is reachable much sooner.
- Setup requires the user to install pokebot-gen3 and FlashGBX and create the bot `.venv`.
- There is no atomic update or rollback. Upstream updates are applied by the user.
- A packaged, pinned runtime can be added later without changing the session or sync contracts.
- ADR 0003 is deferred for v1.
