# AI-Kiwoom-Gateway Issue #22 — New-Chat Handoff (2026-10-27 KST)

## Repository and scope
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Issue: [#22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
- Tracking branch: `docs/issue22-stepwise-plan-20261026`
- Canonical local path to preserve: `D:\\chatgpr\\AI-Kiwoom-Gateway`
- State checked: Issue #22 is OPEN. The latest returned Issue #22 checkpoint (2026-10-25) says PR #52–#56 are Draft/Open/Unmerged. Do not merge/retarget them or edit `main`.
- This handoff is a continuation summary; it does not authorize local/runtime/provider actions.

## Latest verified progress
- I-05 **was already recorded and read back** in the approval interview and big-work-unit ledger; do not duplicate it.
  - Issue comment: [I-05 decision recorded](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6436516205)
  - Interview document: [ISSUE22_BWU05_R3_POLICY_INTERVIEW_2026-10-27_V1.md](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_BWU05_R3_POLICY_INTERVIEW_2026-10-27_V1.md)
  - Latest observed interview blob: `3cdc6a8fcd31c1275bb140e996ffa4f86023b549`
  - Ledger: [ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md)
  - Latest observed ledger blob: `0568fa0a9f94e770ed0e76197d86a195db682e69`
- I-05 A policy: one token manager per approved environment/credential identity; reuse valid token; coordinate concurrent issuance/renewal; at most one planned renewal attempt five minutes before recorded `expires_dt` (provisional internal design only, not Kiwoom-mandated); no automatic retries; stop dependent collection for token/auth/HTTP 429/malformed/ambiguous outcomes and require operator review. Never log token or credential values.
- The I-06 interview text is present in the fetched interview document and Issue comment #6436516205: monitoring responsibility and evidence-retention governance only. **I-06 has not been answered in the recorded comments examined.** Next action is to ask the operator to choose A/B/C, not to assume approval.

## Prior Issue #22 runtime diagnosis — established vs unproven
- Historical Consumer logs (Oct 15–23) recorded `/health` 200 and repeated KOSPI/KOSDAQ snapshot 404s; diagnostics route also returned 404 on Oct 22/23.
- Source review found Consumer returns snapshot 404 when `ConsumerRuntime.market_snapshot()` is `None`. This only means no accepted in-memory snapshot existed for that queried market/runtime at that time; HTTP 404 alone is not proof of upstream root cause.
- Source-level review narrowed a likely ingestion wiring gap: market REST collector request builders exist, but older Consumer startup/Adapter bridge evidence did not show a market-event bridge feeding those events to `ConsumerRuntime`. This is source-level diagnosis, not live-root-cause proof.
- A previous read-only preflight reported no listener on `127.0.0.1:18766`. Do not probe and do not start/restart Consumer to create a listener.
- Historical `events_rejected=198` remains unexplained because original per-event evidence was not preserved.
- PR #52–#56 offline/synthetic test results are not live runtime recovery evidence. As of the Issue checkpoint returned, recorded exact-head results included #52 129 passed, #53 135 passed, #54 141 passed/1 warning, #56 142 passed/1 warning; #55's prior probe attempt failed during HTTP client initialization before issuing any request. Do not rerun bundles unless refs changed or targeted follow-up is warranted.

## Recorded policy choices (policy decisions only; no runtime authorization)
- I-01 A: fail closed on stale/missing timestamps, malformed schema, sequence/cursor uncertainty, storage/persistence uncertainty; no automatic retries, silent skips, cursor reset/move, backfill or automatic retry of uncertain writes; stop on HTTP 429/auth errors. Preserve the 300-second freshness maximum.
- I-02 A: official KRX holiday/trading calendar primary, applicable official KRX exception notices checked.
- I-03 A: proposed allowed window 09:00–15:30 KST, only on KRX-confirmed trading days. This does not authorize a run or recurring schedule.
- I-04 A: use only the official hard limit for the exact API variant after R1 confirms it; provisional serialized pacing no faster than 1 data request/second, no bursts/parallelism, stricter official limit wins; internal hourly/run quota remains unset; no retries.
- I-05 A: token-policy details listed above.
- I-06: OPEN; recommended A is role-based accountability by the human operator who invokes a future approved bounded run and preservation of redacted evidence through Issue #22 review/closure, then follow an existing organization retention policy. No approved evidence path/policy means remain blocked. Alternative B requires explicit named owner/backup/contact route, approved evidence path, retention rule/duration and deletion authority. C defers.

## Remaining major stages
| Stage | Status | Outstanding gate |
|---|---|---|
| R1 — exact source/runtime/config and freshness design | PARTIAL / BLOCKED | Confirm candidate SHA/ancestry, independently prove loaded runtime identity, review config hash/flags, settle timestamp semantics and a cadence compatible with 300s |
| R2 — Raw SQLite provenance/cursor/max age | BLOCKED | Operator-approved real DB path, read-only metadata access, explicit non-negative start cursor and positive max_age; do not guess, copy, dump or read DB content without approval |
| R3 — operations policy and permissions | IN PROGRESS / BLOCKED | Record I-06 and all remaining request/OAuth/error/monitoring details and separate operation permissions |
| R4 — integrated gate review | WAITING | R1–R3 fully evidenced with explicit approvals |
| R5 — one grouped isolated local run | NOT AUTHORIZED | Only after R4 passes; fresh isolated clone/worktree, pinned refs, only still-needed tests, diff checks, approved metadata-only check, preserved transcript |
| R6 — optional loopback observation | NOT AUTHORIZED / CONDITIONAL | Separate explicit approval, fresh preflight with already-existing listener and independently proven matching runtime/config; if no listener, skip |
| R7 — BWU-06 E1–E12 adjudication | BLOCKED / RECOVERY NOT PROVEN | Actual artifacts/timestamps for every required gate; no waived gate |
| R8 — final handoff/Issue closure | NOT READY | Keep Issue #22 OPEN until evidence review and recovery criteria pass |

## Non-negotiable work rules
- No GitHub Actions.
- No merge, PR retarget, `main` update, or Issue #22 closure.
- Preserve canonical local checkout and all prior artifacts/logs. Previously recorded local checkout had HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`, one pre-existing tracked change and 3,162 untracked entries; re-check before any future local work and do not clean/reset/overwrite.
- No DB content access/copy/dump, credentials/token access, OAuth/provider calls, HTTP probe, config writes, collection/capture activation, process/service lifecycle, or port/PID/firewall changes without the specific separate approval.
- Keep `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`; capture remains disabled unless separately approved.
- Existing 600-second cadence conflicts with the unchanged 300-second freshness maximum. 240 seconds is only an unapproved proposal. Do not silently change cadence.
- Never infer implementation or production recovery from offline tests, source review, capability declarations, or HTTP status alone.
- Group local work into one operator-invoked PowerShell batch only after entry gates pass; do not run local commands now.

## Next action in a new chat
1. Read back this handoff plus the latest interview/ledger, Issue #22 and relevant decision comments before changing anything.
2. Ask for I-06 choice only (A/B/C) with the recommendation and boundaries above.
3. Record only the selected decision in the interview file, ledger, and Issue #22 comment; read each back to verify. Do not add unselected policy.
4. Then report completed and remaining major stages. R1/R2 remain blocked regardless of I-06.
