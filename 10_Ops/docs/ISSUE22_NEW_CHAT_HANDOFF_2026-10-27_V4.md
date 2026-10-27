# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff v4
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED

This is an additional dated handoff preserving V1–V3. It records the operator's explicit approval for a bounded offline/read-only audit of the one metadata-verified candidate.

## 1. Read first
1. [Handoff V1](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27.md)
2. [Handoff V2](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V2.md)
3. [Handoff V3 and metadata inventory evidence](ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V3.md)
4. [Issue #22 approval and audit-bundle record](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6431140086)
5. [Read-only audit script](../scripts/Issue22-RawCapture-ReadOnlyAudit-2026-10-27.ps1)
6. [P1–P10 policy-to-code/test mapping](ISSUE22_STEPWISE_WORK_PLAN_AND_POLICY_GATE_2026-10-26.md)

## 2. Operator-approved scope
The operator explicitly approved the next bounded, offline/read-only database-content audit after the metadata inventory found one candidate. The approval covers only this exact file:

    D:\chatgpr\Issue22-BoundedProductionCapture-REUSE-v4-20261026-094952-77dd746f\raw.sqlite3

Observed metadata from operator output:
- Size: 196,608 bytes.
- Last-write UTC: 2026-10-26T00:49:58.0890270Z.
- Inventory status: CANDIDATE_FOUND_METADATA_ONLY; exit code 0.

The script rechecks this file metadata before opening it. If size or last-write time differs, it stops rather than auditing a changed candidate.

## 3. One consolidated local command
Script: [Issue22-RawCapture-ReadOnlyAudit-2026-10-27.ps1](../scripts/Issue22-RawCapture-ReadOnlyAudit-2026-10-27.ps1)
Latest script commit: 31d3fbc37eac9860b7eaf59d79f6fa6127cf137a.
Reviewed source pin: cc4d749c024caf7a659a876cbb8f28470c81b33b.
Expected pinned source checkout: D:\chatgpr\Issue22-RawCapture-NormalizerDryRun-20261025-224127-516216\source-pinned.

Save the script to Downloads and run once:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\Downloads\Issue22-RawCapture-ReadOnlyAudit-2026-10-27.ps1"

The script:
- Verifies the exact candidate DB path, expected size/last-write metadata, exact source HEAD, and clean status of the separate source-pinned checkout. It does not inspect or modify the canonical checkout.
- Opens SQLite using URI mode=ro and executes PRAGMA query_only=ON.
- Runs SQLite quick-check and schema gate.
- Verifies payload size/SHA/JSON integrity using the pinned source's helper, then invokes only the pinned pure normalize_market_capture function for the target rows.
- Reports expected market/endpoint coverage, normalization/event counts, sanitized quality-gate action counts, missing/unverified source-time counts, received-at age at audit time, and allowlisted timestamp-age aggregates found in the manifest.
- Writes JSON/TXT/transcript and its embedded worker into a new unique report directory under D:\chatgpr; it does not overwrite previous evidence.

It performs no network, Provider/Production/OAuth request, package installation, test suite rerun, Consumer/Poller start/stop, cursor selection/change, checkpoint write, configuration change, source checkout write, PR/main change, or GitHub Actions run. No raw payloads, payload hashes, capture/request IDs, credentials, or secret values are emitted into the reports.

## 4. Read the result conservatively
- Exit 0 means the structural/integrity/normalization checks completed without the audit's core failures. It does not mean market freshness or live recovery passed.
- Exit 12 means the audit completed with a structural/integrity/normalization failure or read error. Preserve the report and do not retry in the same run.
- Exit 20 means preflight/import was blocked, such as changed DB metadata, wrong/missing source pin, dirty source checkout, or unavailable pinned source.
- Preserve the run folder and all logs for every result.

Important distinctions:
- received_at age is transport-age evidence only.
- source_time absent/unverified means market freshness/decision eligibility remains UNVERIFIED/BLOCKED.
- capture_completed_at age is reported only if the exact timestamp key is present in the manifest; completed_at is summarized separately and is not relabeled.
- The 300-second freshness gate remains unchanged; the 600-second cadence/300-second gate conflict is unresolved.
- This audit does not choose a starting cursor or authorize poller/runtime use. A separate later authorization is required for any such work.

## 5. Existing evidence / safety status
- PR #57 exact-head grouped offline tests: 145 passed, 5 warnings, exit 0, already recorded; do not repeat without new evidence.
- The one-time API-only Consumer trial is already recorded; snapshots returned 404 while no capture DB and no stock/futures bridges were configured in that test mode. It did not prove recovery.
- Historical events_rejected=198 remains unexplained without original per-event evidence.
- P1–P10 policy decisions are recorded, but they are not runtime authorization.
- Keep Issue #22 OPEN; recovery stays NOT_DECLARED_OPERATOR_REVIEW_REQUIRED.
- No GitHub Actions, main update, PR merge/retarget, provider/OAuth call, Consumer/Poller lifecycle action, configuration write, DB write/copy, or cleanup of prior run folders.

## 6. Current gate
- Metadata-only inventory: PASS/RECORDED; one candidate found.
- Read-only DB-content audit: APPROVED / SCRIPT PREPARED / OPERATOR RUN PENDING.
- Freshness and source-time eligibility: NOT PROVEN; remain fail-closed.
- Integrated feed recovery/root cause: NOT PROVEN.
- Issue #22: OPEN.
- Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED.

Next chat should inspect the actual local audit output, TXT/JSON report and exit code once returned. Do not rerun the audit or perform runtime actions without a specific evidence-based reason and any separately required authorization.