# Gate A Existing Database Attachment — Remaining Blockers (2026-12-06)

Status: **BLOCKED — design/evidence inventory only**
Base: PR #216 exact HEAD `1941aded4023cdfee81cc414ded1ebd165739c18`
Scope: GitHub source review only. No existing or operational database, WAL/SHM, credentials, backup, provider or runtime process was accessed.

## 1. Current decision

Gate A is the separately controlled path for attaching to an **existing** SQLite database. It is not satisfied by the new-database Gate N work.

PR #223 owner-run Windows result proves a narrower statement: on the tested Windows 11 / Python 3.12.10 / APSW 3.54.1.0 / SQLite 3.54.1 combination, the SQLite-owned main-database HANDLE of one explicitly injected APSW connection had the same volume serial and 128-bit file ID as the CREATE_NEW reservation HANDLE for a disposable, newly created synthetic database. The same adapter object was used by the actual SQLiteStore and StoreSequenceAllocator test. This evidence is limited to that synthetic file and that tested combination.

It does **not** establish authorization, backup integrity, schema/migration compatibility, existing-file identity, WAL/SHM behavior, or runtime composition for any existing database.

The current `open_approved_existing_database(*_args, **_kwargs)` entry point in PR #215 intentionally raises `StorageError` stating that a separately reviewed Gate A implementation is required. Existing DB attachment remains fail-closed.

## 2. A1–A10 evidence inventory

| Gate | Required evidence from PR #216 contract | Current evidence / gap | Status |
|---|---|---|---|
| A1 | Independent authorization record: environment, canonical DB path, approved volume/file identity, owner, purpose, source/collector identity, schema version, authorization ID | PR #215 defines an `ApprovedNewDatabaseTarget` for new-file creation only. It explicitly says it is structurally constructible and not an unforgeable security token. No existing-DB-specific approval packet or identity record is present in the reviewed PRs. | **BLOCKED** |
| A2 | Metadata-only preflight: canonical path, no forbidden alias, no reparse component, approved volume; existing DB classified `EXISTS_REQUIRES_GATE_A`, never READY | PR #215 has a read-only Windows path inspector and new-target path checks. This is not a complete reviewed existing-target preflight contract and is not wired as an existing DB attach gate. | **PARTIAL / NOT ACCEPTED FOR A** |
| A3 | Backup with independently verified identity, timestamp, size, cryptographic digest; restore procedure documented and tested on disposable copy | No Gate A backup artifact manifest, verified digest, or disposable-copy restore evidence is identified in PR #215–#223 records reviewed here. Operational backup acquisition is outside this work. | **BLOCKED** |
| A4 | Schema v0.1/v0.2 compatibility inspection on a separately opened read-only disposable copy or approved read-only SQLite URI; no in-place mutation during inspection | PR #222 / #223 test fresh synthetic schema v0.2 initialization. That is not inspection of an existing DB copy and does not establish v0.1/v0.2 compatibility for the existing target. | **BLOCKED** |
| A5 | Separate reviewed migration transaction, backup and rollback plan; v0.2 is a full fresh schema, not implicit v0.1 migration | No migration implementation or tested migration/rollback evidence is provided by the reviewed PRs. Fresh schema creation is not migration proof. | **BLOCKED** |
| A6 | Actual SQLite main-db HANDLE of the existing DB compared with independently approved existing-file identity using supported handle bridge | PR #223 proves HANDLE identity only for a fresh CREATE_NEW synthetic target. No existing DB was opened, nor was any approved existing-file identity supplied. | **BLOCKED for existing DB** |
| A7 | WAL/SHM sidecar identity, journal mode and locking behavior reviewed on a disposable copy; no operational WAL/SHM probing | PR #223 explicitly excludes WAL identity. No disposable-copy sidecar/journal/locking evidence identified. | **BLOCKED** |
| A8 | Path/identity/schema mismatch closes immediately and fails; no alternate path, fallback DB, automatic migration or bootstrap | PR #215 existing-target path is fail-closed by default and the attach function always rejects. The complete existing-DB mismatch matrix has not been implemented/owner-validated. | **PARTIAL: fail-closed stub only** |
| A9 | Runtime receives exactly one Store connection; allocator, Writer and DB-backed components share exact connection object | PR #222/223 prove Store + Allocator object identity in an isolated test. They do not prove Writer and Runtime composition or existing DB injection. PR #215 Host wrapper remains inert and does not wire the factory. | **PARTIAL: Store + Allocator synthetic only** |
| A10 | Exact-HEAD Windows tests against disposable copies; owner evidence; live DB still requires further explicit authorization | PR #223 exact-HEAD Windows test passed for a synthetic new DB. No Gate A disposable-existing-copy Windows suite exists in the reviewed PR record. | **PARTIAL: synthetic-new DB only** |

