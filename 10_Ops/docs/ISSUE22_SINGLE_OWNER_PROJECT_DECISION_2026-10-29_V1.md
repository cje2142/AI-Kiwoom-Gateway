# Issue #22 — Single-owner project decision and next technical work plan
Date: 2026-10-29 KST
Repository: cje2142/AI-Kiwoom-Gateway
Tracking branch: docs/issue22-stepwise-plan-20261026
Status: GOVERNANCE CORRECTION / SOURCE CHANGES NOT AUTHORIZED BY THIS DOCUMENT

## 1. Corrected staffing model
The project owner confirms that the project was conceived and designed by the user and ChatGPT as the project assistant. No separate project team member, accountable source/environment owner, or independent reviewer has been identified. The recent 1/11–9/11 interview replies were project-owner statements within the chat; they are not independent attestations and must not be represented as such.

The previous workflow requiring an external source-owner packet and an independent reviewer is therefore not actionable as written in this single-owner project. This is a process mismatch, not proof of production ownership or operational control.

## 2. Why evidence gates exist — retain purpose, correct mechanism
The legitimate purpose of the old gate is to prevent:
- treating code/PR metadata as proof of what a live process loaded;
- confusing API-key possession with authorization;
- asserting read-only or capture-disabled controls without evidence;
- using live HTTP/DB/process operations without an explicitly bounded decision;
- claiming root cause or recovery from an HTTP 404 or offline tests alone.

Retain these safety and evidence-quality principles. Replace the unavailable external-owner interview with a **single-owner evidence declaration** that records only facts the project owner can substantiate, exact GitHub refs, existing artifact paths, explicit unknowns, and the selected operation scope. Mark missing runtime facts as UNKNOWN/BLOCKED rather than requiring fictional team roles. If a genuinely independent reviewer is unavailable, record “NOT AVAILABLE — single-owner project”; do not fabricate a review or mislabel self-review as independent.

## 3. Interview disposition
- Stop the 1/11–11/11 interview sequence; no more interview questions.
- The submitted answers are not an owner packet, not access authorization, and not evidence of live controls.
- Keep the 1/11–9/11 answers as chat-context only; do not duplicate their personal wording into a purported external attestation.
- Previous owner-packet request and BWU-07 checklist should be reconciled on this documentation branch; do not silently overwrite history, and do not change main.

## 4. Technical evidence already available
- Issue #22 historical evidence records repeated KOSPI/KOSDAQ snapshot 404s and an old local checkout revision differing from GitHub main; live process identity/root cause were not preserved.
- PR #56 exact tested head: ed7ea78b59f5dcc1bf8aac8559140b5f275d2192, base: 2ddd5350c58adc72b7f4c9b637426890649746d6. Recorded isolated offline test result: 142 passed, 1 warning; live probe not run. PR remains Draft/Open/Unmerged.
- Static freshness specification exists at 10_Ops/docs/ISSUE22_MARKET_FRESHNESS_HARDENING_SPEC_2026-10-29_V1.md (commit 3b92fb1e9e95180209413a40d920a1ed800bfdfa). It identifies missing <=300-second max-age enforcement in reviewed code paths, receipt-time-only freshness, lack of cached-snapshot expiry, intentional PARTIAL semantics, and that 404 alone does not prove root cause.
- These artifacts establish a static design/test baseline only. They do not prove production-loaded source, runtime flags, live 404 root cause, or recovery.

## 5. Revised work stages
### Stage A — governance correction (this record)
Documented: complete upon read-back confirmation.

### Stage B — single-owner evidence ledger (next documentation task)
Create a compact field-by-field ledger on this tracking branch with columns: claim, source ref/artifact, evidence class (static/offline/historical/live), confidence/status, unknown, next proof, and whether new permission is required. Use known SHA-pinned evidence already in GitHub. Do not ask for another interview and do not claim live evidence that is absent.

### Stage C — minimum source change proposal
Use the existing freshness hardening spec as the exact scope. Proposed engineering scope only:
1. enforce the immutable 300-second maximum at runner CLI and poller constructor;
2. define explicit timestamp/age semantics and fail-closed handling;
3. expire cached snapshots/readiness at serving boundaries;
4. preserve PARTIAL versus COMPLETE semantics;
5. add targeted offline tests for boundaries, bad/future/missing timestamps, expiry, and safety flags.
Do not add collectors, recurring jobs, provider requests, migrations, new capture paths, or unrelated refactors.

### Stage D — source change and grouped offline validation
Currently NOT AUTHORIZED under the existing Option C constraint. A separate explicit scope decision is required before editing code or running tests. If later approved, use the tracking/feature branch and isolated worktree; pin exact base/head; run only the targeted offline matrix once; preserve results; no Actions, no merge, no main edits, no service lifecycle, no HTTP/API/OAuth, and no DB content access.

### Stage E — live diagnosis/recovery
Separate and currently BLOCKED. Do not claim recovery unless running source identity and observed evidence are independently supported. Do not start/restart Consumer merely to make a probe possible. Keep Issue #22 OPEN until actual acceptance evidence exists.

## 6. Protected conditions
No GitHub Actions; no main edits, PR merge/retarget/state changes, or Issue closure. Preserve canonical local checkout D:\\chatgpr\\AI-Kiwoom-Gateway and its tracked/untracked state/logs. Keep READ_ONLY, execution_enabled=false, orders_authorized=false, capture disabled, and max freshness ceiling 300 seconds. The existing 600-second cadence remains incompatible; 240 seconds remains unapproved.

## 7. Current decision
- External-owner interview path: NOT APPLICABLE / REPLACED by a single-owner evidence model.
- Evidence ledger: next documentation deliverable.
- Source implementation: NOT AUTHORIZED under current constraint.
- Live runtime identity / 404 root cause / end-to-end recovery: NOT PROVEN.
- Issue #22: OPEN.
