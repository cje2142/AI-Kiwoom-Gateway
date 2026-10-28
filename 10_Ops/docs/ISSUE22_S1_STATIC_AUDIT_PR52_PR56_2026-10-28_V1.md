# Issue #22 — S1 Static Audit of PR #52–#56 (2026-10-28 KST)

**Status: GITHUB DIFF REVIEW COMPLETE — NO SOURCE/CONFIG/PR MUTATION — LIVE RECOVERY NOT PROVEN**

Repository: `cje2142/AI-Kiwoom-Gateway`  
Branch: `docs/issue22-stepwise-plan-20261026`  
Project direction reset: [ISSUE22_PROJECT_DIRECTION_RESET_2026-10-28_V1.md](ISSUE22_PROJECT_DIRECTION_RESET_2026-10-28_V1.md)  
Issue #22: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22

## 1. Review method and limits

Fetched current PR metadata, actual diffs/patches, changed-file lists, and relevant comments for PR #52–#56. No GitHub Actions, local command/test, source/config write, merge, PR retarget, `main` change, DB/API/OAuth/HTTP probe, or service/process action was performed.

This is a static review of the diffs and historical comments exposed by GitHub. It is not execution of the candidate code, not a full repository build, and not independent assurance from a second human reviewer.

## 2. Exact reviewed PR heads and recorded validation

| PR | Exact HEAD (reviewed) | Recorded validation | Meaning / caveat |
|---|---|---|---|
| #52 | `6f13694b61706d4b23973e2088183614921ab58a` | 129 passed, 1 warning (2026-10-24), as recorded in PR comment #6380237118 | Focused offline/synthetic tests only |
| #53 | `0bfae4f62baaf96134619878a8978697e0a86ab0` | 135 passed, 1 warning recorded for exact head in PR comments | Process-local false-return reason counters; not a retroactive explanation of historical rejected events |
| #54 | `2ddd5350c58adc72b7f4c9b637426890649746d6` | 141 passed, 1 warning in 4.06s, exit 0 | Offline/synthetic gate logic evidence only |
| #55 | `4ea0d9a126784c4f10d795d527b4804dc726b229` | Documentation-only current HEAD; previous optional HTTP attempt stopped before first request | No live response codes and no current-HEAD runtime test evidence |
| #56 | `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192` | 142 passed, 1 warning in 4.37s, exit 0; isolated clone clean after tests | Sanitization regression tests are offline/synthetic; no live probe |

All five PRs remain Draft/Open/Unmerged. This audit does not authorize merging any PR.

## 3. Static findings

### F1 — PR #52: snapshot state diagnostics added

The diff adds `runtime_market_snapshots` to `/v1/diagnostics/market-ingest` for KOSPI/KOSDAQ. The helper reports snapshot presence/time/completeness, event count and selected event metadata, bundle readiness/generation, and a reason code.

**Value:** provides a way to distinguish no in-memory snapshot from a snapshot currently available; adds synthetic tests for disabled/no event, blocked event/no snapshot, and available partial snapshot.

**Limitation / risk:** `source_time`, `received_at`, and `store_sequence` are returned in the diagnostic event metadata. They are not raw payloads, but they are still operational data and may be sensitive in some environments. Any later runtime observation must use an exact allowlist and minimize output; a 200 response or an availability flag alone is not proof of <=300-second freshness or component completeness. The helper reads in-memory runtime state; it does not establish whether a poller is acquiring current input.

**Disposition:** design/test candidate evidence only; runtime recovery not established.

### F2 — PR #53: process-local boolean ingest rejection reasons added

The diff instruments `ConsumerRuntime.ingest_event()` boolean outcomes with aggregate/reason breakdowns and exposes the summary under diagnostics.

**Value:** future runs can attribute normal false-return outcomes to bounded reasons rather than a single aggregate counter.

**Limitation / risk:** counters are process-local and reset on runtime restart. The comments explicitly limit the counters to normal boolean returns; exceptions remain handled elsewhere. These counters cannot reconstruct earlier rejected events if the original per-event evidence was not retained. Any review must keep “historical events_rejected=198” unexplained unless the exact original evidence exists.

**Disposition:** useful prospective diagnostic instrumentation; no retroactive historical attribution.

### F3 — PR #54: freshness/cadence hard gate strengthened

The recorded change adds/strengthens a fail-closed gate that rejects cadence greater than maximum freshness, even if a policy-resolution boolean is set. Current documented pair is 600-second cadence versus 300-second maximum freshness.

**Value:** prevents a checklist flag alone from overriding a numeric incompatibility.

**Blocker:** 600 > 300 remains incompatible; a 240-second alternative is only a proposal and does not automatically satisfy session/request/OAuth/stop-policy constraints. No cadence is approved by this audit.

**Disposition:** static policy hardening is positive; operations/freshness design remains blocked.

### F4 — PR #55: bounded observation packet only

Current HEAD `4ea0d9a126784c4f10d795d527b4804dc726b229` is documentation-only and is based on #54 HEAD `2ddd5350c58adc72b7f4c9b637426890649746d6`. It proposes five one-time loopback GETs with 5-second request timeouts and a 30-second total limit, no redirects/retries, no credentials/provider/OAuth, and no lifecycle/config/DB writes.

**Value:** defines a narrow future observation with bounded output and explicit interpretation constraints.

