# OpenAPI Futures Durable Cursor — Operational Gates v0.1

## Status and scope

This document defines the evidence and controlled procedures required before the durable OpenAPI Futures cursor may be used with an existing or production Storage database.

Current implementation reference:
- PR #207 implementation HEAD: `b80ea24c6340d07adff87ffcdf4cb891163f62d0`
- Schema v0.1 SHA: `81da0de5e727e8df61a6590558b6d837754018d5`
- Schema v0.2 SHA: `b3875222347ad71d43ffc62a5744a1719940655b`

This is a procedural contract, not evidence that an operator has executed the procedure. No production database, Adapter process, login, network call, credential, or production write is authorized by this document.

## Gate A — Existing Storage database migration

### Compatibility facts

- Schema v0.1 records `storage_schema_version=0.1`.
- Schema v0.2 records `storage_schema_version=0.2` and adds `source_cursor_checkpoint`.
- The v0.1 and v0.2 schema scripts are full schema declarations, not a migration script.
- Runtime checks the recorded schema version and fails on an unsupported mismatch. It does not implicitly upgrade v0.1 to v0.2.
- OpenAPI Futures Runtime requires schema v0.2 and a previously existing checkpoint. Missing checkpoint fails closed before capture-session creation and before polling.
- Therefore, never point a v0.1 database at the v0.2 full-schema file as an upgrade mechanism. Do not edit `schema_meta` by hand to make the version check pass.

### Preconditions (all required)

1. Identify the exact database path, owner, environment, and whether it is production. Record file size, timestamps, database identity, and current application commit/config identity without exposing secrets.
2. Obtain explicit operator approval and an agreed maintenance window. Stop all processes that can write to the database, including any Gateway/Storage writer. Do not merely stop the OpenAPI runner while another writer remains active.
3. Confirm no open transaction or active writer remains. Capture process and service evidence.
4. Create a consistent backup using SQLite's online backup mechanism or a quiesced filesystem copy after all writers have stopped. Preserve the original database and any associated WAL/SHM files as a recovery set; do not delete, truncate, or rename originals as an incidental cleanup.
5. Compute SHA-256 for the backup artifact and record the exact command/tool version, timestamp, source database identity, backup path, and operator.
6. Open the backup read-only and run `PRAGMA integrity_check;` and `PRAGMA foreign_key_check;`. Require integrity result exactly `ok`, and no foreign-key violations.
7. Read `schema_meta.storage_schema_version`, inventory all tables/indexes, and verify the DB is actually v0.1. Unknown, missing, mixed, or inconsistent metadata is a hard stop.

### Migration procedure — offline, staged, never in place first

1. Keep the original production database untouched and read-only as the rollback source.
2. Restore/copy the verified backup to a separate staging path. Verify the staged copy hash/identity against the recorded backup.
3. Use a separately reviewed migration script (not the complete `schema_v0.2.sql` file) that:
   - starts an explicit transaction;
   - verifies current `storage_schema_version='0.1'`;
   - verifies the expected v0.1 table/index inventory;
   - creates only the v0.2 additions, including `source_cursor_checkpoint` and its composite key/check constraints;
   - performs no data rewrite or deletion in existing capture/session/segment/replay/audit tables;
   - updates `schema_meta.storage_schema_version` to `0.2` only after all DDL and checks succeed;
   - rolls back fully on any error.
4. The migration script must be separately reviewed and tested against a disposable copy of the exact source schema before touching the staged backup. Its SHA-256 and review record must be retained.
5. After migration, validate on the staged copy:
   - `PRAGMA integrity_check;` returns `ok`;
   - `PRAGMA foreign_key_check;` returns no rows;
   - schema version is exactly `0.2`;
   - existing table/index inventory and row counts are unchanged except explicitly documented metadata differences;
   - `source_cursor_checkpoint` exists with columns `source_identity`, `collector_id`, `last_adapter_sequence`, `updated_at` and composite primary key `(source_identity, collector_id)`;
   - no checkpoint row has been invented by migration;
   - all existing application-specific invariants pass.
6. Run the application’s read-only schema/preflight validation against the staged copy. Do not start Adapter polling or submit Raw writes as part of the migration check.
7. Obtain separate operator approval before scheduling any production cutover. The production cutover itself is not covered by this PR or by synthetic tests.

### Rollback

- If any staging step fails, discard only the staging copy after preserving its logs and failure evidence. Restore again from the immutable verified backup.
- If a production cutover is later separately authorized and fails, stop all writers first, preserve the failed post-migration DB plus WAL/SHM and logs as evidence, then restore the verified pre-migration backup according to the approved recovery plan.
- Never downgrade by changing the schema version marker from 0.2 to 0.1. Never delete the checkpoint table to simulate rollback after writes have occurred.
- Record the restored database hash, integrity checks, application version, and operator sign-off.

### Required migration evidence

- Source DB identity/environment and original schema version.
- Maintenance-window approval and writer-stop evidence.
- Backup path, method, timestamp, SHA-256, and read-only integrity results.
- Migration script path/SHA-256/reviewers and disposable-copy test evidence.
- Staging before/after table inventories and row counts.
- Post-migration integrity and foreign-key checks.
- Explicit decision: `PASS_STAGING_ONLY`, `APPROVED_FOR_CUTOVER`, or `BLOCKED`.
- Separate production cutover approval and rollback owner if cutover is ever proposed.

Until all required staging evidence exists, Gate A is BLOCKED. This document does not provide a pre-approved migration script; it defines the safety requirements that such a script must meet.

## Gate B — Explicit source cursor bootstrap

