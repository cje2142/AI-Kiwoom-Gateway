# Issue #22 Shared Market Capture Feed — Contract Proposal (2026-10-22)

Status: implementation proposal / not enabled / no Production polling authorized.

## 1. Purpose
Design a durable source for the existing Consumer `SQLiteMarketCapturePoller` without attaching a one-time capture DB to the live Consumer. The existing one-off capture proves normalization/snapshot assembly only. It does not establish a continuous supply of fresh rows.

## 2. Existing facts
- Capture tool currently accepts optional `--db` and `--manifest`; each use creates/initializes a store/session and makes 6 read-only market-data requests (KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`).
- The stock SQLite schema uses WAL and a gateway-global `sequence_allocator`; `StoreSequenceAllocator` reserves sequence ranges. Never assume a new writer starts at sequence 1 when sharing an existing store.
- `SQLiteMarketCapturePoller` opens the DB using `mode=ro`, `PRAGMA query_only=ON`, and scans selected endpoint rows by `store_sequence`, enforcing `received_at` age <= configured max (current proposed hard ceiling 300 seconds).
- Current `run_rest_shadow_series.ps1` creates a new DB per probe by design; its default interval is 600 seconds and it is not a shared live feed.
- The currently published ops configuration disables consumer market capture. That default stays disabled.

## 3. Proposed writer contract
A future opt-in producer may maintain one dedicated database exclusively for the three approved read-only market endpoints. Before implementation it must specify:
- one run/session owner and one serialized StorageWriter;
- one database path that persists across polling cycles in the same session;
- schema initialization only for a brand-new DB; existing DB schema compatibility must be validated without dropping/rewriting data;
- a single allocator tied to the same DB connection, continuing from the persisted allocator state;
- one unique collector/session identity, closed-session finalization on normal exit and CRASHED finalization on abnormal exit;
- a single poller cursor per Consumer process, with explicit startup cursor semantics and no automatic replay of arbitrary old sessions;
- writer and read-only poller concurrency tested under SQLite WAL, short write transactions, lock/busy timeouts, and commit visibility;
- integrity validation and latest-per-event monotonic source-time/store-sequence behavior;
- no persistence of credentials and no raw token/secret material in logs or manifests.

## 4. Request-budget gate (not yet approved)
A capture pass is exactly 6 data requests. A hypothetical 240-second interval over one hour is 15 passes/hour, or 90 market-data requests/hour, excluding token issue/refresh requests. This is an illustrative estimate only. Do not implement an unbounded while-true runner or start recurring Production calls until an explicit budget is approved.

Before choosing an interval, the owner must approve: max data requests/hour, max token issuance/refresh budget, operating window, maximum run duration, stop behavior, error burst policy, 429/backoff policy, stale-data behavior, and who monitors it. No automatic retry of an entire six-request batch. Individual endpoint failures must be recorded and the consumer must not fabricate a complete snapshot.

## 5. Mandatory offline tests before any Production run
- synthetic fixture: writer emits 6 expected endpoint/market rows into one DB across several cycles;
- poller in read-only mode sees each committed row, cursor progresses monotonically, no write to the DB by poller;
- writer transaction commits become visible while poller is running in WAL mode;
- startup after writer re-open continues sequence allocation without collision; do not assume reserved range boundary;
- startup with stale/old session does not make a fresh snapshot;
- stale rows, bad hashes, malformed context and return_code != 0 are rejected and surfaced with reason counts;
- event-rejection metric reason breakdown, especially the prior test's 198 rejections;
- writer crash/session-close semantics, SQLite busy/locked behavior, missing DB, missing schema, full disk/write failure;
- rate-budget calculation and cancellation/stop contract;
- both markets expose exact three expected event types; no BLOCK quality event; snapshot and bundle readiness not overstated;
- all operations keep localhost bind, read-only provider endpoints only, execution false and order authorization false.

## 6. Operational acceptance gates
1. Code/tests reviewed on this feature branch; no GitHub Actions.
2. Local Windows PowerShell offline regression passes in the isolated worktree.
3. Explicit operator approval for bounded Production capture/continuation and a defined request budget.
4. Separate isolated dry-run with writer and poller sharing the new test DB, no live processes touched.
5. Only after approved dry-run, a production maintenance plan defines fresh DB location, protected path, session identity, backup/rollback, process owner, stop/cleanup, monitoring, and port PID pre/post assertions.
6. Existing official config remains disabled until explicit enablement approval; no default-on behavior.
7. Live Consumer stays untouched without separate explicit maintenance authorization; Issue #22 stays open until current live snapshots are fresh and verified.

## 7. Explicit non-goals
- Do not merge PRs or update main.
- Do not enable GitHub Actions.
- Do not change frozen model rules/weights.
- Do not read old SQLite DB contents or any consumed-marker files ad hoc.
- Do not submit orders, use account/position endpoints, or call execution endpoints.
- Do not use the prior one-off DB as the persistent feed.
