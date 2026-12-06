# APSW connection adapter — synthetic validation only

This module is deliberately not wired into SQLiteStore, StoreSequenceAllocator,
Writer, Runtime, Adapter or Consumer. It is not approved for operational DBs.

Scope:
- one owned APSW connection;
- project-owned Row/Cursor/DatabaseError surface;
- CAS rowcount, BLOB bytes, transaction state, executescript autocommit
  behavior, exception-cause preservation, close-once lifecycle;
- disposable synthetic DBs only.

Not included:
- SQLiteStore migration or sqlite3 exception compatibility;
- Windows SQLite-owned HANDLE identity bridge;
- busy timeout classification/policy or runtime composition;
- production dependency approval, Gate N pass, or Gate A authorization.

The adapter's rowcount currently snapshots APSW Connection.changes()
immediately after a DML statement. Owner Windows tests must validate this
against UPDATE statements with triggers and the exact APSW wheel/version before
this result is accepted for CAS use.


## Production Store / Allocator injection boundary — 2026-12-06

A test now constructs the actual `APSWConnectionAdapter` and injects that same object directly into the production `SQLiteStore` and `StoreSequenceAllocator` constructors. It asserts:
- `store.connection is adapter`;
- `allocator._connection is adapter`;
- both production components retain the exact same adapter object;
- the adapter owns an APSW connection.

This is an object-injection/identity test only. It does **not** prove that current production methods can execute through the adapter.

Source review confirms the current production classes still have stdlib-specific dependencies:
- `SQLiteStore` catches `sqlite3.Error`, calls `sqlite3.Binary()`, types rows as `sqlite3.Row`, and calls `executescript()`;
- `StoreSequenceAllocator` catches `sqlite3.Error` and relies on cursor/connection behavior shaped around sqlite3.

Therefore direct adapter operations that raise project-owned `DatabaseError` are not yet caught by production Store/Allocator, and the current Store's binary binding is not yet routed through `adapter.blob()`. The new test deliberately does not call those incompatible production I/O paths and does not label constructor injection as full integration.

### Decision / next required slice

Do not wire this adapter into Writer, Runtime, Consumer, or production composition. Before actual Store/Allocator I/O can pass:
1. introduce a narrow project-owned database protocol and exception type used by Store and Allocator (or a strictly isolated compatibility adapter that maps to the existing StorageError contract);
2. route BLOB binding through the adapter's project-owned binder instead of importing `sqlite3.Binary`;
3. ensure Store schema setup consumes adapter statement execution without depending on a missing APSW `Connection.executescript()`;
4. retain Row positional/name access and reliable CAS rowcount;
5. test actual `SQLiteStore.initialize_schema()`, `create_session()`, Raw BLOB insert/read, source-cursor CAS success/conflict/rollback, and allocator range reservation using the same adapter object and one physical APSW connection;
6. verify error translation is caught by production methods and metrics/rollback behavior remains correct.

The next tests should be run against temporary databases only. No operational DB, WAL/SHM, Store factory activation or Runtime switch is authorized by this document.
