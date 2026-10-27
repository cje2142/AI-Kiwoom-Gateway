# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V6
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

This V6 preserves all V1–V5 handoffs and records the operator's report-only triage output plus source-level findings from pinned commit `cc4d749c024caf7a659a876cbb8f28470c81b33b`. It does not claim root cause or recovery. The next prepared step is a narrowly scoped, offline/read-only diagnosis of only the two already-audited `ka90005` rows.

## 1. Read first
1. [Handoff V1](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27.md)
2. [Handoff V4 — approved audit](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V4.md)
3. [Handoff V5 — audit exit 12 and report-only triage](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V5.md)
4. [Issue #22 triage record and next-step note](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
5. [Pinned market bridge](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py)
6. [Pinned ka90005 normalizer](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b33b/04_Core/src/ai_kiwoom_gateway/normalizer/ka90005.py)
7. [Pinned ka20001 normalizer](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b/04_Core/src/ai_kiwoom_gateway/normalizer/ka20001.py)
8. [Pinned ka10051 normalizer](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/cc4d749c024caf7a659a876cbb8f28470c81b/04_Core/src/ai_kiwoom_gateway/normalizer/ka10051.py)
9. [Focused read-only ka90005 diagnosis script](../scripts/Issue22-Ka90005-FailureDiagnosis-ReadOnly-2026-10-27.ps1)
10. [P1–P10 policy-to-code/test mapping](ISSUE22_STEPWISE_WORK_PLAN_AND_POLICY_GATE_2026-10-26.md)

## 2. Operator's report-only triage — actual output summarized

The operator ran `Issue22-ReadOnlyAuditReport-Triage-2026-10-27.ps1`. It read only the existing audit JSON; output confirms `REPORT_CONTENT_WRITTEN=NO`, `DATABASE_READ=NO`, `NETWORK_REQUESTS=0`, `CONSUMER_OR_POLLER_ACTIONS=0`, and all 8 recorded safety assertions PASS.

Report:
`D:\chatgpr\Issue22-RawCapture-ReadOnlyAudit-20261027-102439-5d2eaad3\audit-report.json`

Results:
- SQLite quick-check PASS; schema PASS; manifest NOT_FOUND.
- Raw rows: 6; payload integrity 6 PASS; normalization 4 PASS / 2 FAIL.
- Output event rows: 4. Source-time quality counts: `MISSING:4`.
- Quality actions on the four produced events: `DEGRADED:4` (not ACCEPT). Decision eligibility remains BLOCKED.
- `ka90005` store sequences 1 and 4: context-market mapping unavailable under the audit helper's generic map, normalization failed, zero events, outer exception class `MarketCaptureIngestionError`.
- `ka20001` store sequences 2 and 5: mapped KOSPI/KOSDAQ respectively, normalization PASS, one event each.
- `ka10051` store sequences 3 and 6: mapped KOSPI/KOSDAQ respectively, normalization PASS, one event each.
- All six received-at timestamps were older than the 300-second reference; ages at audit were about 88,482 seconds (roughly 24.6 hours). They are stale evidence, not current freshness.
- Missing market/endpoint pairs shown by the audit helper: `KOSDAQ:ka90005`, `KOSPI:ka90005`.
- Source-time freshness `UNVERIFIED_BLOCKED`; received-at 300-second reference `FAIL_OR_UNAVAILABLE`; decision eligibility `BLOCKED`.
- Triage exit 0 means report-detail extraction completed only. It is not an audit pass.

## 3. Pinned-source finding — do not overstate

The pinned source contains endpoint-specific request market-code conventions:
- `ka90005.py` maps `mrkt_tp` via `P00101`, `P10102`, and `P001_NX01` (among the explicitly supported values).
- `ka20001.py` and `ka10051.py` map `mrkt_tp` using `0` for KOSPI and `1` for KOSDAQ.
- The audit helper derived all market labels using only the `0`/`1` convention. Therefore, its missing-pair accounting is not trustworthy for `ka90005` until the endpoint-specific input code is checked. This is an audit-report interpretation gap, not proof of a production defect.
- The two `ka90005` rows did independently fail normalization; the exact inner exception/reason was not stored in the prior JSON. The outer type `MarketCaptureIngestionError` alone is insufficient to establish the cause.
- The pinned `ka20001.py` and `ka10051.py` intentionally emit `source_time=None` and `source_time_quality="MISSING"`. That matches the four observed events and means source-time freshness remains blocked under P1/P2. Do not treat `DEGRADED:4` as acceptance.

## 4. Next step — focused read-only diagnosis of two ka90005 rows

Script:
[Issue22-Ka90005-FailureDiagnosis-ReadOnly-2026-10-27.ps1](../scripts/Issue22-Ka90005-FailureDiagnosis-ReadOnly-2026-10-27.ps1)

Latest script commit: `58ec0188297f880b0cabb35c2dea72b48cf9b519`.

Save the script to Downloads and run once:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\Downloads\Issue22-Ka90005-FailureDiagnosis-ReadOnly-2026-10-27.ps1"
```

The script is limited to the exact database used in the approved audit. It rechecks exact DB size/last-write metadata plus the clean pinned source checkout/HEAD, opens SQLite with URI `mode=ro` and `PRAGMA query_only=ON`, selects only the two `ka90005` rows, verifies payload integrity again, and calls only the pinned pure normalizer to capture the exception cause chain. It prints:
- only allowlisted `mrkt_tp` codes (`P00101`, `P10102`, `P001_NX01`, `0`, `1`); any other value is redacted;
- whether the request date has YYYYMMDD shape and whether `amt_qty_tp` is one of the accepted values;
- payload integrity state;
- exception class names and a controlled reason category, never the original exception message or payload.

It creates no output/report files, copies no database, and performs no network/provider/OAuth/runtime/config/cursor/checkpoint action. Exit 0 means the diagnostic completed, NOT that the data passed freshness or that recovery is proven. Do not rerun the broader DB audit.

If the metadata preflight fails, preserve that result and stop; do not bypass the source pin or metadata checks.

## 5. Current gates and safeguards
- Metadata inventory: PASS / one candidate.
- Main bounded DB audit: completed, exit 12.
- SQLite/schema/payload integrity: PASS.
- Normalization: FAIL for two `ka90005` rows.
- Audit coverage labels for `ka90005`: questionable because the helper used another endpoint's market-code map; awaiting code-only diagnostic.
- Source time: MISSING for all four produced events; freshness remains UNVERIFIED/BLOCKED.
- Received-at 300-second reference: failed/unavailable; existing captures are over 24 hours old.
- Consumer 404 root cause and integrated recovery: NOT PROVEN.
- Issue #22 stays OPEN; recovery is `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`.
- No GitHub Actions, no `main` update, no PR merge/retarget, no provider/production/OAuth request, no Consumer/Poller lifecycle action, no config write, no DB write/copy, no cursor/checkpoint change, no package installation, no cleanup/overwrite of evidence folders.
