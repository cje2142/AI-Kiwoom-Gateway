# APSW ↔ SQLiteStore Compatibility Review and Writer Single-Connection Transition Design

작성일: 2026-12-06 (KST)
Status: DESIGN ONLY / MIGRATION NOT AUTHORIZED
Prototype evidence: `1dcec25456335f19bd959f0e892af2d47cc32b0a`
Failure-test branch HEAD baseline: `2a0598d56eb18fe3c641c7776fe61dc4f2c93cd7`
Reference implementation baseline: PR #215 HEAD `48bf850faf06dfd2125802e1bfb670b6993c2114`

## 1. Executive result

The APSW same-handle feasibility prototype passed one owner-run Windows synthetic test. This proves that the APSW SQLite main database HANDLE can be retrieved and compared with a held CREATE_NEW reservation HANDLE for the tested temporary file.

It does **not** make the current `SQLiteStore` APSW-compatible. The Store implementation and its consumers have a stdlib `sqlite3` contract throughout. A safe change must preserve one physical APSW connection object shared by SQLiteStore, StoreSequenceAllocator and the Writer, while normalizing the public connection/row/error interfaces at one narrow adapter boundary.

No production code is changed by this document. No Writer/Consumer/runtime migration is authorized.

## 2. Existing SQLiteStore API contract observed in source

Current source baseline `feat/storage-path-policy-and-tests-20261206`:

- `SQLiteStore.__init__(connection: sqlite3.Connection)` stores the supplied object as `self.connection`.
- `SQLiteStore.open()` calls `sqlite3.connect(str(db_path))` and assigns `sqlite3.Row`.
- Read methods return `sqlite3.Row`; raw bytes bind through `sqlite3.Binary`.
- Write boundary uses `connection.commit()` and `connection.rollback()`.
- Schema bootstrap uses `connection.executescript(script)`.
- Cursor CAS uses explicit `BEGIN IMMEDIATE`, cursor `rowcount`, commit and rollback.
- Error translation catches `sqlite3.Error` and maps persistence failures to `StorageError`.
- Segment/catalog/session methods use `execute()`, cursor `fetchone/fetchall`, indexing by integer and column name, and `rowcount`.

`StoreSequenceAllocator` source confirms it accepts a `sqlite3.Connection`, stores that exact reference in `self._connection`, performs cursor operations and calls commit/rollback, catching `sqlite3.Error`. Therefore this is not just an open-factory substitution: type annotations, exception classes, Row, Binary, script execution and cursor semantics all participate in the contract.

## 3. Compatibility matrix: stdlib sqlite3 vs APSW

| Contract surface | Current Store use | APSW compatibility assessment | Required decision |
|---|---|---|---|
| Connection object | `sqlite3.Connection` | Different APSW connection type/API | Use a narrow StoreConnection protocol/adapter; no duck-typing assumption |
| Connection identity | Store connection passed to allocator | APSW connection can be shared as same object | Inject one exact connection object and test `is` identity |
| execute/cursor | `execute()`, cursor fetch methods | APSW API differs in cursor/iterator behavior | Adapter returns compatible cursor facade or refactor to a small protocol |
| Rows | `sqlite3.Row`, integer/name indexing | APSW rows are tuple-like; named access is not identical by default | Introduce immutable RowMapping wrapper preserving integer and column-name lookup |
| Binary binding | `sqlite3.Binary` | APSW supports bytes-like binding, but exact adaptation must be tested | Bind immutable `bytes`; no sqlite3.Binary dependency in APSW backend |
| Errors | catches `sqlite3.Error` | APSW has its own exception hierarchy | Adapter maps APSW exceptions to StoreDatabaseError; preserve root cause |
| commit/rollback | explicit methods | APSW uses connection transaction API; methods differ | Implement adapter methods with explicit semantics; tests required |
| BEGIN IMMEDIATE | explicit SQL | Supported by SQLite SQL semantics | Keep explicit BEGIN; test nested/active transaction behavior |
| executescript | multi-statement script execution | No drop-in equivalence assumed | Implement safe statement runner or controlled multi-statement execution; preserve atomicity and rollback tests |
| rowcount | cursor.rowcount | APSW cursor metadata differs | Adapter provides reliable affected-row count for UPDATE/CAS |
| timeout/busy | sqlite connect timeout default/use | APSW busy handler/timeout configuration differs | Explicitly configure and test busy timeout |
| journal mode | currently SQLite defaults/connection behavior | Build/runtime defaults must not be inferred | Pin and verify journal mode; no silent switch to WAL |
| synchronous | baseline may be set by Writer/Store path | Must inspect full runtime initialization before deciding | Preserve exact FULL/required setting and test |
| foreign keys | connection-specific pragma | Must inspect current PRAGMA policy | Set explicitly and verify if required |
| thread affinity | standard connection defaults | APSW threading/lifetime differs | Preserve single-owner thread contract and enforce it in adapter |
| close/lifetime | Store closes shared object | shared connection must close once | Store/Application owns close; allocator/Writer do not close it |
| packaging | currently stdlib only | Adds native wheel and bundled SQLite runtime | Pin exact APSW wheel/version/hash; inspect ABI, Python tags and embedded SQLite version |

## 4. Required narrow adapter architecture

Do not make the entire project depend directly on APSW. Preferred shape:

```text
ApprovedNewDatabaseTarget / Windows exclusive reservation
                       |
               APSW connection opener
                       |
        Win32 GET_HANDLE + file-ID proof
                       |
             StoreConnectionAdapter
               /         |        \
         SQLiteStore  SequenceAllocator  Writer
                       |
           ONE connection object only
```

