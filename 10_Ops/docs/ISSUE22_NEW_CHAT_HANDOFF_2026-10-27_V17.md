# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V17
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V17 preserves V1–V16. The isolated tzdata + two-row normalization stage passed. The next operator action is a new read-only preflight of current Consumer/source/listener state. The preflight does not send HTTP requests and does not authorize or perform Consumer startup.

## 1. Start here
1. [Handoff V16 — no-HTTP preflight is the next stage](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V16.md)
2. [Issue #22 progress](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
3. [PR #55 bounded observation approval packet](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/4ea0d9a126784c4f10d795d527b4804dc726b229/10_Ops/docs/ISSUE22_RUNTIME_OBSERVATION_APPROVAL_PACKET_2026-10-24.md)
4. [New read-only preflight script](../scripts/Issue22-ReadOnly-Preflight-2026-10-27.ps1)

## 2. Completed stage — successful ka90005 retest
The operator's 2026-10-27 console output reported:
- `EXIT_CODE=0`; `TARGETED_RETEST_STATUS=TWO_ROW_RETEST_COMPLETE`.
- New venv only, `tzdata=2026.5`, and `ZoneInfo("Asia/Seoul")=PASS`.
- Exact pinned source HEAD `cc4d749c024caf7a659a876cbb8f28470c81b33b` and approved DB metadata passed the pre-read check.
- Row `P00101` (store sequence 1): integrity PASS, normalization PASS, 56 events.
- Row `P10102` (store sequence 4): integrity PASS, normalization PASS, 38 events.
- Totals: integrity 2/2, normalization 2/2, 94 normalized events.
- No provider/OAuth calls, Consumer/Poller operations, DB writes/copies, or network requests outside package installation.
- Freshness explicitly NOT EVALUATED; recovery remains NOT PROVEN.

Evidence folder from operator output:
`D:\\chatgpr\\Issue22-Tzdata-Verification-20261027-135447-e5e7b75d`
Files: `transcript.txt`, `timezone-probe.json`, `ka90005-retest-report.json`. Preserve them. The assistant has not independently read these local files.

## 3. Next local task — one grouped read-only preflight
The prior recorded listener check (2026-10-25 13:17 KST) was `PORT_18766_STATUS=NOT_FOUND_BY_NETSTAT`. The current state has not been checked since that point. Therefore, the next task is preflight only, not the five-GET HTTP observation.

Download [Issue22-ReadOnly-Preflight-2026-10-27.ps1](../scripts/Issue22-ReadOnly-Preflight-2026-10-27.ps1) to:
`%USERPROFILE%\\Downloads\\Issue22-ReadOnly-Preflight-2026-10-27.ps1`

Run once:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\\Downloads\\Issue22-ReadOnly-Preflight-2026-10-27.ps1"
```

The script is pinned in the doc branch at commit `6f09ffe90ab2d4835f7e79120b7b2f0a59dba83c`. GitHub content was fetched back and statically scanned: expected no-HTTP marker, listener query, route/config markers and output folder markers are present; no HTTP-client API, process/service control, deletion command, Git fetch/reset/checkout, or DB access pattern was found. **The script has not been executed or syntax-validated by Windows PowerShell in this assistant session.** Treat its local output as the actual validation evidence.

The script performs no HTTP, Provider/OAuth, Production DB reads, test runs, GitHub Actions, source/config mutation, process/service/port/PID control or repository cleanup. It reads only:
- current local branch/HEAD and the status entry counts (never prints changed paths);
- whether the known app, runner and ops config differ from local HEAD;
- boolean route/runner source markers;
- a narrow allowlist of non-secret ops-config fields;
- current TCP rows for local port 18766 and process names for owning PIDs;
- candidate consumer/PID files under the configured runtime ops folder, exposing only safe PID metadata;
- bounded, redacted lines from three previously known Issue #22 diagnostic log paths.

It writes a report to a new folder under `D:\\chatgpr\\Issue22-ReadOnly-Preflight-<runid>`. Do not clean or overwrite any existing run folders.

### Interpreting the preflight
- `EXIT_CODE=0` means the read-only inventory completed; it does not mean Consumer works or recovery passed.
- `EXIT_CODE=12` means partial/review required; preserve the report and do not automatically rerun.
- If `PORT_18766_STATUS=NO_LISTENER_OBSERVED`, do not send the five GET requests and do not start/restart Consumer.
- If a listener is observed, still do not run HTTP without separate explicit operator authorization. The PR #55 approval packet remains opt-in.

## 4. Remaining gates
- Earlier bounded capture audit: payload integrity 6/6 PASS; after the new retest, the two previously failing `ka90005` rows now also pass normalization.
- Four previously emitted `ka20001`/`ka10051` events had `source_time_quality=MISSING` / `DEGRADED`; this retest did not re-evaluate them.
- The old captures were around 88,482 seconds (~24.6 hours) old when previously audited, outside the unchanged 300-second freshness reference.
- Prior manifest: NOT_FOUND.
- Consumer HTTP 404 root cause and historical `events_rejected=198`: NOT PROVEN / unexplained absent original per-event evidence.
- Integrated recovery: NOT PROVEN. Decision eligibility: BLOCKED. Issue #22 remains OPEN.

## 5. Hard constraints
- Preserve V1–V16 and keep documentation on `docs/issue22-stepwise-plan-20261026`.
- No GitHub Actions; no `main` changes; no PR merge or retarget.
- Preserve the canonical local checkout and prior evidence.
- No HTTP, Consumer/Poller startup/shutdown, provider/OAuth, DB write/copy, cursor/checkpoint mutation, global package install, or configuration change during this preflight.
- Keep official market capture disabled, execution/order authorization false, P1–P10 unchanged, and the 300-second freshness gate unchanged.
- Historical normalization success is not proof of freshness or integrated recovery.
