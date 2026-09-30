# Ops Mobile Transport Selection — 2026-09-30

Status: DESIGN SELECTION VALIDATED / TRANSPORT DISABLED / PASS

Decision:

- preferred candidate: `TLS_AUTHENTICATED_RELAY`
- fallback candidate: `TAILSCALE_PRIVATE`
- transport enabled: false
- network egress allowed: false
- local remote listener allowed: false
- inbound control channel allowed: false

Reason: the relay candidate best preserves the existing outbound-only, localhost-only and no-inbound-control boundary for the first future real-network PoC.

Validation evidence:

- `validate_mobile_transport_selection.ps1` -> PASS
- targeted selection tests -> 5 PASS
- full `08_Tests` regression -> 305 PASS
- network attempted -> false
- listener created -> false
- credential loaded -> false
- payload transmitted -> false

This validation selects a design candidate only. It does not authorize relay provisioning, endpoint configuration, credentials, firewall changes, tunnels or any external transport.

Next gate: relay threat model + endpoint/auth/TLS/TTL/failure-isolation/rollback design, still with real networking disabled.
