# Issue #22 — Consumer Market Snapshot 404: End-to-End Evidence and Closure Plan

Last reviewed: 2026-10-20 KST

## Current project
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Project: **AI-Kiwoom-Gateway**
- Tracking item: Issue #22 (keep open until main-branch integration and final acceptance are decided)

## Confirmed operator-run end-to-end evidence
From the operator's V2 PowerShell output:
- Production read-only capture: `MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS`
- Six captures persisted across KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`; every provider `return_code=0`.
- Manifest and age validation passed; maximum captured received_at age was 0.88 seconds; 30-second freshness limit.
- `read_only=true`, `execution_enabled=false`, `direct_runtime_auto_promotion=false`.
- Previous Consumer PID 15756 was stopped by the operator-approved script. Replacement Consumer PID 3372 started on localhost:18766 with the new SQLite capture DB, max-age 30 sec, cursor 0, poll interval 1 sec.
- Health HTTP 200 / READY.
- Ingest diagnostics HTTP 200 / READ_ONLY_CAPTURE_INGEST_ENABLED.
- Poller: rows_seen=6, rows_rejected_stale=0, integrity_failures=0, cursor=6.
- Ingestor: captures_seen=6, events_ingested=6, captures_failed=0, last_error empty.
- KOSPI and KOSDAQ snapshot, bundle, and quality endpoints all returned HTTP 200.
- Final script result: `CONSUMER_DELIVERY_STATUS=PASS`.

Relevant local evidence paths:
- DB: `runtime_data/validation/issue22_market_capture_20261020_014925/raw.sqlite3`
- Manifest: `runtime_data/validation/issue22_market_capture_20261020_014925/manifest.json`
- Combined log: `09_Validation/local-runs/issue22-stage10/gateway-issue22-approved-capture-and-restart-20261020_014925.log`
- Consumer stdout/stderr: `09_Validation/local-runs/issue22-stage10/gateway-issue22-consumer-20261020_014925.stdout.log` and `gateway-issue22-consumer-20261020_014925.stderr.log`

## Source review / blocking integration gap
Reviewed repository source:
- In `main`, `09_Validation/tools/run_consumer_api.py` starts only `OpenApiFuturesConsumerBridge` and `OpenApiStockConsumerBridge`. It has no market-capture DB, max-age, cursor or poll arguments and does not create `MarketCaptureConsumerIngestor` / `SQLiteMarketCapturePoller`.
- In `issue22-market-bridge-stage5`, the test-runner adds these read-only optional arguments and starts the poller only when `--market-capture-db` is explicitly provided.
- Thus successful end-to-end delivery is proven for the explicit test-worktree runtime; the default main runner is not yet integrated with the market-capture bridge. Do not claim a persistent/main deployment fix.
- The poller docstring/source states there is no durable restart checkpoint by design, and an explicit sequence cursor is required. The verified script uses cursor 0 against a one-off six-row DB; this is a validation technique, not a durable live-stream operating design.

## Rejected candidate count
- `events_rejected=198` with `events_ingested=6`; no capture failures or integrity failures.
- Two `ka90005` capture payloads each contain 100 program-flow rows; the remaining two endpoints provide market aggregate rows for both markets. The 198 count is consistent with non-latest / non-monotonic `PROGRAM_FLOW` candidates being refused by runtime progression checks, while six aggregate/latest market events are accepted. The output does not itemize rejection reasons per candidate, so this explanation remains an inference, not a separately proven fact.
- Keep the count visible; do not relabel it as zero errors.

## Scope and safety
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- No account/order/amend/cancel endpoints.
- No Adapter restart or relogin, no route auto-promotion, no GitHub Actions.
- Do not close this issue yet. Do not alter frozen schemas, scoring, or unrelated production paths.

## Single remaining work package (no new issue/stage)
Finish the market bridge integration in the existing Issue #22/branch, then run the selected local test set and SafeOffline validation without GitHub Actions. Keep the bridge opt-in: only enable it when all explicit arguments are supplied, require a freshness age and start-after-sequence cursor, preserve localhost-only binding, and do not supply broker credentials to Consumer. Add tests for missing/invalid args and clean shutdown if needed. Do not hardcode the ephemeral validation DB path or reuse cursor 0 on an existing live DB by default. Keep durable checkpoint semantics out of scope unless already available; document the operator-supplied cursor requirement. Update this same issue with commit hash and test result. Final operator acceptance is then a single controlled Consumer-only start using the approved current capture path and an explicit cursor, not another research phase.

Completion criteria: main branch/runtime integration decision recorded; tests and SafeOffline local validation pass; approved read-only runtime check passes; issue updated with evidence. Until then, status is integration pending, despite the scoped test-runtime delivery PASS.
