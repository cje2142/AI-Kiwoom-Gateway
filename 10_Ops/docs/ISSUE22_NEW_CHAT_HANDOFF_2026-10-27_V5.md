# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff V5
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

This supersedes the current checkpoint, not the previous handoff files. V1–V4 remain preserved. It records the actual operator-run, explicitly approved bounded offline/read-only audit and schedules report-only triage. The database audit returned exit code 12; freshness and recovery are not proven.

## 1. Read first
1. [Handoff V1](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27.md)
2. [Handoff V2](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V2.md)
3. [Handoff V3](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V3.md)
4. [Handoff V4 and approved audit details](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V4.md)
5. [Issue #22 audit result record](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
6. [Read-only audit script](../scripts/Issue22-RawCapture-ReadOnlyAudit-2026-10-27.ps1)
7. [New report-only triage script](../scripts/Issue22-ReadOnlyAuditReport-Triage-2026-10-27.ps1)
8. [P1–P10 policy-to-code/test mapping](ISSUE22_STEPWISE_WORK_PLAN_AND_POLICY_GATE_2026-10-26.md)

## 2. Operator-run DB audit — observed result

The operator ran the audit once. Report directory:
D:\chatgpr\Issue22-RawCapture-ReadOnlyAudit-20261027-102439-5d2eaad3

JSON report:
D:\chatgpr\Issue22-RawCapture-ReadOnlyAudit-20261027-102439-5d2eaad3\audit-report.json

TXT report:
D:\chatgpr\Issue22-RawCapture-ReadOnlyAudit-20261027-102439-5d2eaad3\audit-report.txt

Transcript:
D:\chatgpr\Issue22-RawCapture-ReadOnlyAudit-20261027-102439-5d2eaad3\transcript.txt

Recorded console output:
- Source pin: PASS; HEAD: cc4d749c024caf7a659a876cbb8f28470c81b33b; source checkout clean.
- DB metadata match: PASS; length 196,608 bytes; last write UTC 2026-10-26T00:49:58.0890270Z.
- SQLite quick-check: PASS.
- Schema: PASS.
- Manifest: NOT_FOUND; audit continued without manifest-derived timestamp-age evidence.
- Six target rows; payload integrity: 6 pass / 0 fail.
- Normalization: 4 pass / 2 fail.
- Normalized market events: 4.
- Events with missing/unverified source time: 4.
- Quality gate BLOCK action count in produced events: 0. Do not treat this as a passing freshness or policy gate; report-level decision eligibility is BLOCKED and source time remains unverified.
- Market/endpoint pairs found: 4; missing pairs: 2.
- Received-at 300-second reference: FAIL_OR_UNAVAILABLE.
- Source-time freshness: UNVERIFIED_BLOCKED.
- Decision eligibility: BLOCKED.
- Network requests: 0; Consumer/Poller actions: 0; DB opened read-only with PRAGMA query_only on.
- Python exit code and overall PowerShell exit code: 12.
- Audit status string: READ_ONLY_AUDIT_COMPLETE. This means the audit ran and produced a report; the core integrity/normalization/coverage gate did not pass.

This is not a recovery result and is not evidence that the Consumer 404 root cause is solved. Manifest absence and missing source_time evidence prohibit clearing freshness/decision gates. Do not infer an ACCEPT gate from the zero BLOCK action count; inspect the actual source-time quality counts and per-row normalizer exception types from the sanitized report.

## 3. Next approved step: report-only triage

New script:
[Issue22-ReadOnlyAuditReport-Triage-2026-10-27.ps1](../scripts/Issue22-ReadOnlyAuditReport-Triage-2026-10-27.ps1)

Commit adding this script: d977899c1c2ba8095b411c40059e6bf652c05def.

The script reads only the already-produced audit-report.json at the exact path above. It validates the expected DB path/source pin/schema marker and six row summaries, checks the audit's recorded safety flags, and prints a sanitized allowlist:
- per-row sequence, endpoint, derived market, request-context mapping status;
- payload integrity status and exception class only;
- normalization status and exception class only;
- event count, received-at age, received-at 300-second indicator, and missing/unverified source-time event count;
- aggregate source-time quality and quality action counts; missing market/endpoint pairs; freshness and decision eligibility.

It never reads the SQLite database or its payloads, does not access Git/source checkout, and performs no network/API/provider/OAuth/runtime/config/cursor/checkpoint operation. It writes no report files and emits no raw payload, payload hashes, capture/request IDs, credentials, or secret values. Its exit code 0 means report-detail extraction succeeded, NOT that the original audit passed or the decision gate cleared.

Save the GitHub script to Downloads and run it once:
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\Downloads\Issue22-ReadOnlyAuditReport-Triage-2026-10-27.ps1"

If the report-only triage succeeds, share its console output. Do not rerun the DB audit just to repeat its findings; the report already exists. Use the emitted exception classes and mapping statuses to decide whether a narrowly scoped, source-only offline investigation is justified.

## 4. Existing evidence and non-negotiable safeguards
- PR #57 grouped offline suite is already recorded: 145 passed, 5 warnings, exit 0. Do not rerun without new evidence.
- The one-time API-only Consumer trial returned snapshot 404s in a test setup with the capture DB omitted and bridges disabled; this does not prove recovery or the current root cause.
- Historical events_rejected=198 remains unexplained.
- P1–P10 are policy decisions, not runtime authorization. P1/P2 require validated provider source_time for freshness; received_at is transport-age evidence only. The 300-second gate remains unchanged. P10 recovery remains NOT_DECLARED_OPERATOR_REVIEW_REQUIRED.
- Keep Issue #22 OPEN.
- No GitHub Actions, no main change, no PR merge/retarget, no provider/production/OAuth call, no Consumer/Poller lifecycle action, no configuration write, no DB write/copy, no selection/change of cursor, no package installation, no cleanup or overwrite of prior artifacts.
- Continue to keep local work consolidated and offline/read-only. Use GitHub-only documentation changes where possible; any future runtime or provider action requires a separate bounded approval.

## 5. Current gate matrix
- Candidate metadata inventory: PASS / RECORDED.
- Approved read-only SQLite audit run: COMPLETE, but exit 12.
- SQLite structure/schema and six payload integrity checks: PASS.
- Normalization and endpoint coverage: FAIL (2 normalization failures, 2 missing market/endpoint pairs).
- Source time: UNVERIFIED/BLOCKED (4 event observations missing/unverified).
- Received-at 300-second reference: FAIL_OR_UNAVAILABLE; manifest not found.
- Recovery/root cause: NOT PROVEN.
- Decision eligibility: BLOCKED.
- Issue #22: OPEN; recovery remains NOT_DECLARED_OPERATOR_REVIEW_REQUIRED.

Next chat must start with report-only triage and not repeat the already-completed database audit.
