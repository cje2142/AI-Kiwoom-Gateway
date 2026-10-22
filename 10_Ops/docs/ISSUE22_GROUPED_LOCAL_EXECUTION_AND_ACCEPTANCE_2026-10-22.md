# Issue #22 grouped local operational protocol (2026-10-22)

## State
This document specifies one grouped local action but does not authorize live restart by itself.
Branch: fix/issue22-consumer-market-runtime-wiring-20261022
Operator evidence: live Consumer PID 21216 on 127.0.0.1:18766; command lacks --market-capture-db; route list lacks /v1/diagnostics/market-ingest; live KOSPI/KOSDAQ snapshot GETs return 404. Shadow-only capture test passed once but is transient and was stopped.

## Hard conclusion before doing local work
Do not activate `consumer.market_capture` in the official ops config using the one-off capture DB. The existing poller only reads already-stored captures. It does not maintain a fresh ongoing Production data source; the <=300-second gate means that a single DB will become stale. Permanent live recovery requires an approved repeatable capture producer/service or a supported direct runtime event source, with request budget, credentials, audit, lifecycle and freshness ownership explicitly defined.

## One grouped local run requirements
1. Read-only preflight: exact repository path, expected branch / HEAD, expected source hashes, tracked worktree clean, config safety flags unchanged, port/PID identity recorded for 18765 and 18766. Never git clean/reset/stash/checkout.
2. Run offline regression (never Actions), save a sanitized summary.
3. Run only the explicitly approved bounded read-only capture, if current approved local window allows; do not retry after failure.
4. Immediately audit manifest; assert safety flags, exact six market/endpoint pairs, persistent status, all provider return codes 0, sequence uniqueness, payload SHA/size and manifest DB path, all received_at within 300 seconds. Audit only manifest/file metadata in wrapper; no ad-hoc SQL or consumed markers.
5. For source integration proof only, start separate Consumer on 127.0.0.1:18767, explicit new DB, max-age 300, cursor 0, poll 1s; verify free port before launch. Never start/restart on 18766 or touch Adapter 18765.
6. Poll local diagnostics, require cursor and rows_seen >=6, zero stale/integrity/capture failures; record events_rejected as a separate metric requiring characterization; do not mislabel those events as accepted.
7. Verify health, both snapshot/quality/bundle endpoints; structure COMPLETE, event types exactly the three expected, freshness <=300s, quality has no BLOCK, bundle readiness DEGRADED as appropriate.
8. Stop only the child Process object created by this run, restore prior PYTHONPATH, preserve sanitized process logs, prove original 18765/18766 PIDs unchanged, record result.
9. Make no live change. Any live reconnect/rollout requires separate explicit maintenance authorization, an approved durable data feed, backup/rollback plan, post-restart diagnostics, and live GET validation. Current official config remains untouched and Issue #22 remains open.

## Live-fix acceptance criteria
Do not close issue until all are met:
- sustainable fresh-data producer design approved and documented (not just SQLite replay);
- implementation code/config reviewed on a dedicated branch, not main;
- tests prove diagnostic route, freshness gating, accepted market events for both markets, stale/replay handling and read-only invariants;
- a grouped approved local maintenance action is run once;
- live OpenAPI includes diagnostic route, diagnostic confirms enabled feed with healthy cursor and no integrity/stale/capture failures;
- live GETs return 200 for KOSPI and KOSDAQ, snapshots are fresh, exact three quality event types exist per market, quality gates are not BLOCK, bundles are DEGRADED/READY as accurately computed;
- final evidence is sanitized and recorded; only then close Issue #22.

## Known caution
The last successful isolated runtime showed 6 captures/events accepted at poller level but `events_rejected=198`. Until reason-specific evidence exists, this count must remain a tracked concern, not declared harmless.
