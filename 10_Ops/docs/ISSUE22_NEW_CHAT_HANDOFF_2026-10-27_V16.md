# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V16
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V16 supersedes V15 as the latest checkpoint while preserving V1–V15. The isolated tzdata retest passed. The next local task is a current, read-only Consumer/source/listener preflight only. Do not send HTTP requests until the preflight is reviewed and separate explicit operator approval is provided.

## 1. Start here
1. [Handoff V15 — successful tzdata + ka90005 retest](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V15.md)
2. [Issue #22 progress](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
3. [PR #55 runtime observation approval packet](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/4ea0d9a126784c4f10d795d527b4804dc726b229/10_Ops/docs/ISSUE22_RUNTIME_OBSERVATION_APPROVAL_PACKET_2026-10-24.md)
4. [Bounded tzdata + ka90005 retest script](../scripts/Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1)

## 2. Completed task — actual operator result
On 2026-10-27, the operator ran the isolated tzdata + two-row retest script once. Console output reports:
- `EXIT_CODE=0`, `TARGETED_RETEST_STATUS=TWO_ROW_RETEST_COMPLETE`.
- Python 3.12.10 base was pinned as expected; source HEAD `cc4d749c024caf7a659a876cbb8f28470c81b33b` and approved DB metadata rechecked successfully.
- A new unique venv was created; `tzdata=2026.5` installed only there, without dependencies; system Python package changes = 0.
- `ZoneInfo("Asia/Seoul")=PASS`.
- Exactly two `ka90005` rows were read in SQLite read-only/query-only mode. `P00101`: 56 events, integrity PASS, normalization PASS. `P10102`: 38 events, integrity PASS, normalization PASS.
- Targeted totals: payload integrity 2/2 PASS, normalization 2/2 PASS, 94 normalized events; worker removed.
- No network requests outside package installation, Provider/OAuth calls, Consumer/Poller actions, or DB write/copy.
- Freshness was explicitly NOT evaluated; recovery remains NOT proven.

Evidence root from the operator console:
`D:\\chatgpr\\Issue22-Tzdata-Verification-20261027-135447-e5e7b75d`
- `transcript.txt`
- `timezone-probe.json`
- `ka90005-retest-report.json`

The assistant has not independently opened these local log/report files; the values above are transcribed from the operator's console output.

## 3. Existing runtime approval packet and current-state limitation
PR #55's pinned approval packet explicitly defines these exact one-time loopback GET routes:
- `GET /health`
- `GET /v1/capabilities`
- `GET /v1/diagnostics/market-ingest`
- `GET /v1/markets/KOSPI/snapshot`
- `GET /v1/markets/KOSDAQ/snapshot`

If later separately authorized, the packet requires origin `http://127.0.0.1:18766` only, one request per route, five-second per-request timeout, 30-second overall budget, no redirects/retries/credentials, allowlisted output only, and zero provider/OAuth, DB/config writes, or service/process/port/PID actions. If the listener is absent, skip the HTTP probe; do not start or restart Consumer. A 404 alone is not root-cause proof.

However, the packet's operator handoff addendum records the latest known local check on 2026-10-25 at 13:17 KST as `PORT_18766_STATUS=NOT_FOUND_BY_NETSTAT`. This observation is stale by the time of this handoff and does not establish present state. It does mean that a new HTTP probe must NOT be the next action without a fresh preflight.

## 4. Next single task — grouped read-only preflight (NO HTTP)
Before considering the five-GET observation, run one grouped read-only local preflight against the existing canonical checkout to record:
1. Current branch/HEAD and whether selected source files match local HEAD, without fetch/reset/checkout.
2. Counts of tracked changes and untracked entries without printing paths or changing anything; preserve the known local changes/untracked entries.
3. Current listener/TCP state for port 18766 and the existing configured Consumer PID record. Read-only inspection only; no process control.
4. Safe markers for Consumer route/runner source and ops configuration: whether the diagnostics route and optional capture-poller wiring exist; do not print whole config values or credentials.
5. Presence and bounded relevant lines from existing Consumer/Ops logs, if available, with sensitive values redacted. Do not invent explanations for missing evidence.
6. Write a report into a new unique timestamped folder under `D:\\chatgpr`, outside the repository. Preserve all older logs/runs.

Preflight hard stop rules:
- MUST NOT send HTTP requests.
- MUST NOT call Provider/OAuth or access Production DB contents.
- MUST NOT start/stop/restart Consumer/Poller, change process/port/PID/firewall/configuration, or modify the source.
- MUST NOT run tests, use GitHub Actions, fetch/reset/checkout, or clean the canonical worktree.
- MUST NOT delete or overwrite earlier evidence.
- If a check cannot be completed safely, record BLOCKED for that check and stop it.

After the preflight output is reviewed, decide whether a separate explicit authorization is appropriate for the five-GET observation. The V16 handoff itself is not that authorization.

## 5. Remaining gates
- Previous bounded capture audit: payload integrity 6/6 PASS.
- Two previously failing `ka90005` normalizations now pass; the six previously audited rows have recorded normalization 6/6 based on the earlier four plus this successful two-row retest.
- Four earlier events from `ka20001`/`ka10051` had `source_time_quality=MISSING` / `DEGRADED`; this retest did not re-evaluate or repair them.
- Historical `received_at` ages were around 88,482 seconds (~24.6 hours), outside the unchanged 300-second reference.
- Prior manifest: NOT_FOUND.
- Consumer HTTP 404 root cause: NOT PROVEN. Historical `events_rejected=198`: unexplained absent retained per-event evidence.
- Integrated recovery: NOT PROVEN. Decision eligibility: BLOCKED. Issue #22 remains OPEN.

## 6. Hard constraints
- Preserve V1–V15 and keep documentation changes on `docs/issue22-stepwise-plan-20261026`.
- No GitHub Actions, no `main` changes, and no PR merge/retarget.
- Keep PRs #52–#56 Draft/Open/Unmerged.
- Preserve canonical local checkout's known changes and all previous run evidence.
- Keep official market-capture configuration disabled and execution/order authorization false.
- Do not change the P1–P10 policy or 300-second freshness gate.
- Successful normalization of historical captures is not proof of freshness or Consumer recovery.
