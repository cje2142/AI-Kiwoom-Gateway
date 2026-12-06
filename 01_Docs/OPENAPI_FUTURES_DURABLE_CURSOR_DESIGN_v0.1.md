# OpenAPI Futures Durable Cursor and Storage Host Injection Design v0.1

## Status

Draft design attached to the OpenAPI Futures polling implementation stack. This document is not operational authorization.

## Existing evidence and baseline

- PR #203/#204 integrated baseline: `39e67b556d80b1dcd748734cfd041b8980641e00`; owner Windows/Python 3.12 validation: 532 passed.
- PR #206 Polling Runner exact HEAD: `6535ed468e8b70459e7128ccc5ca98a09004e6d6`; owner Windows/Python 3.12 validation: 539 passed, 1 warning; compileall, diff-check, exact HEAD and clean worktree passed.
- PR #206 initially introduced a temporary `CursorCheckpointStore.load/save` protocol. The durable implementation replaces that path with Runtime resolution and Writer transaction coupling.
- Storage Runtime owns the sole `SQLiteStore` connection, StoreSequenceAllocator, realtime backend and central StorageWriter.
- Storage Host owns already-constructed RunnerBinding tasks and binding close callbacks. It does not construct the Provider graph, transports, token issuers or processes.
- Adapter process/login/registration remains operator-owned. ConsumerRuntime remains separate.

## Cursor identity

The persisted source cursor is an Adapter sequence, not the gateway-global `store_sequence`. These sequence domains must never be substituted for one another.

Checkpoint identity is stable across Storage capture sessions and is keyed by:
- `source_identity`: exact identity of one Adapter process stream, composed as `<source_installation_id>/<stream_epoch_id>`. The installation UUID is explicitly operator-provisioned; the Adapter generates a fresh stream epoch UUID on every process start. The resulting identity is stable across Storage capture sessions only while that Adapter process remains alive.
- `collector_id`: stable logical OpenAPI Futures collector identity.

The Storage `session_id` is capture provenance only. It must not scope the durable checkpoint because a process restart may create a new capture session while resuming the same Adapter stream.

A change of source identity (including every Adapter process restart), Adapter buffer reset, sequence regression, overflow or missing checkpoint is a hard continuity break. The event batch identity and each event identity must match the Runtime-configured identity before any Raw write. No automatic reset, skip, or rebase is allowed. Rebase/bootstrap for the new epoch requires a separately specified operator action and audit evidence.

## Persistence invariant

A source cursor may advance if and only if its corresponding Raw capture is durably committed.

For each OpenAPI Futures event, the Writer must atomically:
1. insert the Raw capture and its gateway `store_sequence`;
2. compare-and-set the checkpoint from the expected previous Adapter sequence to the new Adapter sequence;
3. commit both records in one SQLite transaction;
4. only then return `StorageAck(status='PERSISTED')`.

If either operation fails, roll back both. A returned `PERSISTED` ACK is therefore evidence that Raw and its matching source checkpoint are committed in the same transaction.

This transaction must execute through the Runtime-owned `SQLiteStore` connection and central Writer worker. No second SQLite connection, ad-hoc file checkpoint, direct Collector DB access, or Host-owned database repository is permitted.

Realtime Segment persistence is not used by this OpenAPI futures transaction path. The OpenAPI builder produces a structured Raw capture stored in `raw_capture`; this transaction must remain isolated from the 0B/0D file Segment path.

## Storage schema contract

- `schema_v0.1.sql` remains immutable and describes only Storage schema v0.1.
- `schema_v0.2.sql` is the fresh-database schema for the durable source cursor and records version `0.2`.
- Runtime requires `StorageIngestionConfig.schema_version` to match the selected schema file and any version already recorded in the DB.
- Runtime never upgrades a v0.1 database in place. A version mismatch, unversioned non-empty DB, or missing cursor fails closed. An explicit offline migration needs its own reviewed procedure and backup/rollback evidence.
- First source registration is not auto-created on Runtime start. An operator-reviewed bootstrap must explicitly insert the first `(source_identity, collector_id, initial_sequence)` row in a controlled procedure.

Add a dedicated table (name reserved for implementation: `source_cursor_checkpoint`) with:
- `source_identity TEXT NOT NULL`
- `collector_id TEXT NOT NULL`
- `last_adapter_sequence INTEGER NOT NULL CHECK(last_adapter_sequence >= 0)`
- `updated_at TEXT NOT NULL`
- composite primary key `(source_identity, collector_id)`

No foreign key to `capture_session`: checkpoint lifetime spans capture sessions. Do not store access tokens, credentials, raw payloads or host secrets in this table.

Schema compatibility must be explicit. Because schema v0.1 is already recorded, implementation must not silently mutate a database claiming a different unsupported schema version. The migration/upgrade policy must be addressed before using this table with an existing production database.

## Storage API and Writer boundary

