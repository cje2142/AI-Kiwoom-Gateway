# Issue #22 — BWU-05 Operator Decision Request (2026-10-27 KST)

Status: **REQUEST FOR INPUT — NO OPERATIONAL APPROVAL GRANTED**.
Repository: `cje2142/AI-Kiwoom-Gateway`
Tracking branch: `docs/issue22-stepwise-plan-20261026`
Issue #22 remains OPEN.

## Why this request exists

The V22 handoff, big-work-unit ledger, BWU-05 checklist/review, runtime acceptance packet, and E1–E12 matrix were re-read from GitHub. Existing evidence still does not supply the operator/reviewer decisions needed to enter BWU-05. The recorded 600-second cadence conflicts with the unchanged 300-second freshness limit; 240 seconds is not approved. The last recorded read-only preflight found no listener on `127.0.0.1:18766`.

This document makes the unanswered decisions explicit for review. It does not choose production values, enable capture, authorize service lifecycle actions, authorize HTTP observation, or permit a local batch.

## Decisions requested — please fill exact values or mark unresolved

| ID | Decision needed | Suggested safe disposition | Required operator/reviewer response |
|---|---|---|---|
| D1 | Candidate source and dependency/base ancestry | Choose a reviewed exact commit SHA; do not infer the runtime version from local HEAD or offline test results | Candidate SHA, base SHA/ancestry evidence, reviewer |
| D2 | Independent runtime source identity | Require an independently reviewable build-identity method that does not expose credentials/secrets | Method and evidence source, reviewer |
| D3 | Configuration identity/posture | Keep `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`; capture stays disabled unless separately approved | Config revision/hash; redacted evidence for the three flags; capture disposition |
| D4 | Raw SQLite input | Do not assume any local/production path; approve the real path for read-only metadata inspection only | Approved path, owner/provenance, schema/metadata evidence method; no database copy/content dump |
| D5 | Starting cursor | Explicitly set a reviewed non-negative `start_after_sequence` to prevent implicit historical backfill | Exact sequence and evidence explaining why it is the correct boundary |
| D6 | Input age | Use a positive explicit `max_age_sec` that enforces the unchanged 300-second maximum | Exact value and rationale tied to source timestamp semantics |
| D7 | Cadence/freshness | Preserve the 300-second maximum. Reject any design that relies on a 600-second cycle while claiming continuous <=300-second freshness. Treat 240 seconds as unapproved until reviewed alongside request/session/token budgets | Source timestamp and `received_at` semantics, market-session/holiday calendar, proposed cadence, request/token budget, outage/closed-session behavior, reviewer decision |
| D8 | Request/OAuth/error limits | No guessed limits. Require explicit per-session/hour budgets, token budget, no/limited retry rules, stop-on-429/auth, and fail-closed stale/missing-time/schema/duplicate/storage/persistence behavior | Exact values and stop rules, with official/API policy evidence and reviewer |
| D9 | Monitoring and recovery controls | No automated service lifecycle actions; define a named owner, log retention, alert handoff, runbook, and stop/rollback criteria | Owner/team, log URI/location, alert/runbook reference, stop criteria |
| D10 | Service lifecycle permission | Default recommendation: **NOT GRANTED**. Do not start/restart Consumer to create a listener | Explicit YES/NO plus exact scope, if a separate lifecycle action is proposed |
| D11 | Five-GET observation | Default recommendation: **NOT GRANTED**. Consider only after fresh preflight proves an already-existing listener and exact running build/config identity; the probe must be separately approved | Explicit YES/NO; if YES, approver, scope and time; no listener means skip |
| D12 | Local grouped batch | Do not run until D1–D9 are reviewed and required authorizations D10/D11 are recorded as applicable | Approval/evidence references, reviewer and date |

## Recommendation

Keep the current safe posture: do not start/restart Consumer, do not issue HTTP/provider/OAuth calls, do not access Production DB contents, keep capture disabled, and keep execution/order authorization false. Preserve the 300-second freshness limit. No cadence should be declared approved until D7 demonstrates compatibility using actual source-time semantics and reviewed budgets. Leave D1–D9 explicitly unresolved if the responsible operator/reviewer has not provided evidence.

## After decisions are received

1. Add a dated decision record with exact values, evidence URI/hash, reviewer and scope.
2. Re-review the entry-gate checklist and this packet; do not treat blank fields as defaults.
3. If any required field remains missing or incompatible, keep BWU-05 BLOCKED.
4. Only after the gate passes, prepare one operator-invoked grouped batch in a fresh isolated clone/worktree. The canonical checkout and prior logs must remain unchanged.
5. BWU-06 remains RECOVERY NOT PROVEN until all E1–E12 acceptance gates pass with concrete artifact references.

## Guardrails

- No GitHub Actions.
- No merges or PR retargets; no `main` changes; keep Issue #22 OPEN.
- Do not change the official 300-second freshness ceiling or P1–P10 policy.
- Do not run local commands while entry gates remain unresolved.
- No Consumer start/restart, HTTP/provider/OAuth calls, Production DB content access, credentials in logs, or unapproved config changes.
- Historical `events_rejected=198` remains unexplained absent the original per-event evidence.
