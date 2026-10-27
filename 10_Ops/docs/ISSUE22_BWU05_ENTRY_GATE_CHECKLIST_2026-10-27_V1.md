# Issue #22 — BWU-05 Entry Gate Checklist (2026-10-27 KST)

Purpose: make the remaining BWU-05 entry conditions reviewable in one place. This is a GitHub-only checklist, **not runtime authorization**.

## Current gate state
Decision: **BWU-05 NOT READY — DO NOT RUN LOCAL BATCH**.
Latest observed local preflight had no listener on `127.0.0.1:18766`. The probe must stay skipped; do not start/restart Consumer to create a listener.
Existing cadence 600 seconds conflicts with unchanged maximum freshness 300 seconds. This conflicts with the requested collector's freshness gate; no override or policy change is permitted by this checklist. Note that a previously discussed 240-second cadence is only an unapproved proposal, not an accepted configuration. Any cadence choice must be assessed alongside the source freshness semantics, session/request budget, and monitoring requirements.

## Required decisions / evidence
Every item must be resolved with an exact value plus evidence/reviewer before the grouped batch is considered:
- [ ] Candidate source commit SHA and exact dependency/base ancestry.
- [ ] Runtime build/source-identity evidence that independently proves the running Consumer loaded the approved SHA.
- [ ] Reviewed config revision/hash; confirm `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, and capture remains disabled unless separately approved.
- [ ] Real Raw SQLite DB path approved for read-only access; existence/schema/last-write/source-time metadata recorded without DB copy or content access.
- [ ] Explicit non-negative `start_after_sequence` chosen to prevent implicit backfill.
- [ ] Explicit positive `max_age_sec` compatible with the non-waivable 300-second freshness limit.
- [ ] Cadence/freshness reconciliation backed by source-time and `received_at` semantics. The current 600-second cadence remains incompatible until a separately reviewed design establishes a compliant value.
- [ ] Official session/holiday calendar and allowed operating window.
- [ ] Per-session/per-hour request ceilings, retry policy, OAuth issue/refresh budget, and stop-on-429/auth-failure decisions.
- [ ] Fail-closed handling for stale/missing timestamps, malformed payload, schema mismatch, duplicate sequence, storage lock and persistence errors.
- [ ] Monitoring/log-retention owner, alert handoff/runbook, and stop/rollback criteria.
- [ ] Separate explicit authorization for any service startup/lifecycle operation, if one is proposed. The present probe plan itself must not launch/restart Consumer.
- [ ] Separate explicit authorization for the exact five one-time loopback GETs, and a fresh preflight showing an already-existing listener before any probe.
- [ ] Preserve all canonical local changes, 3,162 untracked entries and prior logs; use a fresh isolated clone/worktree pinned to approved refs.

## Grouped local batch — only after all gates above pass
One operator batch should:
1. Pin and verify refs, ancestry and changed-file scope in an isolated clone/worktree.
2. Run only tests needed for changed refs/findings; do not rerun PR #52–#56 test bundles merely for repetition.
3. Run whitespace/diff checks and save the validation transcript.
4. Verify the canonical checkout HEAD/status before and after without mutating it.
5. Execute a live observation only under separate authorization and only if the listener already exists; exactly five GETs from PR #55 packet, 5 seconds per request, 30 seconds total, no redirects/retries/credentials/provider/OAuth/writes/lifecycle actions, allowlisted outputs only.
6. Retain logs and produce a pass/fail gate report. A live recovery conclusion is prohibited unless BWU-06 evidence gates also pass.

## BWU-06 recovery gate
No recovery declaration until running source identity is proven, diagnostics is valid, KOSPI and KOSDAQ snapshots are present/complete, required timestamps are <=300 seconds old, applicable source-time quality is resolved, and the manifest/persisted evidence is consistent. Historical `events_rejected=198` stays unexplained without original per-event evidence.

## Guardrails
- Do not run GitHub Actions.
- Do not change `main`, merge/retarget PRs, close Issue #22, or change official P1–P10 rules / the 300-second freshness gate.
- No provider/OAuth calls, Production DB content access, configuration mutation, or process/port/PID/service actions in this checklist step.
- Status remains BLOCKED until each required decision is explicitly recorded.

Related records:
- Ledger: `10_Ops/docs/ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md`
- Acceptance packet: `10_Ops/docs/ISSUE22_RUNTIME_ACCEPTANCE_AUTHORIZATION_PACKET_2026-10-27_V1.md`
- Issue checkpoint: `https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6434702807`
