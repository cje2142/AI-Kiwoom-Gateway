# Stock Bridge Transition Provenance — Design and Validation Plan

## Status
Draft proposal. Isolated from `main` and from the running Consumer. This document defines the smallest auditable design before changing runtime behavior. No production deployment is authorized.

## Decision

Use a **bounded in-memory transition ledger attached to the existing OpenApiStockConsumerBridge instance**, with a separate read-only projection from the existing Consumer diagnostics route.

This is preferable to a log-only callback or a standalone observer:
- It observes the exact object that owns `continuity_status`, cursor and blocked state.
- It records cause at the state mutation site, before later polls overwrite transient flags.
- It creates no second Bridge, poller, Adapter request, DB connection, or persistence path.
- It remains available to the existing diagnostics surface without calling `initialize_cursor()`, `poll_once()`, `run()`, retry, replay or reset.
- It can be bounded and privacy-minimized.

## Important limitation

An in-memory ledger only covers the lifetime of that Bridge process. It cannot reconstruct history before instrumentation is deployed, and it disappears on process exit. It is not a durable audit journal and does not prove event delivery outside the Adapter/Consumer process boundary.

## Record model

Record one entry on every actual Bridge continuity transition (not only RESET_REQUIRED), with:
- monotonically increasing per-Bridge transition index;
- UTC observation timestamp generated at the transition site;
- previous and new continuity status;
- reason enum: `INITIALIZED_CONTIGUOUS`, `INITIALIZATION_OVERFLOW`, `POLL_OVERFLOW`, `SEQUENCE_GAP`, `BLOCKED_EVENT_SHAPE`, `BLOCKED_NORMALIZATION`, `BLOCKED_RUNTIME_INGEST`;
- cursor before transition;
- observed AdapterSequence when present;
- poll oldest/latest sequence and overflow flag when available;
- process-instance UUID created once in the Bridge constructor.

Do not record raw FIDs, prices, account data, credentials, DB paths, command lines, executable paths, PIDs, full event payloads, or exception messages. Store exception class/category only. Keep the existing quality report and v0.1 policy untouched.

## Transition semantics

- Centralize status changes through a private transition helper; do not change when the existing code chooses CONTIGUOUS or RESET_REQUIRED.
- Emit only when new status differs from the previous status, except a blocked-event event may be an independent operational incident record when status itself does not change.
- For the first transition into RESET_REQUIRED, preserve a dedicated immutable `first_reset_required` projection pointing at the first corresponding ledger item. Never overwrite it.
- Initialization overflow and poll overflow must be separate reason values.
- Sequence gap record includes cursor and received sequence, so the gap size can be calculated without payload content.
- Blocked event categories must distinguish malformed envelope, normalizer error, and Runtime ingestion exception. A blocked incident does not automatically imply it was the first continuity transition.
- Keep `RESET_REQUIRED` sticky exactly as existing code; this task adds provenance, not recovery policy.

## Read-only diagnostics

Extend the already-existing diagnostics method/route only:
- include process_instance_id, transition_count, first_reset_required and the bounded transition ledger;
- return a defensive JSON-safe copy;
- fixed maximum length (e.g. 64 records); when truncation occurs expose `transition_history_truncated=true` and oldest/newest transition indices;
- no route may call Bridge lifecycle/poll methods or create a Bridge;
- preserve existing allow-list discipline and ensure no PII/raw payload leakage.

A current-state snapshot without the ledger is not enough. Do not infer historical causes from latest flags.

## Scope and safety

- Source-only change to the Stock Bridge implementation, its unit tests, existing Consumer diagnostic projection (if necessary), and this validation note.
- Do not modify frozen v0.1 normalizers, FID meanings, quality caps, source verification status, readiness acceptance, order/execution controls, Adapter, Ops config, storage/DB/provider/REST.
- No Main edit, merge, GitHub Actions, process lifecycle, live HTTP request, Adapter login/subscription change, replay/reset/retry, DB/SQLite/WAL/SHM access, credentials or order operation.
- Keep PR Draft/Open/Unmerged.

## Validation required before considering deployment

1. Exact-HEAD Windows py_compile and focused pytest for:
   - initialization overflow captured exactly once;
   - poll overflow captured exactly once;
   - sequence gap with cursor/received sequence;
   - a later normal poll does not overwrite first reset provenance;
   - blocked normalization/runtime errors are categorized safely;
   - ring truncation is explicit and ordered;
   - diagnostic projection is read-only and returns copies;
   - no FIDs/payload/exception text/secrets/path/PID in output;
   - legacy continuity and quality outputs are byte-for-byte/semantically unchanged where expected.
2. Existing continuity and Consumer API regression tests.
3. `git diff --check`, clean isolated worktree, exact HEAD/blob manifest.
4. Review test evidence before any separately approved Consumer transition.

## Open design choice before code
The suggested 64-entry in-memory ledger is sufficient for first-transition diagnosis and recent incident context, but not long-term audit. If durable audit is later required, design a separate append-only local audit sink with explicit crash-consistency, access-control, retention and sensitive-data review. Do not couple this first v0.1 observability patch to SQLite or Raw storage.
