# Issue #22 — BWU-05 R3 Operations Policy Review (2026-10-27 KST)

Status: **DESIGN REVIEW COMPLETE — R3 DECISIONS BLOCKED / NOT APPROVED**  
Repository: `cje2142/AI-Kiwoom-Gateway`  
Documentation branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local path (preserve unchanged): `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Issue #22 remains OPEN.

## Purpose and completion boundary

This stage organizes the operations-policy decisions and safe stop conditions for later review. It does **not** select live operating values, authorize collector/capture activation, authorize Consumer lifecycle operations, authorize an HTTP probe, or authorize a local validation batch.

The review used the current Issue #22, big-work-unit ledger, R2 input review, runtime acceptance/authorization packet, and BWU-06 E1–E12 acceptance matrix from the documentation branch. No local process, listener, database, provider, OAuth service, or Actions workflow was queried or changed.

## R3 decision register

| ID | Required decision/evidence | Current status | Safe recommendation |
|---|---|---|---|
| R3-01 | Official trading-session/holiday calendar source and owner | NOT PROVIDED | Name the authoritative calendar/source and owner; do not infer a schedule from machine-local time. |
| R3-02 | Allowed operating window and behavior outside sessions | NOT APPROVED | Default to no collection outside explicitly approved windows; a holiday/closed-session result must not be presented as a fresh market observation. |
| R3-03 | Requests per session and per hour; official rate-limit basis | NOT PROVIDED | Record source documentation and numeric ceilings before activation; leave collection disabled until those limits are reviewed. Do not invent a budget. |
| R3-04 | OAuth token issue/refresh budget and failure behavior | NOT PROVIDED | Identify the documented token policy and budget. No token issuance/refresh calls during this review; stop on authentication/authorization errors. |
| R3-05 | Retry/backoff and 429 behavior | NOT APPROVED | Bounded retries only after documented budgets are approved; stop on HTTP 429, authentication failure, or unclear provider state. No automatic retry policy is activated by this note. |
| R3-06 | Stale/missing timestamp, malformed payload, schema mismatch, duplicate sequence | NOT APPROVED | Fail closed: do not emit or relabel stale/incomplete input as fresh; stop/quarantine the bounded run and preserve diagnostics without secrets. |
| R3-07 | SQLite/storage lock, persistence failure, cursor conflict/gap | NOT APPROVED | Stop the run on lock/write/persistence uncertainty or cursor inconsistency; do not silently skip, reset cursor, backfill, or alter the database. |
| R3-08 | Monitoring owner, log retention path, alerts and runbook | NOT PROVIDED | Name a responsible owner, approved retention location, alert route and runbook before any future runtime attempt. Do not include credentials or private payload values in logs. |
| R3-09 | Stop, disable and rollback criteria | NOT APPROVED | Require explicit thresholds and operator-owned stop procedure; no automatic start/restart and no process/service/port/PID actions as part of validation. |
| R3-10 | Separate service-lifecycle authorization | NOT GRANTED | Keep Consumer start/restart/stop out of this plan. Never start a process solely to enable an observation. |
| R3-11 | Separate HTTP-observation authorization | NOT GRANTED | Only consider the bounded loopback GET observation after a fresh preflight finds an already-existing listener, runtime identity is independently proven, and a separate scope authorization is recorded. If no listener, skip. |
| R3-12 | Compatibility with freshness and collection cadence | BLOCKED | The recorded 600-second cadence conflicts with the unchanged 300-second freshness maximum. The 240-second suggestion remains unapproved. Do not change cadence until source timestamp/received_at semantics, session windows, request/OAuth budgets and failure behavior are reviewed together. |

## Non-waivable safety invariants

- The official P1–P10 rules and the maximum freshness gate of 300 seconds remain unchanged.
- Keep capture disabled unless separately approved; preserve `READ_ONLY`, `execution_enabled=false`, and `orders_authorized=false`.
- No guessed Raw SQLite path, cursor, max age, request budget, OAuth budget, calendar, or operating window.
- No provider/OAuth calls, live HTTP probe, database content inspection/copy/dump/write, config mutation, service/process lifecycle, port/PID changes, or GitHub Actions under this design review.
- The last recorded read-only preflight found no listener at `127.0.0.1:18766`. This is point-in-time evidence only; do not treat it as a current query and do not create a listener.
- PR #52–#56 remain Draft/Open/Unmerged. Do not merge or retarget them, alter `main`, or close Issue #22.
- Historical `events_rejected=198` remains unexplained unless original per-event evidence is recovered.
- The canonical checkout at `D:\\chatgpr\\AI-Kiwoom-Gateway` must remain untouched; its last recorded branch/HEAD/status are historical inventory, not revalidated in this GitHub-only stage.

## Exit result for R3

**The documentation review slice is complete. Operational policy approval is not complete.** R3 remains blocked until the responsible operator/reviewer supplies the missing calendar, numeric request/token budgets, error/stop policy, monitoring owner/runbook, and any separate runtime/probe approvals with evidence. Do not move to R4 gate acceptance or R5 local execution while any required decision is missing.

## Next single step

Request the responsible operator/reviewer to fill the R3 decision register with source evidence, exact values, owner, decision date and scope. In parallel, keep R1 overall partial/blocked and R2 blocked until their independent source/config/input/cursor/timestamp gates are satisfied. After that, perform a single R4 cross-gate review; do not run local work yet.

## Local batch

No local commands are included or authorized for this stage. When the relevant gates and authorizations eventually pass, local work must be grouped into one bounded operator-invoked run in an isolated clone/worktree pinned to approved refs, preserving all old artifacts and proving the canonical checkout stayed unchanged.
