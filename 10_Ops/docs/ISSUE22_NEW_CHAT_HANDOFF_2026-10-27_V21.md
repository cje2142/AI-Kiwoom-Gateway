# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V21
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V21 preserves V1–V20. It records the successful read-only preflight, reconciles current local source/config against the intended candidate source, and captures the current Draft PR dependency/status matrix. Because no listener exists on port 18766 and runtime startup is not authorized, the next operation is NOT an HTTP probe or Consumer startup. GitHub-only design review is complete; any future live observation/startup needs separate explicit approval and an approved fresh-data configuration.

## 1. Start here
1. [Handoff V20 — read-only preflight passed, no listener](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V20.md)
2. [Issue #22 progress record](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
3. [PR #55 read-only runtime observation approval packet](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/4ea0d9a126784c4f10d795d527b4804dc726b229/10_Ops/docs/ISSUE22_RUNTIME_OBSERVATION_APPROVAL_PACKET_2026-10-24.md)
4. [Corrected read-only preflight v2](../scripts/Issue22-ReadOnly-Preflight-2026-10-27-v2.ps1)

## 2. Latest local preflight — actual operator result
On 2026-10-27, corrected v2 returned `PREFLIGHT_STATUS=COMPLETE_READ_ONLY`, `EXIT_CODE=0`.
- Repo: `D:\\chatgpr\\AI-Kiwoom-Gateway`
- Branch: `tooling/safe-offline-local-validation-20261014`
- HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`
- Local `origin/main` tracking ref: `a7f46f31b32f0980ead008942174011cc0d6bd74`; this was read locally, no fetch. Do not treat it as fresh remote/main evidence.
- Worktree counts: 1 tracked change entry, 3,162 untracked entries. No changed paths printed. Preserve all.
- app.py, runner, and ops config match local HEAD.
- Local app lacks diagnostics route marker, but contains the snapshot route marker. Local runner lacks market-capture poller and `--market-capture-db` argument markers.
- Local ops config is READ_ONLY; Consumer is configured for `127.0.0.1:18766`; execution=false; orders_authorized=false.
- The blank `OPS_CONFIG_MARKET_CAPTURE_ENABLED` output means the nested `consumer.market_capture` object is absent in this old config revision. Do not misread it as an explicit false value.
- Netstat fallback: zero TCP rows; zero listeners; `PORT_18766_STATUS=NO_LISTENER_OBSERVED`.
- Report folder: `D:\\chatgpr\\Issue22-ReadOnly-Preflight-20261027-141957-50856`
- Report: `read-only-preflight.txt`
- No HTTP/provider/DB-content access, process/service/port/PID control, source/config mutation, tests, or Actions.

## 3. Source/config gap assessment
### Historical diagnostics-route 404
The local source at exact HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f` has no `/v1/diagnostics/market-ingest` route, and it matches the local worktree. Historical Consumer logs show that route returning 404 on Oct 22/23. This is strongly consistent with an older route table/runtime revision, but no exact process-loaded source hash was captured; therefore it is not absolute process-level proof.

### Historical KOSPI/KOSDAQ snapshot 404
The local app has snapshot routes, but the older runner has no raw-market-capture ingestion/poller. A snapshot route returning 404 when the in-memory snapshot is absent is consistent with the historical symptom. This strongly supports a missing market-event-to-snapshot wiring/data-state explanation, but does not independently prove the precise in-memory state at every historical response.

### Current endpoint unavailable
The new preflight observes no TCP listener on port 18766 now. This prevents a valid current HTTP observation and does not retrospectively explain earlier 404s. Do not start/restart Consumer to make the probe possible.

### Newer candidate does not automatically fix configuration
The pinned candidate source `cc4d749c024caf7a659a876cbb8f28470c81b33b` contains the diagnostics route and optional `SQLiteMarketCapturePoller` / `--market-capture-db` runner wiring. Its checked-in ops config explicitly has market capture disabled and an empty DB path. Choosing newer code alone is insufficient; an approved, valid, sufficiently fresh input DB, explicit start-after sequence, and freshness/cadence policy would still be required.

## 4. Related Draft PRs — latest GitHub metadata rechecked
All remain Draft/Open/Unmerged. Do not merge or retarget.
- PR #52 — `6f13694b61706d4b23973e2088183614921ab58a`, base `27e7d2cac11ffaeb123c62f031fff922c2ac9f2a`, 4 files. Recorded exact-head offline result: 129 passed.
- PR #53 — `0bfae4f62baaf96134619878a8978697e0a86ab0`, base PR #52 HEAD `6f13694b61706d4b23973e2088183614921ab58a`, 5 files. Recorded exact-head offline result: 135 passed.
- PR #54 — `2ddd5350c58adc72b7f4c9b637426890649746d6`, base PR #53 HEAD `0bfae4f62baaf96134619878a8978697e0a86ab0`, 3 files. Recorded exact-head offline result: 141 passed, 1 warning.
- PR #55 — `4ea0d9a126784c4f10d795d527b4804dc726b229`, base PR #54 HEAD `2ddd5350c58adc72b7f4c9b637426890649746d6`, 1 documentation file. Approval packet is opt-in and authorizes no requests itself. Earlier attempted probe was unsuccessful/no-response; the current no-listener preflight independently confirms to skip probing now.
- PR #56 — `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`, base PR #54 HEAD `2ddd5350c58adc72b7f4c9b637426890649746d6`, 3 files. Recorded exact-head offline result: 142 passed, 1 warning.
These exact-head offline results test synthetic/local logic; they do not prove current live service availability or integrated recovery.

## 5. Decision and next gate
Current decision: `SKIP_HTTP_PROBE_NO_LISTENER`.
- Do not run the five GET routes while the listener is absent.
- Do not start/restart Consumer, change ports/PIDs/firewall, or alter runtime/config.
- Do not switch source revision or configure a Raw DB as part of this stage.
- Keep official capture disabled, execution and order authorization false, P1–P10 unchanged, and freshness limit 300 seconds.

Before any future runtime operation, a separate explicit operator approval and reviewed decision packet must specify:
1. exact intended source revision and how the running process will be proven to load it;
2. approved READ_ONLY runtime config and real Raw DB path;
3. explicit non-backfill starting `store_sequence`, positive `max_age_sec`, and data freshness evidence;
4. cadence/freshness compatibility (current policy is 300-second freshness; a 600-second cadence is incompatible and remains blocked);
5. official session/holiday calendar, request/OAuth budget, rate-limit/auth/storage-lock stop behavior, monitoring owner;
6. whether service startup is authorized, separately from the opt-in five-GET read-only observation.

No such authorization is inferred from this handoff. No HTTP observation has been run in this stage.

## 6. Remaining gates
- Historical capture payload integrity: 6/6 PASS.
- The two prior `ka90005` normalization failures now pass after isolated `tzdata=2026.5`; two rows normalized to 94 events. This is historical data, not fresh live market data.
- Four prior `ka20001`/`ka10051` events had source-time quality MISSING / DEGRADED and were not re-evaluated in the targeted retest.
- Captures were around 88,482 seconds old (~24.6 hours) at the previous audit, exceeding the 300-second reference.
- Prior manifest: NOT_FOUND.
- Current port 18766: no listener observed.
- Historical diagnostics 404 is strongly consistent with old source lacking the route; snapshot 404 is consistent with no in-memory snapshot and absent market-capture poller. Both remain short of exact process-level proof.
- Historical `events_rejected=198`: unexplained absent original per-event evidence.
- Integrated recovery: NOT PROVEN; decision eligibility: BLOCKED; Issue #22 remains OPEN.

## 7. Hard constraints
- Preserve V1–V20 and keep docs on `docs/issue22-stepwise-plan-20261026`.
- No Actions, no `main` change, no PR merge/retarget.
- Preserve canonical local checkout, the 1 tracked change/3,162 untracked entries, and all evidence folders/logs.
- No Provider/OAuth, Production DB content access, service/process lifecycle, config/port/firewall changes, DB write/copy, cursor/checkpoint mutation, cleanup, or package install.
- Keep P1–P10 and the 300-second freshness threshold unchanged.
