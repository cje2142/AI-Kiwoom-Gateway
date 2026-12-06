# Windows SQLite Same-Handle Bridge and Gate A Decision v0.1

작성일: 2026-12-06 (KST)
Status: DESIGN / IMPLEMENTATION BLOCKED PENDING BRIDGE PROTOTYPE REVIEW
Base: PR #215 HEAD `48bf850faf06dfd2125802e1bfb670b6993c2114`
Branch: `docs/storage-sqlite-handle-identity-gate-a-20261206`

## 1. Decision summary

The current PR #215 Windows `CREATE_NEW` reservation + stdlib `sqlite3.connect(path)` implementation is a useful pathname-pinning boundary, but it does **not** prove that SQLite's private Win32 HANDLE is the exact reserved HANDLE.

The existing Windows test proves:
- the reservation handle and a second Win32 metadata handle resolve to the same volume/file index;
- while the reservation is held without `FILE_SHARE_DELETE`, rename/delete of the pathname is denied;
- SQLite can open and use the pinned pathname concurrently.

It does **not** inspect SQLite's internal HANDLE. No same-handle claim may be inferred from pathname pinning or the metadata probe.

The final design-only decision recorded in PR #121 already identified the documented SQLite `SQLITE_FCNTL_WIN32_GET_HANDLE` facility and the lack of a supported public route from Python stdlib `sqlite3.Connection` to the underlying `sqlite3*`. No private CPython object layout or guessed pointer extraction is allowed.

## 2. Candidate implementation choices

### Option A — APSW-backed connection / VFS control (preferred prototype)

Use APSW only in an isolated prototype branch to expose SQLite file-control functionality for the actual connection and retrieve the Windows VFS handle using the documented `SQLITE_FCNTL_WIN32_GET_HANDLE` operation.

Prototype requirements:
1. Establish the exact APSW version, bundled SQLite version, VFS name and compile/runtime feature availability. Pin the version and hashes only after reviewing a reproducible Windows build/install provenance.
2. Open the SQLite connection through APSW; do not create a stdlib connection in parallel.
3. Retrieve the handle from the actual main database file object, not a second pathname-opened probe handle.
4. While the reservation handle is alive, call `GetFileInformationByHandle` / `GetFileInformationByHandleEx(FileIdInfo)` on both handles and compare volume identity plus 128-bit file ID where supported. Treat unsupported filesystems/APIs as BLOCKED, not as weaker proof.
5. Verify the SQLite handle is a valid live HANDLE and that file-control returns success for the expected database file. Do not close, mutate or take ownership of the SQLite-owned HANDLE.
6. Verify the reservation handle and SQLite-opened handle refer to the same file object before releasing the reservation.
7. Verify the connection can create a synthetic schema, commit, read back, pass integrity check, close and reopen under a separate test. No production schema or DB is involved.
8. Compare SQLite version, journal mode, busy timeout, row factory/row access compatibility, transaction semantics, exception behavior and connection lifecycle against the existing `SQLiteStore` use.
9. Migrate the one Writer-owned connection path only after the prototype and API compatibility review pass. Consumer identity-bearing connections must remain unchanged until a separately planned end-to-end handshake migration is approved.

Risk: APSW has a different API and packaging surface than stdlib sqlite3. Do not replace only the Store while leaving unreviewed code that expects stdlib connection methods or exception classes.

### Option B — Native SQLite VFS / C extension

A narrowly scoped compiled native extension may expose the documented SQLite file-control operation and report file identity for the actual SQLite main-db handle.

Requirements:
- compile against the exact SQLite library used by the Python connection; prohibit accidentally querying a different sqlite3.dll;
- define explicit ABI, ownership, lifetime and thread-affinity contracts;
- never expose arbitrary native pointers to Python;
- return a value object containing validated file identity only;
- provide Windows x86/x64 architecture compatibility evidence as applicable;
- include reproducible build inputs, pinned toolchain and dependency hashes;
- fail closed when the requested VFS file-control operation is unsupported.

This route is more complex than APSW and should not be implemented before Option A feasibility is evaluated. No custom extension is authorized in this documentation-only step.

### Rejected approaches

- CPython `sqlite3.Connection` memory-layout inspection or private pointer extraction.
- ctypes guesses into Python object internals.
- Closing the reservation handle and reopening by pathname without a separately proven atomic binding.
- Treating a second pathname-opened metadata handle as SQLite's own handle.
- File path equality, inode-like metadata from a different handle, DB name equality or schema equality as physical-handle proof.
- silently falling back to stdlib sqlite3, another path, a different DB, or a weaker filesystem identity API.

## 3. New DB creation gate (Gate N — separate from existing DB Gate A)

The new DB path is allowed only in SYNTHETIC/VALIDATION prototype tests until all of the following are demonstrated:

N1. Approved absent target, parent directory already exists, canonical path + approved volume identity independently validated.
N2. Exclusive `CREATE_NEW` reservation; existing target collision is non-destructive.
N3. SQLite opens the same pinned file while reservation is held.
N4. Actual SQLite main-db HANDLE is obtained from the SQLite connection via a documented/supported API.
N5. Reservation HANDLE and SQLite HANDLE compare equal by volume + stable file ID on the target filesystem.
N6. SQLite HANDLE remains valid through schema write/commit/readback/integrity check.
N7. Reservation can be safely released only after N4–N6 pass.
N8. Failure injection at every stage closes owned resources and removes only the file created by that attempt when cleanup is provably safe; otherwise leaves it and reports manual-inspection-required.
N9. Existing-target, volume mismatch, reparse path, disk/path errors, busy/lock error, native API unsupported and crash/cleanup ambiguity fail closed.
N10. Runtime receives exactly one Store connection; the allocator and Writer must use that exact connection object.

