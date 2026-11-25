# ADR 0006: Hardware smoke gates releases; thin unit tests run in CI

- Status: Accepted
- Date: 2026-11-25

## Context

The highest-risk behavior is writing to a real cartridge. Mocking the GBxCart protocol or re-testing FlashGBX would create a large fake to maintain and would not prove real write safety. CI cannot access hardware. Contributors need a way to validate changes without owning a cart.

## Decision

Use three thin layers:

1. Pure-logic tests in CI for fingerprinting, reconciliation, hashing, backup pruning, manifest verification, and CLI parsing.
2. One process-boundary stub behind `CartBackend`/`BotRuntime` for orchestration order and abort semantics. No GBxCart emulator.
3. A hardware smoke suite run against a real reader and a disposable reproduction cartridge. Releases are gated on a completed hardware report.

## Consequences

- Real hardware remains the authoritative proof for cartridge writes.
- CI stays fast and small.
- Releases require manual hardware time, but releases are infrequent.
- Test code stays bounded; no copyrighted save fixtures and no protocol reimplementation.
