# Issue #22 — BWU-07 Single-Owner Gate Reconciliation
Date: 2026-10-29 KST
Branch: docs/issue22-stepwise-plan-20261026
Status: GOVERNANCE RECONCILIATION — NO RUNTIME AUTHORIZATION

## Decision
The previous BWU-07/I-11 gate required a separate accountable source/environment owner packet and independent reviewer. The project owner has clarified that this is a single-owner project with ChatGPT acting as project assistant; no additional project team member or independent reviewer has been identified.

Therefore, the external-personnel workflow is not applicable to this project's staffing model and must not block further work merely because no separate staff member exists. This does not waive technical evidence requirements or authorize production access.

## Replace the old workflow with a single-owner evidence gate
The project owner may self-attest to project scope and decisions. For each technical claim, the project record must separately state:
1. Exact source/artifact reference and version.
2. Class: STATIC, OFFLINE, HISTORICAL, or LIVE.
3. What the artifact actually proves and what it does not prove.
4. Confidence/status and unresolved unknowns.
5. Next smallest proof step.
6. Permission boundary (none, code edit, local offline test, or live operation).
7. Whether another human reviewer truly exists. If none exists, record INDEPENDENT_REVIEW=NOT_AVAILABLE; do not fabricate a reviewer or date.

A project-owner decision may authorize a bounded project task only within the owner's legitimate control. It does not prove the live process's loaded build, actual runtime flags, data provenance, or production authorization by itself.

## Evidence model for Issue #22
### Supported existing facts
- Historical logs reported /health 200 and repeated KOSPI/KOSDAQ snapshot 404s; diagnostics route 404s were also historically reported.
- The recorded local checkout and GitHub main were different revisions at the prior inspection.
- PR #56 has an exact pinned offline test record: 142 passed, one warning, exit 0; live probe was not run.
- The static freshness design spec identifies missing explicit max-age <=300 enforcement in reviewed paths, receipt-age/source-age ambiguity, and no cached snapshot expiry at serving/readiness boundaries.
- The API's 404 behavior is consistent with snapshot absence but does not alone prove root cause.
### Not proven
- Current live Consumer source SHA/config identity.
- Current live settings for READ_ONLY, execution_enabled=false, orders_authorized=false, capture-disabled.
- Actual 404 root cause and end-to-end recovery.
- Historical events_rejected=198 cause.

## Revised gate order
**BWU-07A — Single-owner evidence consolidation (documentation): COMPLETE when the evidence ledger and this reconciliation are read-back verified.**

**BWU-07B — Minimal source hardening proposal:**
Use ISSUE22_MARKET_FRESHNESS_HARDENING_SPEC_2026-10-29_V1.md as the controlling scope. No unrelated refactors, collector, recurring jobs, provider requests, DB migration, new capture path, or cadence selection.
Proposed minimum:
- Enforce immutable 300-second max-age cap at CLI and poller constructor.
- Formalize timestamp/source_time/received_at behavior and fail-closed handling.
- Expire stale snapshots at API and readiness boundaries.
- Preserve PARTIAL vs COMPLETE semantics.
- Add focused offline tests for max-age boundaries, missing/malformed/naive/future timestamps, cache expiry, component completeness, and safety flags.

**BWU-07C — Implementation authorization:** NOT GRANTED by this document under current Option C restriction. Do not change source/config or run local tests until the project scope is separately and explicitly changed.

**BWU-07D — Live diagnosis:** BLOCKED/SEPARATE. No HTTP/API/OAuth, DB, process inspection, service lifecycle, or capture operation unless separately reviewed and explicitly authorized. Do not start/restart Consumer to manufacture a listener.

**BWU-08 — Acceptance:** NOT READY until runtime source/config evidence and actual accepted response data establish resolution. Keep Issue #22 OPEN.

## Protected conditions
No GitHub Actions. No main edits. No PR merges, retargets, or state changes. Preserve D:\\chatgpr\\AI-Kiwoom-Gateway and historic state/logs. Keep READ_ONLY, execution_enabled=false, orders_authorized=false, capture disabled, maximum freshness 300 seconds. The 600-second cadence is incompatible; 240 seconds remains unapproved.

## Completion status
- External-personnel interview loop: STOPPED / NOT APPLICABLE.
- Evidence ledger and reconciliation: documentation work.
- Source implementation: NOT STARTED / NOT AUTHORIZED under Option C.
- Live cause/recovery: NOT PROVEN.