# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff
Date: 2026-10-27 KST
Repository: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
Issue status: OPEN
Overall status: POLICY INTERVIEWS P1–P10 RECORDED / OFFLINE INTEGRATED VALIDATION NOT RUN / RECOVERY NOT DECLARED

## 1. Start here

Read in this order:
1. This handoff.
2. [Policy decision worksheet](ISSUE22_FRESHNESS_SOURCE_TIME_POLICY_DECISION_DRAFT_2026-10-26.md).
3. [Stepwise plan and policy-to-code/test mapping](ISSUE22_STEPWISE_WORK_PLAN_AND_POLICY_GATE_2026-10-26.md).
4. [PR #55 approval-packet divergence review](ISSUE22_RUNTIME_APPROVAL_PACKET_DIVERGENCE_REVIEW_2026-10-26.md).
5. [Issue #22 live timeline](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22).

Documentation branch: docs/issue22-stepwise-plan-20261026.
This backup is an additional dated handoff; it does not replace earlier records.

## 2. Current decision state

All ten canonical policy interview decisions are recorded. P1–P9 were explicitly selected as option A by the operator. P10 was recorded as the recommended option A after the operator requested to proceed according to the recommendation.

- P1 — Missing/unverified provider source_time: ACCEPT A. Keep market freshness/eligibility UNVERIFIED/BLOCKED; never synthesize from request, receive, capture-complete, or audit time.
  Decision timestamp: 2026-10-27T08:12:57+09:00.
- P2 — Freshness age basis: ACCEPT A. Use validated provider source_time for market freshness. Keep receive/capture age separate as a transport diagnostic; it cannot substitute for source freshness.
  Decision timestamp: 2026-10-27T08:15:24+09:00.
- P3 — Freshness gate: ACCEPT A. Preserve the 300-second gate; stale/unverified data remains blocked.
  Decision timestamp: 2026-10-27T08:17:53+09:00.
- P4 — Capture cadence vs freshness: ACCEPT A. Keep the current cadence/request limits unchanged until endpoint limits, OAuth/token budget, cycle cost, and processing delay are evidenced. A 600-second cadence does not guarantee the 300-second gate.
  Decision timestamp: 2026-10-27T08:19:57+09:00.
- P5 — Market session/holiday/data quality: ACCEPT A. Keep session/calendar state distinct from data quality; closed-market state must not make stale/unverified data executable.
  Decision timestamp: 2026-10-27T08:23:27+09:00.
- P6 — Timestamp/timezone/clock: ACCEPT A. Fail closed until provider timestamp mapping, timezone normalization, clock source, and evidence-based skew tolerance are documented. Do not invent a numeric tolerance.
  Decision timestamp: 2026-10-27T08:27:29+09:00.
- P7 — Database identity/path: ACCEPT A. Require resolved absolute path and exact database file/instance identity evidence; stop on mismatch. Do not replace, reset, migrate, or overwrite the existing DB.
  Decision timestamp: 2026-10-27T08:29:43+09:00.
- P8 — Cursor/checkpoint/restart/replay: ACCEPT A. Advance durable monotonic checkpoint only after validated events commit; preserve the last good checkpoint on failure; validate crash/restart/replay behavior. Treat delivery as at-least-once unless exactly-once is proven.
  Decision timestamp: 2026-10-27T08:31:40+09:00.
- P9 — Request/OAuth budget and stop/retry rules: ACCEPT A. No provider/Production/OAuth requests until separate explicit authorization defines endpoint allowlist, per-run and per-window request/token limits, deadline, retry policy, unique output path, and deterministic stop rules.
  Decision timestamp: 2026-10-27T08:34:20+09:00.
- P10 — Recovery declaration: ACCEPT recommended option A. Keep recovery NOT_DECLARED_OPERATOR_REVIEW_REQUIRED until separately authorized fresh evidence passes every approved gate. This is not a recovery declaration or runtime authorization.
  Decision timestamp: 2026-10-27T08:36:59+09:00.

Policy document P10 commit recorded in Issue #22: 8b0858dca9f08bd615cbd48759191f0a822bee7e.
Current policy file has been re-read after the P10 update; the canonical P1–P10 summary shows all policy interviews accepted. Legacy duplicate numbering in the condensed worksheet is mapped to the canonical P5–P9 topics; see the policy document for details.

## 3. Confirmed evidence and outstanding blockers

Latest recorded grouped offline audit:
- Status: OFFLINE_POLICY_AUDIT_FAIL.
- Freshness: FAIL_OR_UNAVAILABLE.
- Freshness gate: 300 seconds, unchanged.
- Raw capture rows: 6; expected market/endpoint pairs: 6.
- Payload SHA/size/JSON errors: 0; those six provider calls returned HTTP 200 and provider return code 0.
- Provider source_time missing/unverified: 6/6 rows.
- Maximum observed receive/capture age: 28,091.84 seconds.
- Recovery: NOT_DECLARED_OPERATOR_REVIEW_REQUIRED.
- Historical events_rejected=198 remains unexplained without retained per-event evidence.
- Prior isolated runtime observation: health/capabilities/diagnostics returned 200, zero market events and KOSPI/KOSDAQ snapshots returned 404. This describes that observed runtime only; it is not proof of root cause or recovery.
- The previously bounded Production capture was already used. No new Production/provider/OAuth calls are authorized.

## 4. GitHub-only policy-to-code/test mapping — latest recorded findings

Pinned baseline: cc4d749c024caf7a659a876cbb8f28470c81b33b.
The Issue #22 comment #6429947225 records the final mapping; stepwise-plan update commit there is 36f75d3d78cd3ef56b4252013e84dd87816d37f8.

- PR #46/#56 bridge preserves missing provider source_time, but the candidate freshness check uses RECEIVED_AT_AGE_ONLY. This is insufficient to satisfy accepted P1/P2 for executable market freshness. A fresh receive timestamp is not source-time proof.
- PR #51 synthetic guard preserves the 300-second limit and blocks the current 600-second cadence / 300-second freshness mismatch. Its supervisor is a pure model, not a live scheduler or token handler.
- Official session/calendar, operating window, monitoring owner, and approved OAuth/request budget evidence remain absent or unapproved.
- PR #46 checkpoint logic uses a durable monotonic cursor and at-least-once semantics. PR #47 tests cover WAL visibility/restart/checkpoint. The bridge advances its cursor in a finally path after successful ingest or explicit rejection; rejection/quarantine semantics and uncertain-write behavior need targeted validation before reliance.
- PR #56/#57 diagnostic allowlist/API-only runner candidates do not prove the deployed process version or restore missing snapshots.
- PR #55 is a divergent historical approval-packet proposal, not current runtime authorization.
- Mapping status: PARTIAL — GitHub source/test review complete; integrated Windows validation not yet run.

## 5. Current relevant PR refs

All checked PRs #45–#57 remain Draft / Open / Unmerged. Do not merge or retarget.

- PR #45 head a49df8b2595eeab45b2fd8f2c95a706e6e182137; base main at cc4d749c024caf7a659a876cbb8f28470c81b33b.
- PR #46 head be356a3c885526e82c50d04d0002de339126bf99.
- PR #47 head 8f964c733f4a9ed53458006256ac8a58523c0113.
- PR #48 head b5c198d9d0a5f108abf91eb6d9e8314caa3e9f87.
- PR #49 head d1b4881ac1b5dec647423051693561aa4893c0d8.
- PR #50 head 81e3c73a6fedf6b094b3eadc593683b0355984ae.
- PR #51 head 27e7d2cac11ffaeb123c62f031fff922c2ac9f2a.
- PR #52 head 6f13694b61706d4b23973e2088183614921ab58a.
- PR #53 head 0bfae4f62baaf96134619878a8978697e0a86ab0.
- PR #54 head 2ddd5350c58adc72b7f4c9b637426890649746d6.
- PR #55 head 4ea0d9a126784c4f10d795d527b4804dc726b229, base 2ddd5350c58adc72b7f4c9b637426890649746d6; compare diverged 2 ahead / 2 behind. Historical proposal only.
- PR #56 head ed7ea78b59f5dcc1bf8aac8559140b5f275d2192, base 2ddd5350c58adc72b7f4c9b637426890649746d6. Exact-head operator offline validation previously returned 142 passed, 1 warning, exit code 0; do not rerun absent a changed ref or specific reason.
- PR #57 head 4fedf5ae0f31824c2015cac4400dcec65c3c9df5, base ed7ea78b59f5dcc1bf8aac8559140b5f275d2192. This is the recommended pin for the next grouped offline validation.

## 6. Canonical local checkout — preserve exactly

Specified path: D:\\chatgpr\\AI-Kiwoom-Gateway.
Last operator-confirmed state (2026-10-26):
- Branch: tooling/safe-offline-local-validation-20261014.
- HEAD: 090c5c8ac04bc4c7ddb7325d1df31e26abc5338f.
- Tracked dirty lines: 1.
- Untracked files: 3,162; names were not enumerated.
- Required market_rest_bridge.py is absent at this local HEAD but exists on the reviewed GitHub baseline/main.
- This checkout diverges from the reviewed source/main. Do not run tests in it, switch refs, fetch, reset, clean, enumerate/delete untracked paths, or alter files.
- These are last operator-confirmed values, not freshly measured by this handoff operation.

## 7. Next work

Next recommended step: one grouped Windows PowerShell offline-validation bundle against a fresh isolated clone/worktree pinned to PR #57 HEAD 4fedf5ae0f31824c2015cac4400dcec65c3c9df5.

The single bundle should:
1. Create/use a unique isolated folder under D:\\chatgpr; never use the canonical checkout.
2. Verify exact refs, dependency ancestry, and changed-file scope before tests.
3. Check source/policy invariants (especially source_time versus RECEIVED_AT_AGE_ONLY, freshness 300s/600s conflict, durable checkpoint/rejection semantics, and diagnostic allowlist).
4. Run only relevant focused offline tests once; no redundant reruns for existing unchanged exact-head results.
5. Perform diff/whitespace checks and preserve each native exit code, stdout/stderr and final summary.
6. Keep the unique run folder/logs after failures; never auto-clean or retry within the script.
7. Report whether it was blocked, passed offline, or partially passed. Do not call offline PASS live recovery proof.

The operator will run the consolidated PowerShell block and return its output. No runtime HTTP probe is included.

## 8. Safety / operating discipline

- No GitHub Actions.
- No main edits/resets, PR merges, automatic retargets, or feature PRs merely to show progress.
- No Production/provider/OAuth API calls, token issue/refresh, Consumer/Poller start/stop/restart, port/PID/firewall changes, Production DB content access, config changes, or source_time backfill without separate explicit authorization.
- No repeated five-route loopback GET probe merely to show progress; the prior bounded authorization was consumed. A new distinct runtime observation would need a separate authorization naming exact process/source identity, routes, output path, budget and stop conditions.
- Do not alter the 300-second gate or current cadence based on these interviews.
- Execution/order authorization remain false; capture configuration remains disabled.
- Preserve the canonical checkout, existing DBs, prior logs, run folders and all 3,162 untracked entries.
- Any future local validation must be one consolidated PowerShell block; do not send fragments or report tests as run until the operator supplies output.

## 9. Final handoff status

**Policy interview P1–P10: RECORDED COMPLETE.**
**GitHub-only policy-to-code/test mapping: PARTIAL / recorded complete for reviewed refs.**
**Grouped Windows isolated validation: NOT RUN.**
**Live Consumer 404 root cause: NOT PROVEN.**
**Operational recovery: NOT DECLARED.**
**Issue #22: OPEN.**

Most important next action: prepare and provide one safe grouped PowerShell offline-validation block for isolated PR #57 HEAD, then review the operator's captured log and exact exit codes. Do not start runtime or Production work automatically.
