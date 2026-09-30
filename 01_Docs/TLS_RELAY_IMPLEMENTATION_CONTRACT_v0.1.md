# TLS Relay Implementation Contract v0.1

Date: 2026-09-30
Status: OFFLINE IMPLEMENTATION CONTRACT / REAL NETWORK DISABLED

## Purpose

Define the code-level contract for a future TLS relay publisher while proving behavior first with an offline simulator.

## Required pipeline

1. Read only the remote-safe snapshot object.
2. Require `remote_safe=true` and `READ_ONLY` mode.
3. Reject forbidden privacy flags and any execution/order capability.
4. Canonicalize the approved object and compute SHA256.
5. Validate freshness from `generated_at_utc`.
6. Store only latest-state semantics in the offline relay.
7. Treat the same SHA256 as an idempotent duplicate.
8. Expire relay state using bounded TTL.
9. Emit redacted audit metadata only.
10. Never block or mutate Gateway state if relay delivery fails.

## Offline simulator requirements

The simulator performs no external communication. It models success, duplicate, stale, rejection, timeout and unavailable-relay outcomes entirely in memory.

It must support latest-state replacement, duplicate detection by SHA256, bounded TTL expiry, failure injection, bounded retry simulation, fail-open-for-Gateway behavior, and audit metadata limited to timestamp/verdict/byte_count/SHA256/reason_code.

## Forbidden behavior

Relay content and audit metadata must not contain broker secrets, account identifiers, raw market payloads, remote command capability, order/execution capability, process control, retention control, local paths or machine identifiers.

## Real-network boundary

Passing the offline simulator does not authorize a real relay endpoint or network connection. Network egress remains disabled until a later explicit operator-approved gate.
