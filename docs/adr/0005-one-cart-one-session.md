# ADR 0005: One cartridge, one session

- Status: Accepted
- Date: 2026-11-25

## Context

A cartridge holds one save. Parallel bot instances would diverge from that save and produce conflicting write-back. Supporting multiple readers or carts adds identity, routing, locking, and testing complexity before the single-cart path is proven.

## Decision

v1 serializes hardware work. One cartridge is paired with one active session at a time. A session lock prevents concurrent runs. Multi-cart support is limited to sequential pairing and later selection.

Parallel emulator hunts are explicitly out of scope for cart-backed sessions. A separate emulator-only mode may be considered later.

## Consequences

- Save-write conflicts are eliminated by construction.
- Throughput comes from emulation speed, not parallel cart sessions.
- The CLI must detect and refuse concurrent sessions clearly.
- Future multi-cart support requires a new ADR, not an incremental hack.
