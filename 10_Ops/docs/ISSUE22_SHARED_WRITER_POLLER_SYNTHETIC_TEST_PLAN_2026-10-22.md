# Issue #22 — synthetic shared-writer/poller concurrency test plan

This file is a test specification, not Production runner code.

## Goal
Show that an existing `SQLiteMarketCapturePoller` can read fresh committed rows from a long-lived capture DB while a synthetic writer appends rows using the repository's normal schema/sequence allocator/storage writer. No Production provider requests, credentials, live processes, or official Ops configuration are used.

## Required fixture
- Use `tmp_path` only.
- Initialize schema with the canonical schema file.
- Insert a CLOSED baseline session and valid Raw rows with deterministic synthetic payloads for `ka90005`, `ka20001`, `ka10051` for both markets.
- Compute `payload_sha256` and `payload_size_bytes` from exact stored bytes.
- `received_at` is timezone-aware and set during test, not a fixed date.
- Use the existing schema, `SQLiteStore`, `StoreSequenceAllocator`, and `StorageWriter`; do not hand-roll a competing production sequence scheme.
- Open the poller only after writer initialization and use explicit cursor 0. Use a sufficiently short synthetic polling test but avoid wall-clock flakiness.

## Test cases
1. `test_shared_writer_commits_are_visible_to_readonly_poller`
   - Writer commits a valid new row while the poller is initialized.
   - Poller sees the row on a subsequent poll.
   - Verify cursor/rows_seen advance and event is ingested.
   - Verify poller itself never changes the DB: compare metadata (for synthetic test only) such as row count/allocator value before and after a poll-only step; do not copy this testing query pattern to a production wrapper.

2. `test_shared_writer_keeps_sequence_unique_after_reopen`
   - Allocate/write through `StoreSequenceAllocator`, close the writer/store, reopen database and allocator, and write another capture.
   - Assert distinct monotonically increasing allocated sequence IDs with no PK/UNIQUE conflict.
   - Assert allocator is tied to the shared DB instance. Do not assume the next sequence will be prior sequence + 1; the existing allocator reserves ranges, so only require the later range to start at or after the reserved range boundary and uniqueness to hold.

3. `test_poller_does_not_rewrite_or_initialize_existing_store`
   - Poller on an already created DB may inspect schema with PRAGMA only and select rows under `query_only=ON`.
   - It must not create tables, write checkpoint state, mutate sessions, or use `CREATE`, `UPDATE`, `DELETE`, `INSERT` on the source DB.

4. `test_writer_and_poller_wal_lock_handling`
   - Use a controlled synthetic write transaction and poll from the read-only connection.
   - After commit, the poller observes committed row; while transaction is uncommitted it does not expose partial row.
   - Handle `sqlite3.OperationalError: database is locked` deterministically with bounded retries only in the test harness, not silently in production poller code.

5. `test_shared_feed_stale_row_and_hash_failure_are_visible_as_diagnostics`
   - Supply stale received_at and wrong payload hash; ensure no snapshot is incorrectly promoted and counters distinguish stale vs integrity.
   - Do not read any old consumed-marker files or data from the operator's old production DB.

6. `test_two_markets_three_event_types_form_expected_bundles`
   - Use fresh synthetic records for all six combinations.
   - Verify both snapshot endpoints become HTTP 200 with three event types and no BLOCK quality action; expected readiness is DEGRADED when source verification is partial.

## Out of scope
- No periodic live capture runner yet.
- No request budget selected.
- No official config enablement.
- No OS process start/stop or live Consumer restart.
- No GitHub Actions.
- Do not close Issue #22.