Gate N pass is not a production authorization. It proves only safe creation of a new synthetic/validation DB on the tested filesystem/runtime combination.

## 4. Existing DB attachment — Gate A

Existing DB attachment is a distinct operation. No `CREATE_NEW` path can be reused for it.

Gate A is BLOCKED until a separately reviewed implementation provides all evidence:

A1. Independent authorization record identifies environment, canonical DB path, approved volume/file identity, owner, purpose, source/collector identity, schema version and authorization ID.
A2. Metadata-only preflight confirms canonical path, no forbidden-path alias, no reparse component and approved volume. Existing DB state is `EXISTS_REQUIRES_GATE_A`, never automatic READY.
A3. A reviewed backup exists with independently verified identity, timestamp, size and cryptographic digest; restore procedure is documented and tested on a disposable copy.
A4. Schema v0.1/v0.2 compatibility is inspected using a separately opened, explicitly read-only disposable copy or approved read-only SQLite URI mode. No in-place schema mutation is allowed during inspection.
A5. Migration is a distinct reviewed transaction/backup/rollback plan. Schema v0.2 is a full fresh DB schema, not an implicit v0.1 migration. Do not infer migration safety from fresh DB initialization tests.
A6. The production DB's actual SQLite main-db HANDLE is compared with independently approved file identity using the same supported handle bridge.
A7. WAL/SHM sidecar identity and journal mode/locking behavior are reviewed on a disposable copy; no operational WAL/SHM probing in this phase.
A8. Path/identity/schema mismatch closes immediately and fails; no alternate path, fallback DB, automatic migration or bootstrap.
A9. Runtime is injected with one Store connection only; allocator, Writer and all DB-backed components share that exact connection object.
A10. Owner runs exact-HEAD Windows tests against disposable copies and reports evidence. Live DB operation requires a further explicit authorization and is not granted by Gate A design completion.

No production or existing operational DB, WAL or SHM is to be opened, hashed, copied, backed up, migrated or inspected as part of this work.

## 5. Test matrix for the isolated bridge prototype

| ID | Scenario | Required result |
|---|---|---|
| BR-01 | Same newly reserved file, actual SQLite handle queried | SQLite HANDLE file identity equals reserved HANDLE |
| BR-02 | Different SQLite DB opened on another path | Identity mismatch detected |
| BR-03 | Reservation released before SQLite open | Prototype rejects / test demonstrates unsafe ordering |
| BR-04 | Rename/delete attempted while reservation held | Denied |
| BR-05 | Existing target passed to CREATE_NEW | Collision; original bytes unchanged |
| BR-06 | Unsupported file-control / VFS / filesystem | BLOCKED; no weaker fallback |
| BR-07 | SQLite writes schema/data and commits | Readback and integrity check succeed on same DB |
| BR-08 | File-id API reports unsupported or error | BLOCKED |
| BR-09 | SQLite connection closed before identity query | Query rejected; no stale handle use |
| BR-10 | Cleanup failure / handle close failure | Manual-inspection-required; no unsafe deletion |
| BR-11 | One Runtime Store connection supplied | Writer and allocator use exact connection object |
| BR-12 | Reopen synthetic DB | Reopen identity and integrity checks pass independently |

For each Windows test record: exact HEAD, Windows build, Python version/architecture, APSW version, SQLite version, VFS name, filesystem type, volume identity (sanitized), test output and worktree cleanliness. Do not publish full local paths or sensitive machine identifiers.

## 6. Implementation sequence (minimal)

1. Keep PR #215 as-is and Draft. Do not describe its current pathname-pinning proof as direct SQLite HANDLE proof.
2. Create a separate isolated prototype branch based on the exact PR #215 HEAD. No code change in this documentation branch is required for the prototype.
3. First inspect installed/buildable APSW availability and documented file-control APIs on an isolated Windows validation machine; no package installation is assumed or performed by this document.
4. If APSW can query the actual Windows main-db HANDLE and stable file ID, build only the synthetic prototype + focused tests.
5. If APSW cannot meet the exact API or packaging contract, stop and write a design disposition. Only then consider a custom VFS/native extension.
6. After the prototype passes, produce a separate compatibility/migration proposal for `SQLiteStore`; do not combine Consumer connection migration with this minimal new-DB proof.
7. Keep existing DB attachment blocked until Gate A evidence is independently complete.

## 7. Explicit non-actions

- No main changes, PR merge, Ready transition or GitHub Actions.
- No production DB, Legacy DB, runtime_data, WAL/SHM open/read/write/hash/backup/migration.
- No operational Storage Host/Runtime, Adapter, Consumer, launcher, scheduler or collector activation.
- No credentials, OAuth, REST/provider calls or account/order operations.
- No dependency installation, local machine change or native compilation claimed.
- No Windows PASS claim is made by this document.
