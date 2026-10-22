# Issue #22 — bounded persistent market capture feed runner

Status: implementation draft on a dependent feature branch; not enabled, not deployed, and not a Production authorization.

## What this adds

The new opt-in CLI uses one dedicated Raw SQLite DB for the whole finite run, one session, one StorageWriter, one sequence allocator, and one TokenManager/transport. It appends new capture rows to that same DB between passes. Existing DBs are schema-checked using a read-only connection before a writable connection opens. A new DB is initialized once.

The transport wrapper allows only the official Kiwoom host, the token endpoint, and the three configured read-only market endpoints (ka90005, ka20001, ka10051). It requires HTTPS and the exact official host, and counts requests before forwarding them, so failed HTTP attempts still consume the specified budget. Non-market routes, other hosts, cleartext HTTP, non-POST calls, over-budget data requests, and over-budget token requests are rejected before network delegation. Any HTTP non-2xx result, including 429, stops the finite run immediately; this implementation does not retry or back off. The runner has a finite pass count, a hard runtime deadline, no automatic full-pass retry, an exclusive lock that prevents parallel instances, and a persisted one-hour cooldown after each completed run. It refuses to clear an existing active/stale lock automatically and fails closed if the cooldown state is malformed. This is deliberately conservative to prevent repeated invocations from multiplying the request budget. It rechecks stored payload byte length/SHA-256, timezone-aware received_at age (maximum 300 seconds, with an explicit lower cap configurable per run), monotonic sequence inside the run, and provider return_code. Any integrity, freshness, sequence or provider status failure stops the run. Manifests omit raw payloads, headers, and credentials.

## Local test only

Use the grouped offline preflight bundle linked from PR #32. The bundle does not invoke this Production runner and does not contact the provider. The offline tests use a fake transport only, including the HTTP 429 stop case.

## Future manually authorized invocation — NOT TO RUN DURING OFFLINE VALIDATION

Only after owner approval of a concrete data/token budget and an explicit separate live maintenance authorization should an operator consider a command of this form, substituting only approved numerical values:

    python 09_Validation/tools/run_market_capture_feed_bounded.py --db runtime_data/issue22_market_capture_feed/feed.sqlite3 --max-passes APPROVED_FINITE_PASS_COUNT --interval-sec APPROVED_INTERVAL --max-data-requests-per-hour APPROVED_DATA_REQUEST_CAP --max-token-requests-total APPROVED_TOKEN_REQUEST_CAP --max-runtime-sec APPROVED_RUNTIME_SECONDS --max-capture-age-sec APPROVED_MAX_AGE_SECONDS --ack-read-only-production

This is an example command template, not approval to execute it. The interval gate requires strictly more than 21600 / max-data-requests-per-hour seconds (rounded up to the next whole second) when more than one pass is requested, since each pass can burst six data requests and the cap is treated as a rolling one-hour window. Total passes must satisfy max-passes * 6 <= max-data-requests-per-hour. Token budget is separately bounded. A successful bounded feed run does not configure, start, stop, or restart the Consumer or Adapter.

## Non-goals and blockers

- The script does not change the official Ops config; consumer.market_capture.enabled must remain false until explicit review/approval.
- The script does not configure the live Consumer's DB path or sequence cursor.
- No recurring/unbounded process or background service is installed.
- Only one runner instance may execute at a time. After any completed run (PASS or incomplete), a persisted one-hour cooldown blocks a new run. After an abnormal OS-level termination, a stale lock remains and requires manual review; the script never removes a stale lock automatically.
- No request interval, request/hour quota, token quota, operating window, or runtime is approved by this file.
- Do not run with Production credentials before written budget approval; do not run this script during the offline preflight.
- Do not touch Consumer PID 21216, port 18766, Adapter port 18765, official config, old runtime DBs, or consumed-marker files.
- No Actions, merges, main changes, order/account/amend/cancel endpoints, or frozen strategy/rules changes.

## Required review

The test bundle must verify budget gates and allowlist behavior without network calls and run the existing Issue #22 focused regression tests. Before any Production use, add an explicitly authorized operational runbook for DB ownership/backup, Consumer sequence cursor start, stop/rollback, monitoring, 429/backoff, token lifecycle, and two-interval freshness proof. Issue #22 remains open until live snapshots and freshness/quality are independently verified.