### Implementation contract

The checkpoint key is `(source_identity, collector_id)`, independent of `session_id`. For the OpenAPI Futures Collector, the current logical default collector ID is `kiwoom-openapi-windows-futures`; an operator must confirm that this is the intended stable logical collector identity before first registration.

The checkpoint value is the last Adapter sequence that is already durably represented by Raw capture. It is not:
- the Gateway `store_sequence`;
- the next sequence to poll;
- a sequence guessed from the current Adapter buffer;
- an arbitrary zero chosen because the table is empty.

The Runtime requires the checkpoint row to exist. The explicit bootstrap helper does not auto-run during Runtime startup and is idempotent only for an exact same initial value. A conflicting initial value is rejected and does not overwrite existing state.

### Required bootstrap ceremony

1. Confirm the actual Adapter source installation and source stream identity with the operator responsible for the Adapter instance. Record the identity derivation method and evidence; do not use an ephemeral process ID, session ID, hostname alone, or an undocumented constant as a substitute.
2. Confirm whether the Adapter sequence is persistent across Adapter restart/reinstall and whether its buffer can reset. Obtain source/provider contract evidence or an approved operational runbook. If continuity cannot be demonstrated, do not resume a durable cursor automatically.
3. Confirm the Raw capture coverage corresponding to the proposed initial Adapter sequence. The chosen initial sequence must represent the last already-persisted Adapter event for that source and collector, with auditable evidence. Do not skip an unpersisted event or duplicate an already persisted event.
4. Confirm source identity and collector ID are unique and stable for the intended stream; check that no conflicting checkpoint row exists.
5. Produce an approval record containing:
   - environment/database identity;
   - `source_identity`;
   - `collector_id`;
   - proposed `initial_sequence`;
   - evidence that all Adapter events up to that sequence are already persisted or that the stream is explicitly being initialized at its verified origin;
   - source reset/restart semantics;
   - operator, reviewer, timestamp, and approval reference.
6. Execute the one-time bootstrap only under the approved, quiesced procedure against the intended database. Capture the exact command/script SHA-256 and its output. Do not expose credentials or payload data in the evidence.
7. Re-read the checkpoint and verify the exact identity/value. Verify a second invocation with the exact same value is an idempotent no-op in a disposable copy; do not test a conflicting value against production state.
8. Do not poll the Adapter or start the Runner until Gates A, B and C are independently green.

### Hard stops

- Unknown source identity or unverified Adapter stream continuity.
- Unknown initial sequence or incomplete Raw coverage evidence.
- Existing checkpoint value conflict.
- Source identity/collector ID ambiguity or collision.
- Any need to silently reset, skip, rebase, or move the cursor forward.

No bootstrap values are specified in this document. The actual Adapter identity and initial sequence have not been supplied or verified here; Gate B remains BLOCKED.

## Gate C — Provider source identity verification

The current code accepts an explicit `StorageIngestionConfig.openapi_source_identity` and resolves it into the Collector before polling. The synthetic test proves injection and resume behavior for a supplied identity; it does not prove that an actual Windows Adapter instance is the same source.

Before Gate C can pass, provide all of the following, collected through a read-only inspection or operator-attested source procedure:

1. Adapter product/build/version and installation identity; do not include secrets, access tokens, account credentials, or private keys.
2. A stable source identity specification, including its components, normalization, persistence across process restart, and behavior after reinstall, reconfiguration, or buffer reset.
3. A source identity value computed for the actual target Adapter installation and the exact config location from which the Gateway will receive it.
4. Evidence that the Adapter event stream sequence used by `events_after` belongs to that same identity and has the continuity properties required for durable resume.
5. A consistency check showing the runtime configured identity, collector identity and checkpoint key exactly match the operator-approved bootstrap record.
6. Reviewer approval that the identity is stable and non-secret. If the value can rotate or be reused by another installation, reject it or define a separately reviewed identity lifecycle.

The Gateway must not infer the identity from `session_id`, process ID, machine name, or transient connection details. Do not invent a value to make startup pass.

No actual Adapter installation evidence has been inspected in this repository-only task. Gate C remains BLOCKED pending owner-provided read-only Adapter evidence and review.

## Readiness decision

| Gate | Current repository evidence | External evidence still required | Status |
|---|---|---|---|
| A — Migration | v0.1 immutable; v0.2 adds checkpoint table; Runtime version mismatch fails closed | Real DB identity, backup/hash/integrity, reviewed offline migration, staging validation, rollback sign-off | BLOCKED |
| B — Bootstrap | Explicit helper exists; startup refuses missing checkpoint; conflicting value rejected | Approved source/collector identity, verified last persisted Adapter sequence, one-time bootstrap record/command result | BLOCKED |
| C — Source identity | Config and Collector injection path exist; runner validates identity before polling | Actual Adapter build/install identity, stable identity derivation and continuity evidence, matching configuration and reviewer approval | BLOCKED |

All code-level protections currently validated on exact HEAD `b80ea24c6340d07adff87ffcdf4cb891163f62d0` remain unchanged. The repository test suite result (549 passed, one warning) is synthetic/offline evidence; it must not be represented as migration, bootstrap, provider identity, or production-readiness evidence.

## Non-actions

- No production DB has been opened, modified, migrated, bootstrapped, or written.
- No Adapter or Consumer process has been started; no provider login, registration, polling or network call has been made.
- No credentials, OAuth tokens, secret material, or real orders have been used.
- No `main` change, PR merge, Actions run, Ready transition, PR #206 change, or production Ops activation is included.
