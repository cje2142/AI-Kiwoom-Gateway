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


## 2026-10-22 local preflight script correction
The first grouped-preflight attempt intentionally failed closed before any tests or live changes because its default target incorrectly pointed at the primary checkout `D:\\chatgpr\\AI-Kiwoom-Gateway` with the remote docs branch/HEAD as expected identity. Operator output confirmed:
- actual primary branch: `tooling/safe-offline-local-validation-20261014`
- actual HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`
- reported tracked changes present and 19 untracked paths
- result `BLOCKED_FAIL_CLOSED`; live restart and config change both false.

No files were deleted or changed by that failed preflight. Do not use it again.

Corrected script artifact for operator review:
- `AIKG_Issue22_GroupedLocal_Preflight_v2.ps1`
- SHA-256: `4f9369c24b80166595b515355d1c022fc731642865c9c4e8b55e06d1e7bbc03b`
- targets the previously used isolated verification worktree `D:\\chatgpr\\AI-Kiwoom-Gateway-issue22-main-verify-20261021-014325`
- expects branch `validation/issue22-main-verify-20261021-014325` and HEAD `a7f46f31b32f0980ead008942174011cc0d6bd74`
- checks six reviewed source/config blob hashes before local tests and GET checks.
- does not capture Production data, read SQLite DB content, mutate configs, start/stop processes, change Git refs, or use Actions.
- if any target branch/HEAD/hash check fails, it exits fail-closed.

This replacement script has not yet been executed in Windows PowerShell. It remains an operator-run preflight artifact, not evidence of another successful test. The primary checkout’s 19 untracked paths and tracked changes must be preserved.


## 2026-10-22 grouped local preflight v2 result
The operator ran `AIKG_Issue22_GroupedLocal_Preflight_v2.ps1` and received:
- expected isolated worktree branch/HEAD matched;
- tracked worktree clean and 0 untracked paths in that worktree;
- all six expected source/config blob hashes matched;
- config safety invariants and source contracts passed;
- live Consumer health HTTP 200; KOSPI/KOSDAQ snapshot routes HTTP 404; live OpenAPI lacks `/v1/diagnostics/market-ingest`;
- Consumer focused regression: 60 passed, 1 Starlette deprecation warning;
- existing Consumer PID 21216 unchanged; live restart/config change false;
- final result `OFFLINE_PREFLIGHT_PASS_LIVE_FIX_BLOCKED_UNTIL_DURABLE_FEED_APPROVAL`, wrapper exit 0.
- Recorded Adapter listener owner PID as 4 before/after; because PID 4 is a system-owned process on Windows and is not the adapter executable identity, do not use that port PID alone as positive proof of Adapter process health. The script did not alter it.

## Sustainable live-feed design findings (source review, not implemented/enabled)
- Existing `10_Ops/scripts/run_rest_shadow_series.ps1` defaults to `rest_shadow.probe_interval_sec=600` and creates a distinct SQLite DB for each probe, so it is not currently a single live feed database for one continuously polling Consumer.
- The Consumer poller reads one SQLite DB read-only and requires a freshness gate. A one-off capture DB becomes stale and cannot provide updates after its six rows are consumed.
- The capture tool accepts an explicit `--db` and `--manifest`; the storage schema enables SQLite WAL, and store sequence values are allocated in reserved ranges. A shared-session DB mode is technically plausible but needs synthetic concurrent writer/read-only poller tests, explicit sequence handling, session manifest/cleanup rules, and failure/staleness tests before any operations use.
- Config expects 6 read-only data requests per probe. With a 300s freshness ceiling, a proposed 240s cadence would imply 15 probes/hour × 6 = 90 Production read-only data requests/hour (not including token issuance/refresh). This is a proposed arithmetic scenario only, not an approved request budget or an instruction to run.
- Therefore no repeated Production polling, no config activation, no live Consumer restart, and no auto-start are approved by this document. The next code change should be opt-in shared-feed support + offline synthetic concurrency/freshness/request-budget tests on a separate branch. Operational enablement must wait for explicit approval of source design, max request rate, duration/session lifecycle and maintenance window.
