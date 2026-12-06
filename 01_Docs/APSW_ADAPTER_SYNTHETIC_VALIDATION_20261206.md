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