**Blocker:** the previous probe stopped before sending a request; it returned no live HTTP status. Historic notes state the 18766 listener was absent at the last recorded check. Current runtime source/config identity is not independently bound to a run. Do not probe until a fresh operator-approved preflight shows an already-existing listener and all other gates pass; never start/restart Consumer for the probe.

**Disposition:** useful plan, not runtime evidence; observation remains NOT AUTHORIZED.

### F5 — PR #56: nested diagnostics allowlist hardened

The diff replaces wholesale pass-through of `snapshot.component_status` with four fixed component names, fixed endpoint identifiers, bounded status and gate-action values, and a synthetic hostile-input regression test.

**Value:** reduces the possibility of unexpected nested keys/values leaking through diagnostics.

**Limitation:** this is an allowlist for this nested object, not proof that the entire endpoint or actual runtime environment has technically enforced read-only/no-copy/no-write/no-migration controls. Review the whole response field-by-field before any later runtime output is retained.

**Disposition:** exact-head offline test result is recorded; production/live behavior is untested.

## 4. Cross-cutting assurance matrix

| Topic | Repository/source evidence | Remaining proof / disposition |
|---|---|---|
| Route and reason-code behavior | PR #52/#53 diffs and synthetic tests | Actual loaded runtime identity and response behavior — **NOT PROVEN** |
| Nested diagnostics data exposure | PR #56 fixed allowlists and hostile synthetic test | Entire-response minimization / environment control enforcement — **PARTIAL** |
| Capture enabled/disabled behavior | PR descriptions and historical config notes say capture is optional and default-disabled absent configured path | Current config revision/hash and actual runtime flag values — **BLOCKED** |
| Timestamp freshness | Policy gate records 300-second ceiling; historical evidence reported ~88,482-second age estimates for six events | Current event timestamp semantics, source_time coverage and max-age proof — **BLOCKED** |
| Cadence | Historical 600 seconds conflicts with 300-second max; 240-second proposal not approved | Session calendar, request/OAuth budget and stop policy — **BLOCKED** |
| Sequence/no-backfill | Design documents require explicit cursor and no implicit backfill | Actual approved input identity/cursor and evidence — **BLOCKED** |
| Rejection reasons | PR #53 adds prospective process-local reason counters | Historical 198 event-by-event evidence — **UNEXPLAINED / NOT RECONSTRUCTABLE FROM THESE COUNTERS ALONE** |
| Read-only/no-copy/no-write/no-migration | Guardrail flags and proposed safe operation limits exist in docs | Applicable technical enforcement evidence for the exact target environment — **BLOCKED** |
| Current Consumer source/build and run identity | Candidate SHA/base chains and historical local SHA are recorded | Proof the current process loaded a specified source/build/config and associated run/job — **BLOCKED** |
| End-to-end recovery | None of the PRs changes existing snapshot 404 semantics or establishes a successful live probe | E1–E12 and live recovery — **NOT PROVEN** |

## 5. Prioritized remediation direction

### P0 — Keep decision and evidence boundaries explicit
No merge, main mutation, Actions, source/runtime operation or capture activation in this stage. Preserve official P1–P10, <=300-second maximum freshness, capture disabled, READ_ONLY, execution disabled and orders unauthorized.

### P1 — Build an exact-pin acceptance contract on GitHub
Make a single traceable test matrix binding each behavior to a source SHA, exact test, expected output, failure mode, and evidence reference:
- diagnostics returns the same safe schema when capture is disabled and enabled;
- all top-level and nested fields are allowlisted, with hostile unknown fields/marker values excluded;
- missing, invalid, absent, non-monotonic, future-skewed or stale source timestamps fail closed;
- age gate uses the correct source timestamp semantics, not a silently substituted receipt time;
- explicit sequence cursor prevents accidental backfill and handles duplicate/reordered/gap input deterministically;
- source/capture disabled, DB path missing, malformed input, lock/contention, exception and restart scenarios produce explicit safe reason states;
- no endpoint or diagnostic field reveals raw payload, credentials, connection strings or arbitrary nested values.

These are suggested coverage items; they are not claimed as existing failures until the corresponding tests/source prove the gap.

### P2 — Separate diagnostic status from recovery verdict
Diagnostics should answer what is presently observable; a separate adjudication layer must decide freshness, completeness, input provenance, continuity and whether both markets satisfy E1–E12. Do not equate HTTP 200, snapshot-present, or test count to a recovery PASS.

### P3 — One grouped local offline validation, only after exact scope and approval
Use a fresh isolated clone/worktree with exact ref pins; run only tests needed for changed code; retain log and SHA references; compare canonical checkout before/after without modifying it. No GitHub Actions. The later runtime observation remains a separate decision and a separate operation.

## 6. Audit verdict

**S1 static diff review: COMPLETE for PRs #52–#56 and the recorded GitHub evidence reviewed here.**

This is not a code-merge recommendation, runtime approval, security certification, independent human review, or recovery PASS.

Next stage S2 is to create a minimal change/test proposal from the above prioritized gaps, explicitly separating confirmed design facts from test proposals. Any proposed code work must be confined to a new reviewable branch/PR after its exact scope is settled; no PR merge or `main` change is part of the plan.

Issue #22 remains OPEN. Consumer snapshot 404 root cause and E1–E12 end-to-end recovery remain **NOT PROVEN**.
