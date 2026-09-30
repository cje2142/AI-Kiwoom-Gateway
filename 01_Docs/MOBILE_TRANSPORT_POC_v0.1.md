# Mobile Transport PoC Design v0.1

Date: 2026-09-30
Status: DESIGN READY / DRY-RUN ONLY / NETWORK DISABLED

## Purpose

Define the minimal proof-of-concept boundary for future mobile delivery of the existing remote-safe monitoring snapshot without enabling any external transport.

This PoC is design-only. It serializes and validates an approved payload boundary. It does not open a listener, contact a relay, create a tunnel, change firewall rules, store transport credentials, or transmit data.

## Architectural boundary

Local Gateway components remain unchanged and localhost-only. The only approved source is `runtime_data/ops/state/remote_status_snapshot.json`, produced by `remote_status_snapshot.ps1` under `REMOTE_MONITORING_CONTRACT_v0.1`.

Direction is strictly outbound-only if a later transport is separately approved. There is no inbound control channel.

## Approved data classes

Only operational metadata already present in the remote-safe snapshot may be relayed: schema/version and timestamp, overall state/reason codes, coarse Adapter/Consumer state, OpenAPI connected/server type, front future code/name, realtime registration/callback age/AdapterSequence, aggregate failure counters, aggregate runtime-data size/file count, disk free bytes, operating-policy booleans, and privacy booleans.

No new market-data fields may be added by the transport layer.

## Forbidden data

Broker APP KEY/SECRET/OAuth token/certificate password, credential-presence detail, account identifiers, PIDs, local filesystem paths, machine/device identifiers, raw REST/WebSocket/OpenAPI payloads, and order/execution/account-control interfaces are forbidden.

## Authentication and encryption

No credential or endpoint is configured in this PoC. Any later transport must use authentication material independent from Kiwoom broker credentials and authenticated encryption in transit. Anonymous or plaintext transport is prohibited.

## Delivery behavior

Current mode is `DESIGN_ONLY / DRY_RUN_SERIALIZE_ONLY`: endpoint unset, credential reference unset, network egress disabled, external listener disabled, retries disabled.

A future implementation must remain asynchronous from Gateway collection. Remote timeout, backpressure, relay outage, or delivery failure must not stop or delay Adapter, Consumer, OpenAPI, local monitoring, storage, or retention.

## Audit boundary

A future transport audit may record only UTC attempt time, policy verdict, payload byte count, payload SHA256, and transport result/reason code. Payload bodies, secrets, credentials, account identifiers, local paths, and raw market data must never be logged.

## Fail-closed rules

The transport remains disabled if policy validation fails, the source differs from the approved snapshot, a forbidden data class is detected, authentication/encryption is absent for a real transport, endpoint is missing/unapproved, operator approval is absent, execution/order invariants fail, or any inbound command/control path exists.

Failure means remote delivery is skipped. Local Gateway operation continues unchanged.

## Enablement gate

This design does not authorize enablement. Before a first real network PoC: explicit operator approval, selected endpoint/transport review, threat review, independent authentication design, encryption validation, allowlist/negative tests, timeout/backpressure isolation test, audit-redaction test, disable/rollback test, proof of no remote command path, and proof that Gateway remains localhost-only are all required.

Until then, external transport remains OFF.
