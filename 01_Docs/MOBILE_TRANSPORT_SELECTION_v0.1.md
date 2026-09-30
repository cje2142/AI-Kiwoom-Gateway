# Mobile Transport Selection v0.1

Date: 2026-09-30
Status: DESIGN SELECTION READY / TRANSPORT DISABLED

## Decision

Preferred candidate for the first future real-network PoC: `TLS_AUTHENTICATED_RELAY`

Fallback candidate: `TAILSCALE_PRIVATE`

This is a design selection only. It does not authorize network access.

## Why relay is preferred

The current Gateway policy prefers outbound-only delivery and keeps the local Gateway localhost-only with no inbound command path. A TLS-authenticated relay can preserve that boundary by allowing the local PC to publish only the remote-safe snapshot through an outbound connection while a mobile client reads from the relay independently.

This minimizes coupling between mobile access and the Gateway PC.

## Tailscale position

TAILSCALE_PRIVATE remains an approved fallback candidate because it can provide private authenticated connectivity without public exposure. However, a normal mobile-to-PC monitoring flow introduces a private inbound access path or private listener surface on the PC. That is a broader exposure model than the current outbound-only preference, even when it is not public.

Therefore it is not the first PoC candidate under the current policy.

## Relay constraints

A future relay PoC must preserve all existing invariants: local Gateway and Consumer remain localhost-only; source is only the remote-safe snapshot; publish is outbound-only; mobile has no route to local control surfaces; broker credentials are never reused/exported; authentication and encryption are mandatory; raw market payloads and order/execution/control interfaces are forbidden; relay failure cannot block local Gateway operation.

## Data lifecycle

The relay should hold only the latest sanitized status object or a very small bounded history required for monitoring. Long-term market-data retention is not part of this transport.

TTL, relay retention, authentication material storage, endpoint ownership and mobile-client access policy require separate approval before real networking.

## Next gate

Before any real relay connection exists, the project must add and validate: relay threat model; endpoint ownership/allowlist; independent auth design; TLS hostname/certificate validation; publish timeout/bounded retry; payload SHA256/redacted audit; relay TTL/bounded retention; mobile read-only authorization; simulated failure isolation; explicit rollback/disable procedure.

Until that gate passes, transport remains NONE and network egress remains OFF.
