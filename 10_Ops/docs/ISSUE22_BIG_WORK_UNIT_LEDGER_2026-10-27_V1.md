# Issue #22 — Big Work Unit Ledger & Remaining Execution Plan (2026-10-27 KST)
Repository: cje2142/AI-Kiwoom-Gateway
Tracking branch: docs/issue22-stepwise-plan-20261026
Issue #22: OPEN
Operating mode: GitHub-first; one local grouped run per approved major stage; no Actions; no merge/main changes.

## Executive decision
Latest local preflight completed with EXIT_CODE=0 and reported no TCP listener on 127.0.0.1:18766. Therefore the proposed five-GET HTTP observation is skipped and Consumer must not be started/restarted to enable it. The next current deliverable is a GitHub-only acceptance/authorization packet for any future live stage. That future stage remains blocked pending explicit operator authorization and a reviewed, compatible fresh-data configuration.

## Big work unit register

### BWU-00 — Preserve repository and safety boundaries
Status: COMPLETE / ongoing invariant.
Acceptance:
- Work only on docs/issue22-stepwise-plan-20261026 for handoff/decision documentation.
- No GitHub Actions, merge, PR retarget, or main mutation.
- Preserve canonical local checkout at D:\\chatgpr\\AI-Kiwoom-Gateway, current local HEAD 090c5c8ac04bc4c7ddb7325d1df31e26abc5338f, 1 tracked-change entry and 3,162 untracked entries; preserve previous run folders/logs.
Evidence: V21 handoff and Issue #22 comment #6434475399.

### BWU-01 — Historical capture integrity and timezone normalization
Status: COMPLETE for the bounded historical rows; freshness remains NOT EVALUATED.
Acceptance/evidence:
- Previous bounded payload audit: 6/6 integrity PASS.
- The two previously failing ka90005 rows re-tested with isolated venv tzdata=2026.5: row P00101 (56 events) and P10102 (38 events); integrity 2/2 and normalization 2/2 PASS; 94 normalized events.
- No DB writes/copies or provider calls.
- Captures were approx. 88,482 seconds old at the previous audit versus the unchanged 300-second limit. Four previous ka20001/ka10051 events had source-time quality MISSING/DEGRADED; this two-row retest did not re-evaluate them.
Local evidence: D:\\chatgpr\\Issue22-Tzdata-Verification-20261027-135447-e5e7b75d; transcript and JSON reports retained.

### BWU-02 — Current-state preflight and source drift assessment
Status: COMPLETE (read-only inventory only).
Actual result:
- PREFLIGHT_STATUS=COMPLETE_READ_ONLY, EXIT_CODE=0.
- Branch tooling/safe-offline-local-validation-20261014; HEAD 090c5c8ac04bc4c7ddb7325d1df31e26abc5338f.
- App, runner and config match local HEAD.
- Diagnostics route absent in the old local app; snapshot route present.
- Runner lacks SQLiteMarketCapturePoller and --market-capture-db.
- Old local ops config has no nested consumer.market_capture section; blank marker is ABSENT, not explicit false.
- TCP fallback had zero rows/listeners: PORT_18766_STATUS=NO_LISTENER_OBSERVED.
- No HTTP/provider/DB-content access, process/service/port/PID control, source/config mutations, tests, or Actions.
Evidence folder: D:\\chatgpr\\Issue22-ReadOnly-Preflight-20261027-141957-50856; report read-only-preflight.txt.

