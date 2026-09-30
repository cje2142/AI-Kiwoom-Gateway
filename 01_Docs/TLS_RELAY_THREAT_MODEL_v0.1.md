# TLS Relay Threat Model v0.1

Date: 2026-09-30
Status: PRE-NETWORK DESIGN READY / NETWORK DISABLED

## Scope

This threat model covers the preferred future `TLS_AUTHENTICATED_RELAY` path only. It does not enable a relay, endpoint, credential, DNS record, firewall rule, tunnel, listener, or network egress.

Trust boundary: local Gateway PC -> outbound TLS publisher -> relay service -> read-only mobile client. The mobile client has no route back to Gateway control surfaces.

## Protected assets

Protected assets are broker credentials, account identifiers, raw market payloads, local paths/device identity, execution/order capability, Gateway availability, remote-safe snapshot integrity, and operational audit integrity.

## Primary threats and required controls

### T1. Payload expansion or sensitive export

Risk: a transport implementation accidentally sends fields outside the remote-safe contract.
Control: strict allowlist source, schema/version check, forbidden-field negative tests, payload hash before publish. Raw market and account data remain forbidden.

### T2. Credential crossover

Risk: Kiwoom APP KEY/SECRET/token/certificate material is reused for relay authentication.
Control: independent relay credential namespace and storage. Broker credential reuse is prohibited.

### T3. Endpoint substitution / exfiltration

Risk: publisher is redirected to an unapproved host.
Control: exact HTTPS hostname allowlist; no wildcard host; endpoint ownership review; redirects disabled for publish.

### T4. TLS interception or hostname mismatch

Risk: traffic is encrypted to the wrong peer or certificate validation is bypassed.
Control: TLS certificate chain and hostname verification mandatory; verification bypass/proxy downgrade prohibited for production PoC.

### T5. Replay / duplicate publish

Risk: old status is replayed or retries create misleading duplicate updates.
Control: generated_at_utc + payload SHA256 + bounded freshness window; relay latest-state semantics; idempotent duplicate handling.

### T6. Retry storm / Gateway coupling

Risk: relay outage creates blocking, CPU/network pressure or affects collection.
Control: short publish timeout, bounded retries, backoff, small queue, drop remote delivery when budget is exhausted. Local Gateway continues unchanged.

### T7. Relay retention leakage

Risk: operational data accumulates indefinitely.
Control: latest-object or tightly bounded history; explicit TTL; no raw market payload persistence; deletion/expiry is relay-side only and never controls local retention.

### T8. Audit leakage

Risk: logs contain payload body, secrets, local paths or identifiers.
Control: audit records only timestamp, verdict, byte count, SHA256 and reason/result codes. Payload body logging is prohibited.

### T9. Mobile privilege escalation

Risk: mobile monitoring becomes a command channel.
Control: mobile authorization is read-only. No start/stop/login/recovery/config/retention/execution/order endpoints exist.

### T10. Relay compromise or unavailable service

Risk: relay is breached or offline.
Control: relay contains only sanitized monitoring state; credential revocation and endpoint disable procedure required; local Gateway never depends on relay availability.

## Pre-network invariants

Before any real network call, endpoint and credential references remain unset, network egress stays disabled, Gateway/Consumer stay localhost-only, external/local remote listeners remain disabled, execution/orders remain disabled, and operator approval is required.

## Real-network PoC approval criteria

A future change may request real networking only after exact endpoint ownership, relay provider/hosting model, auth material lifecycle, TLS validation, TTL, timeout/retry budget, mobile read-only policy, audit redaction, simulated outage isolation and rollback/revocation procedures are concretely specified and tested.

Until then, PRE_NETWORK gate may PASS while transport itself remains OFF.
