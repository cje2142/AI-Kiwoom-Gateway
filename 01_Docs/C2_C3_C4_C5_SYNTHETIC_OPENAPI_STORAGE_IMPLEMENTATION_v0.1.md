# C2–C5 Synthetic OpenAPI Storage Composition Implementation v0.1

작성일: 2026-12-06 (KST)
기반:
- PR #207 durable Store / Writer: `b80ea24c6340d07adff87ffcdf4cb891163f62d0`
- PR #208 entrypoint/config contract: `fa9aab59449ae64bd46bfe419fbef0eee825db99`
- Collector/Runner inventory: `docs/collector-composition-inventory-20261203`, `ce1e3748ca7f9d75c834221b1b00dd61e917b10d`
- Storage Host lifecycle implementation: `fix/storage-host-drain-accepted-work-20261203`, PR #180 HEAD `e3ae060cb59f2fdd2b5d2c967387a28f0f4fe62b`

## 1. Scope and outcome

This branch implements a **synthetic-only** OpenAPI Futures application composition and the non-activating Ops preflight/status surfaces needed to test the boundaries.

It does not implement production launcher integration, select an existing DB, migrate a DB, bootstrap a live Adapter checkpoint, start an Adapter/Consumer, perform login/network polling, or authorize production use.

| Stage | Implemented in this branch | Acceptance boundary |
|---|---|---|
| C2 — Application Composition Factory | `runtime/synthetic_openapi_application.py` composes the real PR #207 Runtime / Host / OpenAPI Runner with a caller-supplied fake Adapter client and temp-only Storage paths | Integration test proves no DB/network action during composition, Runtime injects its single Writer before polling, and Raw + cursor persistence succeeds |
| C3 — Lifecycle / Consumer isolation | Factory registers only its own OpenAPI RunnerBinding; Host remains responsible for Runner / Writer lifecycle; no Consumer module or bridge is imported or registered | Integration test proves Runner binding/client closes while Runtime remains RUNNING, then Runtime drains/finalizes; Consumer bridge ownership remains unchanged |
| C4 — disabled Ops config / preflight / status | Adds schema/source/collector fields to disabled Storage Host config, plus configuration-only preflight and status scripts | Static tests assert all activation flags remain false and existing Gateway launcher is not wired |
| C5 — Windows synthetic validation | Adds exact-HEAD PowerShell validation entry point | Must be run by the owner on Windows; no Windows result is claimed in this commit |

## 2. C2 factory contract

New module:
`04_Core/src/ai_kiwoom_gateway/runtime/synthetic_openapi_application.py`

Public entry point:
`compose_synthetic_openapi_storage_application(...)`

The factory:
- accepts only an already-constructed Adapter-like client dependency; tests supply an in-memory Fake Adapter;
- rejects the concrete `OpenApiWindowsClient` implementation used for localhost HTTP;
- requires an absolute, existing root under the OS temporary directory and outside the repository;
- never creates directories or opens SQLite / network connections during composition;
- constructs `OpenApiFuturesCollector`, `OpenApiFuturesPollingRunner`, `StorageIngestionRuntime`, and `StorageIngestionHost`;
- pins the synthetic-only identity `synthetic-adapter-source`, logical collector ID `kiwoom-openapi-windows-futures`, schema path `04_Core/storage/schema_v0.2.sql` and schema version `0.2`;
- injects a fail-fast submitter until Runtime starts and replaces it with the single central Writer submit method;
- binds the Runner task and fake client close callback to Host ownership;
- does not create Consumer bridges, REST TokenManagers, OAuth issuers, WebSocket transports, or Ops processes.

The caller/test must explicitly create and seed the initial checkpoint in the disposable synthetic DB. Runtime remains fail-closed when the checkpoint is missing. This synthetic test setup is not a production bootstrap procedure.

## 3. C3 ownership and ordering

The composition reuses existing Host semantics rather than creating a second lifecycle:
1. Host starts Runtime.
2. Runtime validates schema version and loads the existing `(source_identity, collector_id)` checkpoint before capture-session creation.
3. Runtime starts the sole Writer and injects its submit callback into the Collector.
4. Host starts the registered OpenAPI Runner only after Runtime reaches RUNNING.
5. On Host stop, normal intake is closed, Runner tasks are cancelled/awaited, RunnerBinding close callbacks run, accepted work is drained, then Runtime stops Writer, finalizes session and closes Store.