- `SQLiteStore` owns the transactional implementation.
- `StorageWriter` remains the only write worker. Extend its request envelope with optional OpenAPI source cursor metadata; ordinary REST/Realtime writes remain unchanged.
- The OpenAPI Collector passes the Adapter sequence with the corresponding Raw capture through an explicit submit call contract. It must not call the checkpoint repository itself.
- The Writer delegates the OpenAPI event to a SQLiteStore transactional method; the method inserts Raw and compare-and-sets the checkpoint in one transaction.
- A stale expected cursor, duplicate event, non-monotonic sequence or source identity mismatch returns a non-PERSISTED acknowledgement or raises a classified fail-closed StorageError. It never advances the cursor.
- Runtime constructs the checkpoint-store facade from its existing Store and injects the facade/configured source identity into the already-constructed OpenAPI runner/provider composition before Host starts bindings.
- Host remains ignorant of SQLite, table names and checkpoint SQL. It continues to own only runner task and close callback lifecycle.

## Restart behavior

At composition/startup, Runtime reads the checkpoint for the exact configured current-process source identity and collector id. A new Adapter process produces a new identity and therefore a different checkpoint key. The Collector's starting Adapter cursor must be initialized from that durable value before the Host starts the Runner. A missing checkpoint is not equivalent to zero except for a separately approved first-bootstrap mode; no bootstrap mode is enabled in v0.1.

The Runner receives an already-resolved Collector from Runtime before Host starts it. It verifies that a source identity exists and that the Collector's cursor is internally consistent before the first poll. It performs no checkpoint read or post-ACK save. Each cursor advance is committed atomically with its corresponding Raw record by StorageWriter. If a source stream identity or checkpoint is inconsistent, startup fails before any Adapter polling.

## Required tests

1. Store transaction commits Raw + source cursor together.
2. Injected failure between Raw insertion and checkpoint compare-and-set rolls both back.
3. Checkpoint write failure never returns PERSISTED.
4. Crash/reopen with a new capture session resumes from the prior source cursor.
5. Source identity + collector id partition checkpoints; separate sources do not share cursors.
6. Compare-and-set rejects stale, duplicate, backward and skipped sequence updates.
7. Missing checkpoint fails closed; first bootstrap is not silently inferred.
8. Runtime constructs/injects the repository using the exact Runtime-owned Store connection.
9. Host has no Store/SQLite/checkpoint SQL dependency; shutdown order remains scheduler drain, Runner cancellation/await, binding close, in-flight operation drain, Runtime stop.
10. Existing REST, 0B/0D Realtime Segment, StoreSequenceAllocator and complete repository suite regressions.

## Explicit non-goals

- No Adapter or Consumer process start/stop.
- No login, subscription registration, real network calls or provider polling in tests.
- No credentials, OAuth, tokens, KMS/HSM or signing key material.
- No Ops configuration or activation.
- No REST or 0B/0D provider composition.
- No change to `main`, no merge, no Actions run, no Ready transition.
- No production schema migration or production database access in this work.

## Implementation status

The implementation path is present on the isolated feature branch: Storage v0.2 schema, exact version/source-identity checks, same-Store checkpoint resolution before capture-session creation, Collector injection, and Raw+cursor transaction through StorageWriter. The Runner performs no checkpoint CRUD. Operational readiness remains blocked on owner Windows exact-HEAD tests, migration review, explicit bootstrap evidence and provider source identity verification.

The durable store is not operationally usable until transaction/restart tests pass on an exact Windows HEAD and the separate Lifecycle Identity Gate / provider evidence requirements are satisfied.


## 2026-12-06 amendment — Adapter process epoch identity

The Adapter now exposes three separate fields in `GET /status`:
- `SourceInstallationId`: operator-provisioned non-empty UUID supplied with `--source-installation-id`; it identifies one managed Adapter installation and must be retained by the operator outside the repository.
- `StreamEpochId`: a new random UUID generated once by each Adapter process start.
- `SourceIdentity`: `SourceInstallationId/StreamEpochId`, the exact value used as `openapi_source_identity` for that process epoch.

`GET /futures/realtime/events` returns the same `source_identity` in its envelope, and every event carries the same `SourceIdentity`. Core validates the envelope and each event; Collector compares the batch identity with the Runtime-injected source identity before submitting any Raw capture. Raw payload, request context and metadata retain the identity.

**Restart rule:** do not keep the previous process epoch's `openapi_source_identity` after restarting the Adapter. The new epoch must be reviewed and a new checkpoint key must be initialized only through the controlled Gate B procedure. This implementation never bootstraps, resets, or rebases a checkpoint automatically. The existing 4096-event Adapter buffer remains process-local; it has not become durable.

This is a fail-closed identity/epoch contract, not proof that a particular OCX binary is authentic or that a local installation UUID is correctly attributed. Those installation/provider evidence items remain part of Gate C.
