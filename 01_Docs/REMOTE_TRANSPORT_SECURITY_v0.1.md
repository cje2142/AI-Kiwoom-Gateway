# Remote Monitoring Transport Security v0.1

Date: 2026-09-30
Status: SECURITY POLICY READY / TRANSPORT DISABLED

## Goal

Define the security boundary for any future mobile/remote delivery of the
approved remote-safe monitoring snapshot.

This document does not enable a transport.

Current state:

- enabled=false
- transport=NONE
- external_listener_enabled=false
- bind_scope=NO_LISTENER

The local Gateway remains localhost-only.

## Approved payload boundary

A future transport may relay only the payload defined by:

01_Docs/REMOTE_MONITORING_CONTRACT_v0.1.mdIt must not expand the payload contract.

Forbidden exports include:

- APP KEY / SECRET / tokens / certificate password
- credential-presence detail
- account identifiers
- process IDs
- local filesystem paths
- machine/device identifiers
- raw market payloads
- order/execution interfaces

## Authentication and encryption

Any future transport requires both:

- authentication
- encryption in transit

Anonymous access is prohibited.

Plaintext remote transport is prohibited.

Authentication material must be independent from Kiwoom broker credentials.
Broker credentials must never be reused as remote-monitoring credentials.

## Direction and exposure

Preferred architecture is outbound-only from the local machine after explicit
approval.

No direct public listener on the Gateway PC is approved by this policy.

Allowed future candidates for separate review:

- TAILSCALE_PRIVATE
- TLS_AUTHENTICATED_RELAYThese names are approved design candidates only, not enabled implementations.

Any candidate must preserve:

- localhost-only Gateway Adapter/Consumer
- remote-safe payload allowlist
- no inbound broker control path
- no credential export
- no order or execution path

## Remote command prohibition

A remote monitoring client must never be authorized to:

- start/stop/restart Adapter or Consumer
- perform OpenAPI login
- submit credentials or certificate passwords
- enable execution
- authorize orders
- alter retention policy
- trigger retention deletion
- modify Gateway configuration
- disable safety checks

Remote monitoring is observation-only.

## Enablement gate

Before any transport can be enabled, all of the following are required:

1. explicit operator approval
2. transport-specific threat review
3. authentication design validation
4. encryption validation
5. payload allowlist validation
6. replay/duplicate-request behavior review
7. secret-storage review
8. logging/redaction review
9. fail-closed disconnect behavior review
10. rollback/disable procedure## Failure behavior

Remote transport failure must not affect:

- Gateway data collection
- OpenAPI connection
- Adapter/Consumer process state
- local monitoring
- retention policy
- execution/order safety

If remote delivery fails, local Gateway operation continues unchanged.

Remote transport must never be an availability dependency for Gateway v0.1.

## Current decision

Do not enable external transport yet.

The correct next implementation stage, when explicitly approved, is a minimal
outbound-only proof of concept using only the remote-safe snapshot and no
control channel.