Recommended module boundary:
- `storage/db_api.py`: minimal protocols for Connection, Cursor and Row.
- `storage/apsw_connection_adapter.py`: owns APSW-specific open, row mapping, cursor metadata, transaction, scripts, binary values, exception translation, timeout/pragma setup and raw HANDLE identity access.
- `storage/sqlite_store.py`: depends on the project DB protocol, not concrete `sqlite3.Connection`; no direct APSW imports.
- `storage/sequence_allocator.py`: receives the same adapter connection object (or same raw APSW connection if protocol-compatible); no independent open.
- `WindowsExclusiveDatabaseCreator`: only constructor of the exclusive-new path; returns a Store whose connection was produced by the approved APSW bridge after identity proof. Existing DB attach remains unsupported.

The adapter must not hide a second connection or reopen the path. Same-object identity is asserted in composition tests:
`store.connection is allocator.connection` and Writer references the same Store/connection owner by dependency, not by reopening.

The current `SQLiteStore.open()` convenience constructor must be blocked or made clearly test-only/deprecated in the production composition path so callers cannot bypass the approved factory.

## 5. Transaction and exception compatibility requirements

Before any Store conversion, tests must prove:
1. Atomic Raw insert + Adapter cursor compare-and-set: failure after insert rolls back both Raw and cursor.
2. Missing checkpoint, compare-and-set mismatch and update rowcount != 1 fail closed without commit.
3. `BEGIN IMMEDIATE` contention returns a translated, classifiable busy error and leaves no partial state.
4. Schema script runs as one defined transaction; syntax/constraint failure leaves no partial schema and no false success metrics.
5. Existing table/row consumers retain integer and column-name access.
6. bytes payload SHA/data are byte-identical after write/read.
7. Store's SQLite error translation preserves operation context and original exception as cause.
8. close called once by Store owner; adapter rejects use-after-close and never closes a SQLite-owned Win32 HANDLE separately.
9. busy timeout, journal_mode, synchronous, foreign_keys, isolation/transaction mode are explicitly configured/read back.
10. reopen tests confirm committed state and integrity.

No assumption that APSW's `execute`/cursor or script helpers are drop-in compatible is acceptable.

## 6. Writer-owned single-connection transition plan

Stage W0 — Design (this document):
- no code migration; define connection owner and required compatibility contract.

Stage W1 — Adapter-only contract prototype:
- add adapter against disposable `:memory:` and `tmp_path` databases only.
- no Runtime or Writer code changes.
- add parity tests against stdlib SQLiteStore fixtures for the operations listed above.
- verify exact APSW and SQLite versions, Windows wheel provenance/hash, Python x64 tag, bundled SQLite build options and VFS name.

Stage W2 — Store and allocator protocol migration:
- change only types and adapter compatibility boundary.
- constructor receives one connection adapter.
- allocator receives the exact same object.
- run focused SQLiteStore, allocator and Writer regression tests with no Runtime activation.
- no Consumer migration.

Stage W3 — Synthetic Runtime composition:
- inert test composition constructs one Store + one allocator + Writer around the same connection adapter.
- assert object identity, transaction atomicity, lifecycle and exactly-once close.
- all DB files and Raw segments under pytest temporary directories.

Stage W4 — Exclusive Gate N factory integration:
- new-target only.
- reserve with CREATE_NEW, open APSW, query actual main-db HANDLE, compare Volume+128-bit FileId, initialize only synthetic schema, commit/read/integrity, then release reservation.
- stage-by-stage cleanup/failure injection; manual-inspection-required on ambiguous cleanup.
- no existing DB opening.

Stage W5 — Independent review / later decision:
- record exact Windows owner validation.
- separate authorization required before any operational path consideration.
- keep Consumer connection unchanged; no combined migration.

## 7. Packaging and version policy

Observed validation environment:
- Python 3.12.10 x64
- APSW 3.54.1.0
- APSW bundled SQLite 3.54.1
- stdlib SQLite 3.49.1

The mismatch matters. The isolated APSW test uses APSW's own linked SQLite and does not prove parity with stdlib SQLite. Production adapter must declare exactly which SQLite library owns the connection; no ctypes call may accidentally target another sqlite3.dll.

Required before W1 is accepted:
- lock APSW to an exact release and wheel hash for Python 3.12 win_amd64;
- document source/index provenance and reproducible installation command;
- inspect APSW compile options, SQLite version and VFS name at startup;
- add a fail-closed runtime compatibility check for the approved tuple;
- confirm supported deployment architecture and Python ABI;
- license/package and update policy recorded;
- no automatic latest-version install.

The current user-installed APSW package is feasibility evidence, not yet a repository dependency approval or production packaging decision.

## 8. Explicit blockers / non-actions

- Gate N remains PARTIAL until negative/failure injection, adapter parity, composition identity and cleanup tests pass.
- Gate A remains BLOCKED. No existing operational DB, Legacy DB, WAL/SHM is to be opened or inspected.
- No Consumer or Adapter connection change.
- No production Runtime/Host/Launcher activation.
- No credentials, provider, network, order or execution action.
- No Main edit or merge.
- No GitHub Actions.
- No claim that the existing stdlib SQLiteStore has been migrated or validated with APSW.

## 9. Immediate next work

1. Execute the new Windows negative/failure tests at the exact branch HEAD and correct any evidence-backed test defects.
2. Add explicit stage/factory cleanup failure tests only where ownership can be safely simulated without closing APSW's HANDLE.
3. Build W1 adapter-parity tests in a separate implementation slice after owner Windows results.
4. Do not begin Writer migration until W1 parity tests pass. Writer transition must remain one connection, no reopen and no Consumer changes.