### BWU-03 — GitHub source/PR dependency audit and candidate design review
Status: COMPLETE for GitHub metadata/source review; implementation and live operation remain unapproved.
Latest refs rechecked:
- PR #52 (Draft/Open/Unmerged): head 6f13694b61706d4b23973e2088183614921ab58a, base 27e7d2cac11ffaeb123c62f031fff922c2ac9f2a, 4 files. Recorded exact-head local offline result: 129 passed.
- PR #53 (Draft/Open/Unmerged): head 0bfae4f62baaf96134619878a8978697e0a86ab0, base PR #52 head 6f13694b61706d4b23973e2088183614921ab58a, 5 files. Recorded exact-head local offline result: 135 passed.
- PR #54 (Draft/Open/Unmerged): head 2ddd5350c58adc72b7f4c9b637426890649746d6, base PR #53 head 0bfae4f62baaf96134619878a8978697e0a86ab0, 3 files. Recorded exact-head result: 141 passed, 1 warning.
- PR #55 (Draft/Open/Unmerged): head 4ea0d9a126784c4f10d795d527b4804dc726b229, base PR #54 head 2ddd5350c58adc72b7f4c9b637426890649746d6, documentation only. Its exact packet defines five opt-in loopback GETs with 5-second per-request timeout and 30-second total budget, no redirects/retries, credentials/provider/OAuth, writes, or lifecycle actions. The packet itself authorizes no request.
- PR #56 (Draft/Open/Unmerged): head ed7ea78b59f5dcc1bf8aac8559140b5f275d2192, base PR #54 head 2ddd5350c58adc72b7f4c9b637426890649746d6, 3 files. Recorded exact-head offline result: 142 passed, 1 warning.
Interpretation:
- Historical diagnostics route 404 is strongly consistent with old runtime source lacking the route, but exact historical imported file hash is not captured.
- Historical snapshot 404 is consistent with missing in-memory market snapshots and absent market-capture poller in the older runner; exact state at every historical response is unproven.
- Candidate source cc4d749c024caf7a659a876cbb8f28470c81b33b includes diagnostics and optional market-capture poller, but its checked-in ops config leaves market capture disabled and DB path empty.
- Current missing listener means the live HTTP probe cannot run. Do not start/restart Consumer.
- Offline test results do not prove live recovery or explain historical events_rejected=198.

### BWU-04 — Future runtime acceptance and authorization packet
Status: COMPLETE — design/acceptance packet documented and fetched back from GitHub. Runtime execution remains blocked.
Deliverable required:
1. Exact source ref and independent method to establish the running process loaded that ref.
2. Explicitly reviewed READ_ONLY config; no credential values in logs.
3. A real approved Raw DB path, read-only access mode, non-backfill store_sequence start cursor and maximum input age.
4. A numerical cadence/freshness decision that respects the unchanged 300-second maximum freshness. The documented 600-second cadence is incompatible; no override flag may bypass this.
5. Official trading-session/holiday calendar, maximum duration/request ledger, OAuth token budget, 429/auth/storage-lock stop behavior, stale-input behavior, monitoring owner and alert handoff.
6. Explicit separate authorization for service startup and separate opt-in approval for the five-GET read-only observation.
7. Stop conditions: if no listener or wrong process/build, skip HTTP; never launch/restart Consumer as part of probe; no retries/redirects; exact five routes only after approval; keep output fields allowlisted and redacted.
Acceptance:
- All fields above have recorded decisions and evidence.
- No configuration change or startup is included in the design-only completion step.
- No live test or recovery declaration based only on synthetic tests.

### BWU-05 — Grouped local execution after approval
Status: BLOCKED / NOT READY.
Do not issue a local run yet. This step only becomes eligible after BWU-04 is approved and a valid current/fresh input source is independently established.
When eligible, group local work into one single operator batch against a fresh isolated worktree/clone pinned to exact refs:
- validate dependency ancestry and exact changed-file scope,
- run only still-required tests (do not rerun the already passed PR #52–#56 bundles without changed refs or a targeted finding),
- check git diff --check,
- prepare runtime only if separately approved,
- apply the exact one-time loopback probe only if separately authorized and a current listener exists,
- preserve output/logs and inspect the canonical repository HEAD/status before and after.
Do not mutate/reset/clean the canonical checkout.

### BWU-06 — Integrated recovery gate and closure
Status: BLOCKED.
Required evidence before any recovery declaration:
- running source identity matches approved ref,
- valid diagnostics route response,
- both markets’ snapshot presence and completeness,
- source timestamps and received_at freshness at or below 300 seconds,
- source-time quality resolved for applicable events,
- required manifest/persisted evidence present and consistent,
- rejection reasons interpreted from current counters only; historical events_rejected=198 remains unexplained if original per-event evidence was not retained,
- no bypass of execution/order authorization or official capture gates.
Issue #22 stays OPEN until these evidence gates pass. Historical normalization success is not proof of live recovery.

## Next single task
BWU-05 remains BLOCKED. No local commands should run until the missing approval fields are supplied and reviewed. When eligible, gather all required local validation into one grouped run against a fresh isolated clone/worktree pinned to exact refs. The current no-listener state means any HTTP probe stays skipped, and this packet grants no service-start or HTTP authorization.

## Hard guardrails
- Do not run GitHub Actions.
- Do not edit main, merge PRs #52–#56, retarget their bases, or close Issue #22.
- Do not alter official P1–P10 policies or the 300-second freshness limit.
- Keep official capture disabled and execution/order authorization false.
- Preserve all local changes/logs/reports and use the specified local root only for a future approved grouped run.