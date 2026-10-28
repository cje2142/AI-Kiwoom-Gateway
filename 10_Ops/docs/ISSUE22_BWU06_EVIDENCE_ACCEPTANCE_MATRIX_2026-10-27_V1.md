# Issue #22 — BWU-06 Evidence Acceptance Matrix (2026-10-27 KST)

Status: GitHub-only acceptance design; **not runtime authorization and not a recovery declaration**.
Repository: `cje2142/AI-Kiwoom-Gateway`
Tracking branch: `docs/issue22-stepwise-plan-20261026`
Issue #22 remains OPEN.

## Purpose
Make BWU-06 pass/fail adjudication deterministic after BWU-05 prerequisites and authorizations are satisfied. This document records acceptance rules only; it does not perform local or live observations.

## Evidence acceptance matrix

| Gate | Required evidence | PASS condition | Fail / stop condition |
|---|---|---|---|
| E1 — Source identity | Approved source SHA, config hash, and independent runtime build identity | Exact runtime identity matches the approved SHA/config | Any ambiguity, old build, unpinned ref, or mismatch → BLOCK |
| E2 — Safe execution posture | Reviewed config evidence | `READ_ONLY`; `execution_enabled=false`; `orders_authorized=false`; capture disabled unless separately approved | Any unexpected write/execution permission → STOP |
| E3 — Runtime listener / observation | Fresh preflight and separate explicit probe approval | Listener was already present before probe; exact approved endpoint and time budget used | No listener, wrong process, approval missing, or redirect/retry attempted → SKIP/STOP; do not start/restart Consumer |
| E4 — Diagnostics endpoint | Allowlisted diagnostics response and bounded log | Valid response from E1-approved runtime; fixed vocabulary only, no unexpected nested keys/secrets | 404/invalid schema/identity uncertainty/leak → FAIL; HTTP status alone is not root cause |
| E5 — KOSPI snapshot | Snapshot status, completeness/component status, source timestamp, received_at | Snapshot present and complete; applicable timestamps <=300 seconds; required source-time quality resolved | Missing/incomplete/stale/missing-required time quality → BLOCK |
| E6 — KOSDAQ snapshot | Same evidence categories as E5 | Snapshot present and complete; applicable timestamps <=300 seconds; required source-time quality resolved | Missing/incomplete/stale/missing-required time quality → BLOCK |
| E7 — Capture input/cursor | Approved Raw DB metadata, source provenance, explicit start cursor, read-only access proof | Path/schema/metadata approved; no implicit historical backfill; no copy/write | Missing path, invalid schema, unclear cursor, or write access → BLOCK |
| E8 — Freshness/cadence | source timestamp semantics, received_at semantics, max age, cadence, session calendar and rate/token budget | A reviewed design demonstrates the unchanged 300-second freshness constraint is met under allowed operating windows | 600-second cadence vs 300-second ceiling remains incompatible; 240 seconds is only an unapproved proposal; any numerical gap → BLOCK |
| E9 — Persistence/manifest | Required manifest and persisted evidence, sequence coverage, consistency checks | Evidence is present and consistent for the approved bounded run | Missing manifest, sequence gaps, conflict or unexplained persistence failure → FAIL/BLOCK |
| E10 — Rejection accounting | Current-run reason counters and retained per-event evidence where available | Current-run counters interpreted from the current bounded run; scope and uncertainty explicit | Do not infer historical causes from aggregate counts; historical `events_rejected=198` remains unexplained without original per-event evidence |
| E11 — Operational stop controls | Request/OAuth budgets, 429/auth/storage-lock behavior, stale-data fail-closed behavior, monitoring owner and runbook | Each decision is explicit, reviewed and observed in approved scope | Missing limit/owner/stop behavior or credential leakage → BLOCK/STOP |
| E12 — Repository integrity | Before/after canonical HEAD/status evidence and isolated-run transcript | Canonical checkout unchanged; approved isolated refs and changed-file scope match plan; logs retained | Any unintended canonical mutation or untracked/log loss → STOP and preserve evidence |

## Final adjudication rules
- **PASS / recovery proven** only if E1–E12 all pass within the authorized scope, with no waived gate.
- **PARTIAL** if offline tests, historical normalization, or a subset of runtime observations pass but any required gate remains unproven.
- **BLOCKED** when authorization, source identity, valid input, compatible freshness/cadence or required evidence is absent.
- **FAIL** for a direct violation, invalid/missing required data after an authorized observation, unsafe config, stale snapshot, unexpected write/execution capability, or evidence-integrity failure.
- HTTP 404 is an observation, not root-cause attribution. Never claim the historical `events_rejected=198` cause without retained original per-event evidence.
- Keep Issue #22 OPEN until all required gates pass and the evidence is reviewed.

## Current known disposition (from previously recorded evidence)
- No listener was observed on `127.0.0.1:18766`; no current HTTP probe is authorized or appropriate.
- Runtime source identity, approved Raw DB path and explicit cursor are not approved.
- Existing 600-second cadence conflicts with the unchanged 300-second maximum freshness. The 240-second suggestion is not approved.
- Previous bounded historical timezone normalization for two `ka90005` rows passed; freshness was explicitly NOT EVALUATED.
- PR #52–#56 are recorded as Draft/Open/Unmerged; their prior offline test results are not live recovery proof.
- Historical `events_rejected=198` remains unexplained without original per-event evidence.

## Grouped local work rule
After BWU-05 entry gates and separate authorizations are satisfied, perform only still-required checks in one grouped run in a fresh isolated clone/worktree pinned to approved refs. Do not rerun unchanged successful bundles without a specific need. Save a transcript, exact refs, output gate matrix, and before/after canonical repository status. Never clean/reset/checkout the canonical tree.