Consumer Stock/Futures bridges remain owned by the existing Consumer API application. The new factory neither imports Consumer bridge implementations nor starts/stops them. Do not attach Consumer bridge tasks to this Host.

Existing PR #180 Host tests continue to cover accepted REST drain, close order, failure rollback, and readiness failure. The new integration test adds OpenAPI-specific Fake Adapter → Runner → Collector → Runtime Writer → SQLite checkpoint behavior.

## 4. C4 Ops contract

Config:
`10_Ops/config/storage_ingestion_host_v0.1.json`

Required non-activation values:
- `enabled=false`
- `activation_authorized=false`
- `mode=SYNTHETIC_ONLY`
- `production_path_allowed=false`
- `network_start_allowed=false`
- `oauth_allowed=false`
- `live_subscription_allowed=false`
- `execution_enabled=false`
- `orders_authorized=false`
- `openapi_source_identity=null`

The design-only Storage DB placeholder is `runtime_data/storage_ingestion/storage_raw.sqlite3`; it is not an existing database and this branch does not create it or use it. The schema path and version are explicitly `04_Core/storage/schema_v0.2.sql` and `0.2`.

Scripts:
- `10_Ops/scripts/preflight_storage_ingestion_host.ps1`: reads config, validates disabled flags and repository-relative path boundaries/reparse points, verifies schema version plus pinned Git blob SHA and SHA-256, inspects storage-volume free space, reads ACL metadata from the nearest existing parent directory, and checks DB path existence using metadata only. ACL rule metadata does not prove effective write access; that remains NOT_PROVEN. It does not open a DB, touch WAL/SHM, create directories, migrate/bootstrap, or start a process.
- `10_Ops/scripts/status_storage_ingestion_host.ps1`: reports configuration-only state (`DISABLED`, Host `NOT_WIRED`, readiness `NOT_ESTABLISHED`). It does not query PIDs, ports, DBs, Adapter or Consumer.
- Neither script is called by `start_gateway.ps1`, `stop_gateway.ps1`, or `status_gateway.ps1`. Those existing launchers remain unchanged.

A preflight result is not operational readiness. A missing source identity/checkpoint, DB ownership, ACL/space evidence, migration, and bootstrap continue to block any production path.

## 5. C5 exact Windows validation

Owner-run command entry point:
`10_Ops/scripts/validate_synthetic_storage_host.ps1`

It requires:
- exact feature branch `feat/synthetic-openapi-storage-composition-c2-c5-20261206`;
- caller-supplied expected HEAD SHA;
- Python 3.12;
- compileall of `04_Core/src/ai_kiwoom_gateway`;
- pytest for Synthetic Application, Storage Host, Runtime, Durable Cursor atomic tests and Runner tests;
- C4 disabled config preflight/status report checks;
- `git diff --check` from the PR #207 implementation baseline;
- clean worktree.

The script has no GitHub Actions invocation and no Adapter/Consumer command. The pytest suite uses `tmp_path` and fake transports/clients only.

**C5 status at authoring:** PowerShell script and tests are committed, but not executed on the user's Windows machine. Exact-HEAD Windows acceptance is therefore PENDING until the owner returns the output. Do not record C5 as PASS before that evidence arrives.

## 6. Remaining work after C2–C5

- Review and owner-run Windows exact-HEAD validation.
- Resolve any failures only on this dedicated branch, preserving the fake-only boundary.
- Keep this PR Draft/Open/Unmerged until exact-HEAD review is complete.
- C2–C5 passing does not satisfy Gate A migration, Gate B explicit live bootstrap, Gate C actual Adapter source identity, or G1/G2 operational evidence/approval.
- Only after those separate gates can a separately approved Ops integration design be considered. No existing Launcher is changed here.

## 7. Explicit non-actions

- No `main` edit, merge, PR Ready transition or GitHub Actions run.
- No PR #206 or #207 implementation changes.
- No existing Gateway Launcher, Adapter or Consumer changes.
- No process start/stop, login, subscription, network call, REST/OAuth credential or real provider polling.
- No existing or production DB open/read/write, backup, migration, schema marker edit, cursor bootstrap or checkpoint rebase.
- No real orders or execution path.
