# N2-E Final Design Decision — 2026-11-25

## Decision

**Design-only; actual SQLite handle identity remains NOT PROVEN.** Do not patch the current stdlib `sqlite3` implementation with ctypes structure offsets, private CPython layouts, or a second connection opened by path.

Refs checked immediately before work:

- Main: `69d64c5fbb0e1043c42a9cee2b4d873b720350a3`
- PR #111: `ba22b8138a1fc92cb71f06069b5cc4726498955b`

Both match the work order. The PR remains 7 commits ahead / 4 behind Main; Main-only changes remain the previously reviewed registry document, with no overlap in the N2-E source/API paths.

## Actual open-handle identity

SQLite has a documented C interface for a connection's open database file: `sqlite3_file_control()` addresses the named database (use `main`) and calls its VFS file-control method. On Windows, `SQLITE_FCNTL_WIN32_GET_HANDLE` writes the native handle for that SQLite file into the supplied output pointer. See [SQLite file control](https://www.sqlite.org/c3ref/file_control.html) and [standard file-control opcodes](https://www.sqlite.org/c3ref/c_fcntl_begin_atomic_write.html).

The current project uses Python's standard `sqlite3.Connection`. Its documented API does not expose `sqlite3_file_control()` or the underlying `sqlite3*`; runtime introspection in the configured Python 3.13.15 environment also found neither `file_control` nor `sqlite3_pointer`. Calling the C API would therefore require a supported bridge to the same connection. Reading a guessed CPython object offset is not a supported bridge.

APSW documents `Connection.file_control()` and `Connection.sqlite3_pointer()` as public APIs ([APSW Connection API](https://rogerbinns.github.io/apsw/connection.html)). APSW was not installed in the local Python environment. Using a separate APSW connection only to inspect a path would still identify that second connection, not the Writer or Consumer connection at issue. A valid APSW route requires the identity-bearing Writer and Consumer connections themselves to use that API, plus the same SQLite/VFS compatibility and handle-lifetime checks.

That would replace or adapt the current connection layer in both `SQLiteStore` (Writer) and `SQLiteMarketCapturePoller` (Consumer), not add a narrow identity helper. The project has no APSW dependency or existing adapter, and the required storage/consumer integration regression scope is broader than this bounded task. **No safe, narrow implementation path was established; leave handle identity NOT PROVEN.**

### Future implementation gate

A separately scoped implementation may migrate both identity-bearing connection owners to a supported API, then:

1. Call the documented Windows file-control on SQLite's `main` file while the target connection remains open.
2. Treat the returned OS handle as borrowed; query its file identity without closing or replacing SQLite's handle.
3. Fail closed if the VFS/API does not provide the handle or the platform cannot provide an equivalent supported identity.
4. Test Writer and Consumer handles independently against same-file, different-file, hardlink, path replacement, reconnect, read-only, and WAL-mode synthetic cases.
5. Confirm that the SQLite wrapper and application use a compatible SQLite library/VFS. Do not infer a native handle from a separately opened path.

## Writer Manifest trust

The current manifest is unsigned JSON. Consumer validation checks required fields, `main`, read-only invariants, key consistency, and canonical path binding, but these checks do not prove who produced the JSON or whether it was edited after capture. The identity fields are assertions, not authenticated evidence.

No signing key, certificate, or key-provisioning policy is currently defined. Adding a shared secret in environment variables or embedding a key would be unsafe; using a machine-protected asymmetric key would require an approved Writer-only private-key ACL, pinned Consumer public key, provisioning, rotation, and recovery policy. Those controls cannot be safely invented in this validation. Until they are approved and implemented, manifest provenance remains **NOT PROVEN**. A filesystem ACL can reduce accidental edits but is not Writer authentication when both components share the same security principal.

## Poller direct-construction bypass

The supported Consumer CLI requires `--market-capture-manifest` whenever a DB is configured, but direct `SQLiteMarketCapturePoller` construction permits `expected_database_identity=None` and enters `NOT_CONFIGURED`. This leaves a programmatic bypass around the intended handshake.

No code change is made in this design-only result. A future code change should make expected identity mandatory for any poller that can ingest Writer captures, validate the complete identity object at construction, and update synthetic unit tests to provide matching temporary-file identities. Do not add a production opt-out flag.

## Source-Time and acceptance

No Source-Time code was changed. Main PR #110's exact Provider Source-Time only / fixed 300-second rule, fail-closed missing/fallback/`DERIVED_DATE` handling, and independent `received_at` bound remain authoritative.

- Actual SQLite open-handle identity: **NOT PROVEN**
- Authenticated Writer Manifest provenance: **NOT PROVEN**
- Direct Poller bypass: **identified; not patched in this design-only PR**
- Live Writer–Consumer operational DB identity: **NOT PROVEN**
- Overall N2-E: **NOT PROVEN**