## Guardrails
- No GitHub Actions.
- No merge, PR retarget, Issue closure, or `main` change.
- Do not change official P1–P10 rules or the 300-second freshness maximum.
- No startup/restart to enable a probe; no provider/OAuth calls, Production DB content access, credentials in logs, or unapproved config writes.
- This matrix does not grant service-start, collector, or HTTP-observation permission.

Related:
- `10_Ops/docs/ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md`
- `10_Ops/docs/ISSUE22_RUNTIME_ACCEPTANCE_AUTHORIZATION_PACKET_2026-10-27_V1.md`
- `10_Ops/docs/ISSUE22_BWU05_ENTRY_GATE_CHECKLIST_2026-10-27_V1.md`

## Operator run evidence record (template; fill only after an authorized run)
Use one row per gate and record artifact path/URI plus evidence timestamp. Do not fill PASS based on this template alone.

| Gate | Status (NOT_RUN / PASS / PARTIAL / BLOCKED / FAIL) | Evidence reference | Observed timestamp (KST) | Reviewer / note |
|---|---|---|---|---|
| E1 — Source identity | NOT_RUN | TBD | TBD | Must tie running build to approved SHA |
| E2 — Safe execution posture | NOT_RUN | TBD | TBD | Must prove read-only and order/execution safeguards |
| E3 — Runtime listener / observation | BLOCKED | Prior preflight: no listener observed | 2026-10-27 KST; point-in-time | Fresh preflight required before any separately approved observation |
| E4 — Diagnostics endpoint | NOT_RUN | TBD | TBD | No HTTP observation approved or performed |
| E5 — KOSPI snapshot | NOT_RUN | TBD | TBD | Freshness and completeness not proven |
| E6 — KOSDAQ snapshot | NOT_RUN | TBD | TBD | Freshness and completeness not proven |
| E7 — Capture input/cursor | BLOCKED | No approved Raw DB path/cursor recorded | TBD | Must not infer a path or cursor |
| E8 — Freshness/cadence | BLOCKED | Recorded 600s cadence / 300s max freshness conflict | 2026-10-27 KST; prior design | No cadence change approved; 240s remains proposal only |
| E9 — Persistence/manifest | NOT_RUN | TBD | TBD | Required manifest consistency not proven |
| E10 — Rejection accounting | PARTIAL | Historical aggregate `events_rejected=198`; original per-event evidence not available in current handoff | Historical | Historical cause remains unexplained |
| E11 — Operational stop controls | BLOCKED | Required budgets/owner/stop policy not approved | TBD | Do not infer operational limits |
| E12 — Repository integrity | PARTIAL | Prior local preflight recorded; no new local work executed in this stage | 2026-10-27 KST; prior report | Reconfirm before/after only in future authorized isolated batch |

### Current evidence status summary
- This table is a status snapshot from recorded evidence, not a live system query.
- The E3, E7, E8, and E11 blockers prevent BWU-05 from entering execution.
- E1, E4, E5, E6, E9 remain NOT_RUN / NOT_PROVEN.
- Do not label BWU-06 PASS or recovery proven until a future authorized run has concrete references for all E1–E12.


## Addendum — post-observation status snapshot (2026-10-28 19:06 KST)

This addendum supersedes only the older point-in-time statement that no HTTP probe had occurred; it does not alter the acceptance criteria above. It is based on the user-supplied five-GET transcript and GitHub-only source inspection. Local evidence hashes are transcribed, not independently re-hashed in this documentation step.

| Gate | Updated status | Evidence / rationale |
|---|---|---|
| E1 — Source identity | BLOCKED / UNKNOWN | PID and launcher fingerprint matched at preflight, but loaded imported modules, exact app revision and active config are not proven. |
| E2 — Safe execution posture | PARTIAL | `/health` reports `read_only=true` and `execution_enabled=false`; active config, `orders_authorized`, and capture state are not independently evidenced by this response. |
| E3 — Runtime listener / observation | PASS for bounded observation procedure only | Existing PID 4116 and launcher fingerprint matched; exactly five approved GETs, no redirects/retries. This does not imply E1 or recovery PASS. |
| E4 — Diagnostics endpoint | FAIL at observed endpoint contract | `/v1/diagnostics/market-ingest` returned 404. Reviewed tracking app registers this route and returns 200 even when poller/ingestor are absent. Runtime/source mismatch is a hypothesis, not proven cause. |
| E5 — KOSPI snapshot | BLOCKED | 404 `market snapshot not found`; no snapshot completeness or timestamp evidence. |
| E6 — KOSDAQ snapshot | BLOCKED | 404 `market snapshot not found`; no snapshot completeness or timestamp evidence. |
| E7 — Capture input/cursor | BLOCKED | No approved Raw DB path/cursor evidence. |
| E8 — Freshness/cadence | BLOCKED | No current snapshot timestamps; existing 600-second cadence vs 300-second maximum conflict remains unresolved. |
| E9 — Persistence/manifest | NOT RUN / NOT PROVEN | Five HTTP observations do not prove persisted capture/manifest consistency. |
| E10 — Rejection accounting | PARTIAL | Historical `events_rejected=198` remains unexplained without original per-event evidence. |
| E11 — Operational stop controls | BLOCKED | Budgets, monitoring owner, and stop policy remain unapproved/unproven. |
| E12 — Repository integrity | PARTIAL | GitHub-only docs changed on tracking branch; no new local canonical before/after status packet was collected in this step. |

Overall result: **BWU-05B observation complete; BWU-06 recovery NOT PROVEN.** The observed diagnostics 404 differs from the reviewed source contract, while both market snapshot 404s match the reviewed app's no-snapshot branch. Neither observation identifies the exact runtime cause. The five-GET authorization is consumed; no further HTTP requests are authorized by this record. Issue #22 remains OPEN.
