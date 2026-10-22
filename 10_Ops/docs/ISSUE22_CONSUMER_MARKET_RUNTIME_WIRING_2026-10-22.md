# Issue #22 — Consumer market runtime wiring and one-pass local validation

Date: 2026-10-22 (KST)
Repository: cje2142/AI-Kiwoom-Gateway
Branch: fix/issue22-consumer-market-runtime-wiring-20261022
Status: source investigation complete; local live-process action intentionally not performed.

## Evidence collected

- Existing live Consumer, PID 21216, listens on 127.0.0.1:18766, started 2026-10-22 09:21:52.
- Live process entry script: `D:\\chatgpr\\AI-Kiwoom-Gateway\\09_Validation\\tools\\run_consumer_api.py`.
- Live command line does not contain `--market-capture-db`.
- `GET /health` returns HTTP 200.
- `GET /v1/markets/KOSPI/snapshot` and KOSDAQ counterpart return HTTP 404.
- Live `/openapi.json` has the market snapshot route but lacks `/v1/diagnostics/market-ingest`.
- Main source has `/v1/diagnostics/market-ingest` in `04_Core/src/ai_kiwoom_gateway/consumer/app.py`.
- Main runner `09_Validation/tools/run_consumer_api.py` supports optional `--market-capture-db`, `--market-capture-max-age-sec`, `--market-capture-start-after-sequence`, and `--market-capture-poll-sec`.
- Main operations config currently disables this integration: `consumer.market_capture.enabled=false` and empty database path. This config must not be changed automatically.
- Isolated validation on 2026-10-22 succeeded once with a freshly captured DB: regression 446 passed, one warning; 6/6 Production read-only captures persisted/verified within 300 seconds; separate localhost Consumer port 18767 returned 200 for health, KOSPI/KOSDAQ snapshots, quality and bundle routes; both bundles DEGRADED (expected due to partial source verification); the test-owned process exited successfully.
- The live process remains unchanged and the issue remains open.

## Diagnosis

The current operational invocation is not wired to persisted market-capture ingestion. The evidence does not prove the exact historical reason for the missing route (runtime-loaded code may differ from current main), but absence of the capture argument and the missing OpenAPI diagnostic route are consistent with the old checkout/invocation. Do not claim that the production issue is fixed.

## Safety requirements for local validation

- No GitHub Actions.
- Do not alter main, merge any PR, reset/clean/switch the primary checkout, or change frozen schemas/weights.
- Do not stop/restart/reconfigure the existing Adapter on 18765 or Consumer on 18766 unless the operator explicitly authorizes a dedicated production reconnect.
- Never read/write through the capture poller to an account/order/execution endpoint; only the three read-only endpoints ka90005, ka20001, ka10051 are in scope.
- Never print credentials; accept only hidden interactive credential input for capture. Do not persist credentials or logs containing credentials.
- Do not inspect any consumed-marker files or query old SQLite DB content ad hoc. Use only the explicitly new capture DB with the approved application logic in SQLite read-only mode.
- Maximum capture freshness is 300 seconds; refuse launch if stale. Do not auto-retry Production capture.
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- The official ops config remains disabled until a separately reviewed persistent data-source contract exists. A transient capture DB alone is not a permanent production feed.

## One grouped local execution plan

One operator-run PowerShell script should be prepared/run only after source/branch audit passes. It must group every local action and fail closed:
1. Assert repository path, branch, HEAD and expected source blob hashes; ensure tracked worktree clean without cleaning/resetting.
2. Run local unit/integration regression suite only; do not run GitHub Actions.
3. Run exactly one bounded Production read-only capture, only in an approved time window, only ka90005/ka20001/ka10051 x KOSPI/KOSDAQ; hidden credentials, no retry.
4. Immediately validate manifest JSON, safety flags, six exact combinations, persistence, return codes, unique sequences 1-6, hashes, sizes, timestamps, DB path, and freshness <=300 seconds. Wrapper must not directly query DB contents.
5. Start an isolated localhost shadow process on a verified free port (prefer 18767) using only the new capture DB, cursor 0, max age 300, poll 1.0; never touch existing ports/processes.
6. Verify diagnostics cursor >=6, rows_seen >=6, zero stale/integrity failures, both snapshots/quality/bundles HTTP 200, expected 3 event types per market, component completeness, freshness, and readiness. Record rejected event count but do not silently mark it as a fatal cause without reason-specific evidence.
7. Stop only the process object started by this script; restore environment; preserve sanitized stdout/stderr; ensure 18766/18765 PIDs unchanged.
8. Report PASS only for shadow validation. This alone is not production recovery.

## Completion gates

- [x] New capture and Shadow Consumer run passed once on 2026-10-22.
- [x] Live Consumer process identity and route discrepancy confirmed.
- [x] Current main already contains optional market capture wiring; ops config remains deliberately disabled.
- [ ] Review a sustainable, audited fresh-data feed design; do not treat a single capture DB as a durable feed.
- [ ] Operator decision on a controlled live Consumer maintenance window and approved persistent feed.
- [ ] Only after approval: run one grouped local deployment/reconnect validation. Do not use `restart_consumer.ps1` blindly because it terminates and relaunches the shared process without market-capture arguments in current config.
- [ ] Final live GET verification of both market snapshots with appropriate freshness/quality.
- [ ] Close Issue #22 only after live runtime verification passes and evidence is recorded.

## Exact live evidence

- Consumer PID: 21216
- Consumer start time: 2026-10-22 09:21:52 local
- Entry script: D:\\chatgpr\\AI-Kiwoom-Gateway\\09_Validation\\tools\\run_consumer_api.py
- `--market-capture-db` present: false
- `/health`: 200
- KOSPI snapshot: 404
- KOSDAQ snapshot: 404
- `/v1/diagnostics/market-ingest` in live OpenAPI: false
- Main source contains `/v1/diagnostics/market-ingest`: true

No production process, repository configuration, main branch, or PR was changed during this investigation.
