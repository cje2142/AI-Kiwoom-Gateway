# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff v2
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

This is an additional handoff version. It supersedes the *next-action instructions* in the original 2026-10-27 handoff only; earlier records remain preserved and linked.

## 1. Read first
1. [Original handoff 2026-10-27](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27.md)
2. [Issue #22 timeline](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
3. [P1–P10 Stage 7 policy-to-code/test mapping](ISSUE22_STEPWISE_WORK_PLAN_AND_POLICY_GATE_2026-10-26.md)
4. [Bounded Raw capture metadata inventory script](../scripts/Issue22-RawCapture-MetadataInventory-2026-10-27.ps1)
5. [Inventory preparation comment](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6430151332)

## 2. Corrected state — PR #57 offline validation already completed
PR #57 exact HEAD: \`4fedf5ae0f31824c2015cac4400dcec65c3c9df5\`; Draft/Open/Unmerged.
Recorded grouped offline result: 145 passed, 5 warnings, 4.51 seconds, pytest exit code 0; isolated clone clean. See [PR #57 validation comment](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/57#issuecomment-6394330041). Do not rerun the unchanged suite without new evidence.

The separately authorized one-time API-only Consumer trial is also complete and recorded:
- \`/health\`, \`/v1/capabilities\`, and \`/v1/diagnostics/market-ingest\`: HTTP 200.
- KOSPI and KOSDAQ snapshot routes: HTTP 404.
- Zero observed market events; no market bundle or snapshot.
- OpenAPI bridges disabled and capture DB omitted, so these outcomes are consistent with the API-only diagnostic setup and do not prove recovery.
See [Issue #22 runtime evidence](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6394382229).

## 3. Current next action — one bounded metadata-only inventory
The next step is *not* an offline test rerun or another live probe. Run the newly saved PowerShell inventory once to locate any \`raw.sqlite3\` file beneath only the two previously documented roots:
- \`D:\\\\chatgpr\\\\Issue22-BoundedProductionCapture-REUSE-v4-20261026-094952-77dd746f\`
- \`D:\\\\chatgpr\\\\Issue22-PostCaptureReview-20261026-103627-69b0c91e\`

Script commit: \`79805d5fc03429c730bafe31907b5dea2721423d\`
Script blob: \`b23268867df9e6e479868eda20ffb73d53efb31f\`
Path: \`10_Ops/scripts/Issue22-RawCapture-MetadataInventory-2026-10-27.ps1\`

Save the script to Downloads, then run once:
\`\`\`powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\\Downloads\\Issue22-RawCapture-MetadataInventory-2026-10-27.ps1"
\`\`\`

Expected evidence: status, root inventory, any candidate's resolved path/size/creation time/last-write time, and a unique TXT/JSON/transcript report under \`D:\\\\chatgpr\`. Only report metadata is collected. The script is designed not to open SQLite, read file contents, compute hashes, copy DB files, send network requests, scan outside the two fixed roots, traverse reparse-point directories, alter config, touch the canonical checkout, or manage services.

Interpretation:
- \`CANDIDATE_FOUND_METADATA_ONLY\`: preserve and return report paths; STOP before DB content/schema/cursor inspection.
- \`NO_CANDIDATE_IN_DOCUMENTED_ROOTS\`: do not guess paths or broaden the search.
- \`BLOCKED_INVENTORY_INCOMPLETE\` / \`BLOCKED_SCRIPT_ERROR\`: retain logs and report; no automatic retry.
- \`MULTIPLE_CANDIDATES_REVIEW_REQUIRED\`: do not select a DB based only on its name.

The script was committed and re-fetched from GitHub, but its Windows runtime has not been executed or verified by this session. Do not claim local success until the operator returns its actual output and exit code.

## 4. Policy, source, and runtime blockers remain
- P1–P10 decisions recorded complete; these are policy decisions, not runtime authorization.
- Missing/unverified provider \`source_time\` remains UNVERIFIED/BLOCKED for market-decision freshness. Never substitute receive/capture/request/audit time.
- Preserve the 300-second freshness gate. The 600-second cadence / 300-second gate conflict remains unresolved.
- Last policy-to-code review found \`RECEIVED_AT_AGE_ONLY\` on a candidate freshness path and cursor advancement after explicit rejection; do not treat these as resolved.
- The historical \`events_rejected=198\` is still unexplained without per-event evidence.
- No SQLite content read or poller trial is authorized by metadata inventory. Any such action needs separate explicit approval.
- Do not perform Provider/Production/OAuth calls, Consumer/Poller lifecycle actions, config writes, Actions, main edits, PR merges/retargets, or a recovery declaration.

## 5. Canonical local checkout — preserve
Specified checkout: \`D:\\\\chatgpr\\\\AI-Kiwoom-Gateway\`.
Last operator-confirmed state (not freshly measured here): branch \`tooling/safe-offline-local-validation-20261014\`, HEAD \`090c5c8ac04bc4c7ddb7325d1df31e26abc5338f\`, one tracked dirty line and 3,162 untracked entries. Do not fetch, test, switch refs, clean, reset, enumerate/delete untracked paths, or modify this checkout.

## 6. Current gate
Policy interviews: COMPLETE/RECORDED.
PR #57 offline validation: PASS/RECORDED.
API-only Consumer trial: EXECUTED/RECORDED; market snapshots remain absent in that API-only configuration.
Raw DB metadata inventory: PREPARED, LOCAL RUN PENDING.
Integrated feed recovery/root cause: NOT PROVEN.
Issue #22: OPEN.
Recovery: \`NOT_DECLARED_OPERATOR_REVIEW_REQUIRED\`.

Next chat should review the operator's single metadata-inventory result, not repeat completed PR #57 tests or the one-use Consumer trial.