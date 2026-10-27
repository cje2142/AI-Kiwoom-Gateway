# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V15
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

V15 supersedes V14 as the latest checkpoint. V1–V14 are preserved. This checkpoint records the operator's successful isolated timezone install and bounded two-row ka90005 retest. It does NOT declare Consumer HTTP 404 recovery.

## 1. Start here
1. [Handoff V14](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V14.md)
2. [Issue #22 progress and runtime evidence](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
3. [Consolidated tzdata + ka90005 retest script](../scripts/Issue22-Tzdata-RepairAndKa90005-Retest-2026-10-27.ps1)
4. Pinned source revision: `cc4d749c024caf7a659a876cbb8f28470c81b33b`

## 2. Completed local task — operator console evidence
The operator ran the consolidated PowerShell script once on 2026-10-27. Console output supplied in this handoff reports:

- Script: `ISOLATED_TZDATA_REPAIR_AND_TWO_ROW_RETEST`
- Base Python: Python 3.12.10 at the expected executable path.
- Pinned source HEAD: `cc4d749c024caf7a659a876cbb8f28470c81b33b`.
- Approved DB precheck: 196,608 bytes and last-write UTC `2026-10-26T00:49:58.0890270Z`.
- New unique run root: `D:\\chatgpr\\Issue22-Tzdata-Verification-20261027-135447-e5e7b75d`.
- New venv created successfully.
- `tzdata` version `2026.5` installed only in the new venv, with no dependencies; system Python package changes = 0.
- Same venv imported tzdata and `ZoneInfo("Asia/Seoul")` passed despite `ZONEINFO_TZPATH_ENTRY_COUNT=0`.
- Metadata and pinned source recheck passed before DB access.
- Exactly two `ka90005` rows found and tested:
  - store sequence 1, market code `P00101`: payload integrity PASS, normalization PASS, 56 events, no error.
  - store sequence 4, market code `P10102`: payload integrity PASS, normalization PASS, 38 events, no error.
- Targeted result: payload integrity 2 PASS / 0 FAIL; normalization 2 PASS / 0 FAIL; 94 normalized events total.
- Reported event source-time quality counts for these outputs: `{"DERIVED_DATE": 94}`. This is not itself a freshness approval or proof that all prior missing-source-time gates are cleared.
- `FRESHNESS_DECISION=NOT_EVALUATED_BY_THIS_TARGETED_RETEST`.
- `RECOVERY_DECISION=NOT_PROVEN`.
- Network requests outside package install = 0; worker network requests = 0; Provider/OAuth calls = 0; Consumer/Poller actions = 0; DB write/copy = 0; transient worker removed.
- `TARGETED_RETEST_STATUS=TWO_ROW_RETEST_COMPLETE`; `EXIT_CODE=0`.

Operator-reported evidence paths (preserve; do not delete):
- Run root: `D:\\chatgpr\\Issue22-Tzdata-Verification-20261027-135447-e5e7b75d`
- Transcript: `D:\\chatgpr\\Issue22-Tzdata-Verification-20261027-135447-e5e7b75d\\transcript.txt`
- Timezone probe: `D:\\chatgpr\\Issue22-Tzdata-Verification-20261027-135447-e5e7b75d\\timezone-probe.json`
- Targeted report: `D:\\chatgpr\\Issue22-Tzdata-Verification-20261027-135447-e5e7b75d\\ka90005-retest-report.json`

The logs/reports were not independently read by the assistant; the results above are transcribed from the operator's console output.

## 3. Updated evidence matrix
- Earlier bounded six-row raw capture audit: payload integrity 6/6 PASS.
- Earlier normalization: 4/6 PASS; two `ka90005` rows failed due to missing timezone data.
- New isolated retest: those two `ka90005` rows now pass payload integrity 2/2 and normalization 2/2.
- Therefore, the six previously audited rows have recorded payload integrity 6/6 and normalization 6/6 after the targeted retest, based on the two prior audit results plus this operator run.
- The four previously emitted events from `ka20001` and `ka10051` still had `source_time_quality=MISSING` and quality gate `DEGRADED` in the earlier audit; the targeted retest does not repair or re-evaluate them.
- The captures were approximately 88,482 seconds old (~24.6 hours) when previously audited, far beyond the unchanged 300-second reference.
- Manifest remained NOT_FOUND in the prior audit.
- Consumer HTTP 404 root cause: NOT PROVEN.
- Integrated recovery: NOT PROVEN.
- Decision eligibility: BLOCKED.
- Issue #22: OPEN.
- Recovery: `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`.

## 4. Next work — do not combine unrelated gates
### Next stage A: one-time loopback HTTP observation, authorization still required
Issue evidence describes an opt-in observation against the existing Consumer at `127.0.0.1:18766`, limited to five GETs:
1. `/health`
2. `/v1/capabilities`
3. `/v1/diagnostics/market-ingest`
4. KOSPI snapshot route
5. KOSDAQ snapshot route

The relevant PR #55 approval packet sets a per-request 5-second timeout, 30-second overall budget, no redirects/retries, no credentials, no provider/OAuth, no DB/config writes, and no process/service/port/PID changes. Use only the exact route paths and allowlisted response fields already documented by that packet; do not invent route names or payload fields. This is opt-in: this V15 checkpoint is NOT authorization by itself to execute the probe. Do not start/restart Consumer if the port is unavailable. If authorization is not explicit, keep the task at preparation/documentation only.

After an authorized observation, record exact HTTP statuses, sanitized diagnostic reason counters, snapshot presence/completeness/timestamps, and freshness evidence. HTTP 404 alone is not root-cause proof. If original per-event evidence for `events_rejected=198` was not retained, continue to label it historically unexplained.

### Next stage B: integrated gate review after runtime observation
Re-evaluate source-time quality, 300-second freshness, manifest/evidence completeness, snapshot contract, and decision eligibility. Do not claim integrated recovery unless every applicable gate has evidence.

Do NOT enable capture or schedule recurring collectors until a real Raw DB path, explicit starting cursor, compatible freshness/cadence policy, approved session/holiday calendar, OAuth/request budget, storage/rate-limit stop policy, monitoring ownership, and separate live-operation authorization are explicitly reviewed.

## 5. Hard constraints
- Keep documentation changes on `docs/issue22-stepwise-plan-20261026`; preserve V1–V14.
- No GitHub Actions.
- No `main` changes, PR merge or retarget.
- Do not clean/reset/modify the canonical local checkout or delete previous evidence/run folders.
- No Consumer/Poller process lifecycle action, port/PID/firewall/config change during the next observation.
- No provider/OAuth calls, Production DB access, credential logging, DB writes/copies, cursor/checkpoint mutation or package installation outside the isolated venv.
- Do not change P1–P10 policy or the 300-second freshness gate.
- Keep execution and order authorization false and official market-capture configuration disabled.
- Successful normalization of historical data is not evidence of freshness or Consumer recovery.
