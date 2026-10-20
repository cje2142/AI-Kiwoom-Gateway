# Issue #22 — Consumer Market Snapshot 404: Consolidated Handoff

Last reviewed: 2026-10-20 KST (consolidated validation addendum)

## Project and tracking
- Project: **AI-Kiwoom-Gateway**
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Existing tracking item: [Issue #22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
- Main integration commit: recorded in the Issue #22 comment that accompanies this document.
- GitHub Actions remain prohibited; no Actions were started.

## Completed with evidence
1. **Read-only source capture:** six Production API calls (KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`) returned `return_code=0` and persisted 6 captures.
2. **Capture validation:** the manifest parsed as UTF-8 JSON; six persisted captures verified; `read_only=true`, `execution_enabled=false`, `direct_runtime_auto_promotion=false`.
3. **Implementation tests:** selected Stage 10 batch at tested implementation HEAD `a0c4464cbd67ada21bbb40251edd13dc43f99139`: `57 passed, 1 warning in 4.40s`, `PYTEST_EXIT_CODE=0`. Log: `09_Validation/local-runs/issue22-stage10/gateway-issue22-stage10-retest-20261020-004756.log`.
4. **Authorized end-to-end runtime proof:** one approved run produced a fresh capture DB; freshness max age 0.88 seconds under a 30-second gate; old Consumer PID 15756 was replaced by PID 3372 in the test worktree. Health and ingest diagnostics returned HTTP 200; poller saw 6 rows, stale rejection 0, integrity failures 0, cursor 6; ingestor accepted 6 events, captures failed 0; KOSPI/KOSDAQ snapshot, bundle, and quality endpoints all returned HTTP 200. Log: `09_Validation/local-runs/issue22-stage10/gateway-issue22-approved-capture-and-restart-20261020_014925.log`.
5. **Main source integration:** the read-only bridge, its regression test, diagnostics route, and opt-in command-line wiring are now included in `main` by the commit noted in Issue #22. Existing default Consumer behavior is preserved unless the explicit market-capture options are supplied.

## Remaining operational boundary — do not overclaim
- The poller opens the existing Raw SQLite DB in read-only mode. It does not request Production data.
- The Production capture command used for validation is a bounded one-time six-request capture. A DB created by that command will not refresh itself. Continuous delivery requires a separately approved capture producer to append current read-only captures to the DB; this handoff does not authorize an unbounded Production request loop.
- There is no durable poller restart checkpoint. The operator must supply an explicit `--market-capture-start-after-sequence`; do not assume cursor 0 is safe for an existing live DB.
- `events_rejected=198` was observed alongside 6 ingested events. This is consistent with earlier/non-monotonic intraday `PROGRAM_FLOW` rows being refused, but the log did not attribute each rejection, so retain this as an inference rather than a proven per-row diagnosis.
- This validation does not mark sources `DIRECT_RUNTIME`, promote DQ, enable orders, or prove continuous freshness after the captured DB stops receiving new rows.
- The operator-reported PID 3372 was launched from the test worktree. A later process state has not been independently checked here; do not assume that PID or its captured DB is still current.

## Single remaining work package (no new stage or issue)
Run the existing bounded selected test batch and SafeOffline local validation against the updated `main` checkout with GitHub Actions disabled; preserve the exact HEAD, command, summary, and exit codes in Issue #22. Then decide within this same work package whether an authorized continuous read-only capture writer should append to the configured DB and how sequence cursor/checkpoint operation is handled. Do not start repeated Production capture without a separately bounded approval. No Adapter restart/relogin or order/account/amend/cancel paths.

Issue #22 stays open until main-checkout local validation is recorded and the ongoing data-producer/cursor operating boundary is accepted. No further exploratory stage is needed.


## Consolidated validation addendum — 2026-10-20 KST

### Latest-main code validation
- Dedicated checkout: `D:\\chatgpr\\AI-Kiwoom-Gateway-issue22-main-validation-20261020`
- Branch: `validation/issue22-20261020-181325`
- HEAD: `96cc9978d3d50314bd5d1ed257790026145e2bdd`
- SafeOffline outcome: **PASS**.
- Launcher tests: 27 passed; focused stock regression: 5 passed.
- Full Python suite in SafeOffline: **443 passed, 1 warning**.
- Isolated Adapter x86 publish and structural self-test: **PASS**.
- Focused market bridge test `08_Tests/unit/consumer/test_market_rest_bridge.py`: **22 passed, 1 warning in 0.70s**, exit code 0.
- Log: `09_Validation/local-runs/issue22-focused-validation/market-bridge-pytest-20261020-181749.log`.
- A standalone wrapper attempt failed before test execution because this Windows PowerShell/.NET runtime lacks `[IO.Path]::GetRelativePath`; direct absolute-path pytest then passed.
- An earlier broad suite invocation showed four failures in capture-session finalization, but the later full SafeOffline test suite at the same checkout/HEAD reported 443 passing tests. Source inspection confirms `SQLiteStore.finish_session` exists in `04_Core/src/ai_kiwoom_gateway/storage/sqlite_store.py`. The initial four failures are therefore recorded as non-reproduced and not a confirmed defect.

### Remaining operational evidence — not claimed complete
Repository/code validation is complete for the current local evidence set; live shared-runtime normalization is **not complete**. The existing `main` launcher passes only Consumer bind/port, while the running Consumer previously showed no market-capture CLI flags. The poller is opt-in, read-only over a persisted capture database, and requires explicit database path, positive max age, and explicit non-negative start-after sequence.

No remaining GitHub-only source investigation is required before the next operator action. Keep all runtime work in this same Issue #22 package:
1. Collect read-only process/command-line and source/config identity evidence first. No API calls, SQLite runtime query, process changes, or Production REST requests in this first local command.
2. The operator must explicitly authorize the exact existing capture DB path, sequence cursor, max age, and whether a single bounded six-read capture is permitted. Do not guess a DB/cursor and do not use the consumed guard.
3. Only after approval, run one bounded runtime check with sanitized results for health/capabilities, KOSPI/KOSDAQ snapshot/bundle/quality, poller/ingestor diagnostics, current freshness, completeness/readiness and cursor. No continuous REST loop unless separately approved.
4. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`; do not restart/relogin/reconfigure the shared Adapter/Consumer without explicit bounded approval.

No GitHub Actions were run. Keep Issue #22 open until fresh shared-runtime endpoint and freshness evidence has been reviewed.