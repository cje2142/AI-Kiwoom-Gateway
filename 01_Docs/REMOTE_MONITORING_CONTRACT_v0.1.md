# Remote Monitoring Contract v0.1

Date: 2026-09-30
Status: REMOTE-SAFE SNAPSHOT READY / EXTERNAL TRANSPORT NOT CONFIGURED

## Purpose

Provide a minimal operational status payload that is safe to relay later to a
mobile or remote monitoring client.

This contract intentionally does not expose a network listener.

Source:

- existing localhost-only Ops monitor
- read-only Gateway status
- runtime health counters
- storage/disk summary

Output:

- protected local Ops state snapshot only## Allowed fields

The remote-safe snapshot may include:

- overall state and reason codes
- Adapter/Consumer process state without PID
- OpenAPI connected/server type
- front future code/name
- realtime registration, last callback time, age and AdapterSequence
- process/endpoint/disconnect/safety signal booleans
- runtime_data total size/file count
- disk free bytes
- aggregate runtime failure counters
- operating-policy booleans

## Forbidden fields

The snapshot must not include:

- APP KEY / SECRET / tokens / certificate password
- credential-presence details
- account identifiers
- process IDs
- local filesystem paths
- machine/device identifiers
- raw market payloads
- order/execution capability## Transport boundary

v0.1 remote snapshot generation does not configure:

- public HTTP server
- LAN listener
- port forwarding
- tunnel
- cloud upload
- mobile push provider
- authentication service

The snapshot explicitly reports:

- remote_safe=true
- transport_configured=false
- external_listener_enabled=false

Any future transport requires a separate security review.

## Persistence

Current snapshot:

runtime_data/ops/state/remote_status_snapshot.json

The Ops state directory is protected by the retention policy.

No Git-tracked runtime status file is created.## Safety

The generator must remain:

- READ_ONLY
- ExecutionEnabled=false
- OrdersAuthorized=false
- automatic recovery disabled
- manual OpenAPI login preserved

Remote monitoring is observational only.

A remote client must never be treated as an authorization channel for broker
orders, login automation, recovery automation or retention deletion.
