# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V20
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V20 preserves V1–V19. The corrected, separate-name preflight v2 executed successfully on the operator's Windows machine with `EXIT_CODE=0`. Current evidence says no listener is present on port 18766, so the PR #55 five-GET HTTP observation is NOT to be run. The next step is GitHub-only source/config gap review and an explicit decision packet; no Consumer startup or config mutation is authorized by this handoff.

## 1. Start here
1. [Handoff V19 — new v2 filename](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V19.md)
2. [Issue #22 progress](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
3. [PR #55 bounded runtime observation approval packet](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/4ea0d9a126784c4f10d795d527b4804dc726b229/10_Ops/docs/ISSUE22_RUNTIME_OBSERVATION_APPROVAL_PACKET_2026-10-24.md)
4. [Corrected preflight v2 script](../scripts/Issue22-ReadOnly-Preflight-2026-10-27-v2.ps1)

## 2. Actual operator preflight result (2026-10-27 KST)
The operator ran the v2 script:
- `PREFLIGHT_STATUS=COMPLETE_READ_ONLY`, `EXIT_CODE=0`.
- `HTTP_REQUESTS=0`, Provider/OAuth calls = 0, Production DB content access = 0, process/service/port/PID control = 0, source/config mutation = 0, tests/GitHub Actions = 0.
- Repo root: `D:\\chatgpr\\AI-Kiwoom-Gateway`.
- Local branch: `tooling/safe-offline-local-validation-20261014`.
- Local HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`.
- Existing local remote-tracking `origin/main` ref: `a7f46f31b32f0980ead008942174011cc0d6bd74`. No fetch was done; do not interpret this as a fresh remote/main observation.
- Worktree inventory: 1 tracked change entry and 3,162 untracked entries. Changed paths were not printed. Preserve all of them.
- The app, runner, and ops config all reported `MATCHES_HEAD` (no local delta in those three files).

## 3. Source/runtime/config evidence
### Local pinned checkout at `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`
- Consumer app: diagnostics route marker `/v1/diagnostics/market-ingest` absent; snapshot route marker present; market-snapshot reference present.
- Consumer runner: localhost/port 18766 markers present, but no `SQLiteMarketCapturePoller` marker and no `--market-capture-db` argument marker.
- The versioned local ops config reads as `READ_ONLY`, Consumer enabled, bind `127.0.0.1`, port `18766`, runner `09_Validation/tools/run_consumer_api.py`; execution disabled; orders unauthorized.
- `OPS_CONFIG_MARKET_CAPTURE_ENABLED` printed blank and DB path configured printed false because this old config revision does not contain the nested `consumer.market_capture` section at all. Treat that field as absent/unset, not as a proved explicit false setting.
- GitHub file fetches at this exact local HEAD independently agree: app blob SHA `4d3882ea45c93bf0888ac24416f9be67ec889332`, runner blob SHA `f1b35ee269d83d95a2d3e1d829c216e6ac716f52`, config blob SHA `fb49849357f429523dee0d85640b51689b9db94c`.

### Current candidate source pin `cc4d749c024caf7a659a876cbb8f28470c81b33b`
Earlier GitHub-only source inspection established that the candidate app contains the diagnostics route and the runner has optional `SQLiteMarketCapturePoller` wiring and a `--market-capture-db` argument. Its checked-in ops config explicitly leaves `consumer.market_capture.enabled=false` and its DB path empty. Therefore, merely choosing the newer source is not sufficient to produce market snapshots; the capture DB path/cursor/freshness policy and runtime config need separate review and authorization. Do not edit the config or use the historical stale DB for a live snapshot without approval.

## 4. Current listener state
- TCP query succeeded using `netstat_fallback`.
- `TCP_ROW_COUNT=0`.
- `PORT_18766_LISTENER_COUNT=0`.
- `PORT_18766_STATUS=NO_LISTENER_OBSERVED`.
- Ops-root candidate file count was 1; the listed candidate was `consumer_exitcode_check.ps1` (not a PID record).
- Three known historical diagnostic logs were found and their metadata/counts read; log content was not printed.
- New report root: `D:\\chatgpr\\Issue22-ReadOnly-Preflight-20261027-141957-50856`.
- Report: `D:\\chatgpr\\Issue22-ReadOnly-Preflight-20261027-141957-50856\\read-only-preflight.txt`.

Because no listener was observed, **do not run the five-GET HTTP probe and do not start/restart Consumer**. This establishes current endpoint unavailability at the time of this check, not the historical cause of the October 15–23 HTTP 404s.

## 5. Next step — GitHub-only decision packet review
Do not request another local run yet. First, document the source/config gap and compare the already recorded PR #52–#56 evidence and pinned intended candidate:
1. Separate historical failure modes: (a) diagnostics-route 404 consistent with old runtime route table/source revision; (b) snapshot 404 consistent with missing in-memory snapshot because the older runner has no market-capture ingestion. Treat both as strong hypotheses, not conclusive proof of the historical process import path.
2. Keep the current no-listener finding separate: it explains why no present-time HTTP observation is possible, but it does not retroactively explain historical 404 responses.
3. Specify the missing decisions needed before any future local runtime stage: exact candidate source ref, approved read-only config, real and sufficiently fresh Raw DB path, explicit non-backfill starting sequence, freshness/cadence compatibility, market/session calendar, request/OAuth budget, stop policy, and separate operator authorization for service startup and any GET probe.
4. Keep the official capture path disabled and execution/order authorization false until those decisions are separately approved.
5. Only after the review and explicit approval may a new grouped local plan be prepared. The five-GET observation remains opt-in and must be skipped if no listener is present.

## 6. Remaining gates
- Historical bounded capture payload integrity: 6/6 pass.
- The two previously failing `ka90005` rows now both pass integrity and normalization; the 94 normalized events are from historical captures.
- The four prior `ka20001`/`ka10051` events had `source_time_quality=MISSING` / `DEGRADED`; not re-evaluated by the targeted retest.
- Prior captures were around 88,482 seconds old (~24.6 hours), exceeding the unchanged 300-second freshness reference.
- Prior manifest: NOT_FOUND.
- Current Consumer port 18766: no listener observed.
- Consumer HTTP 404 historical root cause: not conclusively proven.
- Historical `events_rejected=198`: unexplained absent retained per-event evidence.
- Integrated recovery: NOT PROVEN; decision eligibility: BLOCKED; Issue #22: OPEN.

## 7. Hard constraints
- Preserve V1–V19 and keep documentation on `docs/issue22-stepwise-plan-20261026`.
- No GitHub Actions, no `main` changes, no PR merge or retarget.
- Preserve the canonical local checkout, its 1 tracked change/3,162 untracked entries, and all existing run/log folders.
- No provider/OAuth, Production DB content access, Consumer/Poller start/stop/restart, port/firewall/config changes, database write/copy, cursor/checkpoint mutation or cleanup.
- No policy P1–P10 changes; the 300-second freshness gate remains unchanged.
- Successful normalization of historical captures is not proof of current freshness or integrated recovery.
