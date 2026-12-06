# Dedicated Storage Host Ops Entry Point Boundary v0.1

작성일: 2026-12-06 KST
Status: Draft / non-operational boundary

## Decision

Add dedicated Storage Host command names without modifying the existing Gateway launcher:

- `10_Ops/scripts/start_storage_ingestion_host.ps1`
- `10_Ops/scripts/stop_storage_ingestion_host.ps1`

These commands remain intentionally **not process launchers**. The Windows ProcessBackend and Owner Record adapters are implemented behind inert Python contracts, but the production Composition Root and activation evidence are still absent. Start continues to refuse outside `-DescribeOnly`; Stop does not scan or terminate processes.

## Why this is bounded

Reused source contracts:

- PR #209: disabled Storage config, static Preflight and config-only Status.
- PR #215: inert `StorageHostApplication` wrapper around an already-created Runtime and Host.
- PR #208 / #212 / #213: production Ops composition root is a future, separately reviewed concern.
- PR #215: exclusive DB factory still cannot produce/open SQLite safely on the current supported boundary.

No production composition-root function, approved storage root, process owner, or activation authorization is established by the reused artifacts. Therefore creating a real Start/Stop process launcher now would either invent an unimplemented composition contract or bypass the existing exclusive-DB safety boundary.

## Start contract

- Read only `storage_ingestion_host_v0.1.json`.
- Require all safety flags to remain false and `mode=SYNTHETIC_ONLY`.
- Default invocation fails closed with an explicit message.
- `-DescribeOnly` emits the intended command identity and reports `host_started=false`.
- Does not import Python, instantiate Runtime/Host, create directories/DB, read WAL/SHM, launch Adapter/Consumer/Provider, access network, or invoke existing Gateway scripts.

## Stop contract

- Does not scan processes, query ports, read PID files, or terminate anything.
- Reports `NO_OWNED_HOST_PROCESS` and `host_stopped=false`.
- Never changes Adapter or Consumer lifecycle.

## Explicit non-goals

- No wiring into `start_gateway.ps1`, `stop_gateway.ps1`, or `status_gateway.ps1`.
- No DB creation/open, migration, checkpoint bootstrap, credentials, OCX login, subscription, polling, network, orders or execution.
- No claim of Storage Host runtime readiness or Gateway v0.1 operational completion.
- No GitHub Actions or automatic tests.

## Concrete adapter implementation checkpoint

- `windows_storage_host_adapters.py` adds an explicit Windows ProcessBackend based on `subprocess.Popen(shell=False)` and exact process identity from Win32 process handles (PID, creation time, executable path, configured argv/cwd fingerprint).
- `WindowsOwnerRecordStore` uses `CreateFileW(CREATE_NEW)` for atomic create-if-absent and preserves malformed/stale records for manual reconciliation. Removal is conditional on exact record equality and uses a persistent lock file plus tombstone rename.
- Adapter constructors are inert; non-Windows use fails closed. No Start/Stop script imports or invokes these adapters.
- The adapter still requires owner-run Windows verification. File ACL/owner directory provisioning and process-tree Job Object containment are not yet proven.

## Next gate

A true process Start/Stop entrypoint still requires an approved application Composition Root with the same-handle SQLite Store Factory capability, explicit environment/path release evidence, live Adapter installation/StreamEpoch identity and durable checkpoint bootstrap evidence, an independently approved activation record, and Windows Job Object containment. Until those exist, these scripts must remain fail-closed.