## 3. Concrete remaining blockers

The current Gate A blockers are therefore:

1. **Authorization and identity packet (A1):** no independently approved existing DB target identity and purpose record.
2. **Backup/restore assurance (A3):** no independently verified backup manifest/digest and no successful restore rehearsal against a disposable copy.
3. **Read-only existing-copy inspection (A4):** no schema/version inventory for a disposable copy of the existing database.
4. **Migration decision (A5):** no reviewed migration transaction, rollback and recovery plan for a v0.1 → v0.2 case, if such migration is required.
5. **Existing-file HANDLE binding (A6):** synthetic new-file HANDLE proof exists, but no test binds an existing DB open to an independently approved file identity.
6. **Sidecar/journal review (A7):** no disposable-copy WAL/SHM identity, journal mode, locking or checkpoint-behavior evidence.
7. **Fail-closed attach contract (A8):** currently only a rejection stub; the complete validation and mismatch test matrix is not implemented.
8. **Full connection ownership (A9):** Store + Allocator share one synthetic APSW adapter, but Writer/Runtime/other DB consumers are not yet proven to share that exact owner.
9. **Existing-copy Windows validation (A10):** no exact-HEAD Windows test report for the Gate A existing-copy path.

A2 is partially addressed by the existing metadata inspector/new-target boundary, but it is not enough to accept an existing target.

## 4. Minimum safe sequence — documentation/research before code

Keep this work bounded and sequential:

1. **No operational DB access.** Do not open, hash, copy, back up, migrate, or probe the current operational/Legacy DB or its WAL/SHM.
2. Obtain an existing DB target authorization record only through the project owner’s separately approved evidence process. Do not infer a path, volume identity, schema version, source identity or authorization ID.
3. Reuse an already-authorized backup if one exists; verify its manifest and digest, then restore only into a newly created disposable location. If no approved backup is available, stop A3 as NOT PROVEN; do not create a backup from the live DB in this phase.
4. Inspect the restored disposable copy read-only. Record schema version, tables/indexes/triggers, required invariants and journal metadata. Do not mutate the restored evidence copy.
5. Decide whether attach is read-only only or whether a schema migration is required. If migration is required, design and test it on a second disposable copy with an explicit backup/rollback plan. Never treat fresh v0.2 schema initialization as a migration test.
6. Extend the documented APSW SQLite-owned HANDLE bridge to an existing disposable DB opened under an independently supplied expected file identity. The bridge must reject file identity mismatch, unsupported FileId API, path alias/reparse component and stale/invalid handles.
7. Add a focused A8 mismatch/cleanup test matrix and A9 composition proof. The Runtime, allocator, Writer and other database-backed components must be shown to use one exact connection owner; no second path-opened connection or fallback.
8. Run exact-HEAD Windows owner validation on disposable copies only. Record OS build, Python/architecture, APSW, linked SQLite/VFS, filesystem type, sanitized volume identity, test output and clean worktree.
9. Only after A1–A10 review may a separate live-operation authorization be considered. Gate A design completion is not live DB authorization.

## 5. Explicit non-actions and hold points

- No current operational DB, Legacy DB, WAL/SHM access, hash, backup, copy, migration, schema probe or attach.
- No production Factory or Runtime wiring, Writer/Consumer lifecycle, Ops activation, or order/execution.
- No dependency upgrade/install or APSW production approval implied.
- No GitHub Actions, main update, PR merge/retarget, Ready transition or deployment.
- Keep PR #215–#223 Draft/Open/Unmerged.
- Retain `open_approved_existing_database()` fail-closed behavior until a separately reviewed Gate A implementation and evidence are approved.

## 6. Gate status after PR #223 Windows result

- Gate N evidence: **PARTIAL — synthetic new-file HANDLE-to-Store/Allocator identity proof completed for the tested Windows/APSW/SQLite combination; other N1–N10 conditions not inferred from this one test.**
- Gate A: **BLOCKED — A1, A3, A4, A5, A6, A7, A8, A9 and A10 remain unproven or incomplete; A2 is partial.**
- Live existing DB attach: **NOT AUTHORIZED.**

This record is an evidence inventory, not an approval or a request to inspect the operational database.
