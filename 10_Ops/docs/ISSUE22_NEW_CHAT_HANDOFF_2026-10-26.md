# AI-Kiwoom-Gateway Issue #22 — New Chat Handoff
Date: 2026-10-26 KST
Repository: `cje2142/AI-Kiwoom-Gateway`
Issue: [#22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
Status: OPEN — operational recovery not declared.

## 1. Scope and operating discipline
Continue Issue #22 in sequential stages, record each completed stage and the next step on GitHub, and minimize local actions. Use GitHub-only read/review whenever feasible. If local validation is genuinely necessary, prepare one complete PowerShell block for all required read-only preflight and offline tests, rather than several small command batches.
No GitHub Actions. Do not edit/reset `main`, merge PRs, retarget branches automatically, change official config/freshness gate, start/restart Consumer/Poller, call Production provider/OAuth endpoints, access/modify production DB, backfill source timestamps, or declare recovery without separate explicit authorization.
Do not call an offline/synthetic PASS a live/Production PASS.

## 2. Specified local path and last operator-confirmed state
Specified canonical path: `D:\\chatgpr\\AI-Kiwoom-Gateway`.
Last operator-run read-only check reported:
- Branch: `tooling/safe-offline-local-validation-20261014`
- HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f` (commit message: `test: add stock symbol launcher regression coverage`)
- Tracked dirty lines: 1
- Untracked files: 3,162; do not enumerate names, delete, move, or modify them.
- Exists: `raw_builder.py`, `schema_v0.1.sql`, `run_consumer_api.py`.
- Missing at local HEAD: `04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py`.
- That bridge exists on reviewed pinned commit `cc4d749c024caf7a659a876cbb8f28470c81b33b` and on GitHub `main`. The canonical checkout diverges significantly from the reviewed source/main; do not fetch/checkout/reset/clean or run tests there.
- Evidence folders/files were found:
  - `D:\\chatgpr\\Issue22-BoundedProductionCapture-REUSE-v4-20261026-094952-77dd746f`
  - `D:\\chatgpr\\Issue22-PostCaptureReview-20261026-103627-69b0c91e`
  - `D:\\chatgpr\\Issue22-Grouped-OfflinePolicyAudit-20261026-173808-9c554f98`
  - Core manifest/report/SQLite and audit report files exist.
- No local changes were made during subsequent GitHub-only stages.

## 3. Confirmed evidence / current block
Latest grouped offline audit:
- `OFFLINE_POLICY_AUDIT_FAIL`
- Freshness: `FAIL_OR_UNAVAILABLE`
- Gate: 300 seconds (unchanged)
- Raw rows: 6; expected market/endpoint pairs: 6
- SHA/size/JSON errors: 0; six provider HTTP responses returned 200 and provider return code 0
- Provider source_time missing/unverified: 6/6
- Maximum observed receive/capture age: 28,091.84 seconds
- Recovery: `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`
- Capture cadence discussed in current policy: 600 seconds; this cannot guarantee data age <=300 seconds continuously.
- Historical `events_rejected=198` remains unexplained without retained per-event evidence.
- Prior API-only runtime observation reported health/capabilities/diagnostics 200, zero market events, and KOSPI/KOSDAQ snapshots 404. This describes only that isolated runtime and does not establish root cause or recovery.
- Previously authorized one-time bounded Production capture has already been used. No new provider/OAuth call is authorized.

## 4. GitHub artifacts created/updated on a separate documentation branch
Branch: `docs/issue22-stepwise-plan-20261026`.
1. [Stepwise plan / policy gate](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_STEPWISE_WORK_PLAN_AND_POLICY_GATE_2026-10-26.md)
2. [Freshness/source-time/cadence policy decision draft](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_FRESHNESS_SOURCE_TIME_POLICY_DECISION_DRAFT_2026-10-26.md)
3. [PR #55 approval packet divergence review](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_RUNTIME_APPROVAL_PACKET_DIVERGENCE_REVIEW_2026-10-26.md)
4. This new-chat handoff.

## 5. Work completed
- Stage 0: existing Issue/PR/capture/audit evidence frozen and recorded.
- Stage 1: local repo/evidence existence state confirmed by the user running the grouped read-only PowerShell check. This read-only script initially had two PowerShell parsing errors and was then corrected; final output completed.
- Stage 2: written recommendation draft created. Status remains DRAFT / OWNER REVIEW PENDING. No policy has been approved and no official values changed.
- Stage 3: GitHub-only source/ref and design-code-test mapping completed, status PARTIAL. Reviewed pinned source `cc4d749c024caf7a659a876cbb8f28470c81b33b`, candidate PR #46–#57 refs and changed-file scopes.
  - PR #46 candidate has sidecar state DB, request-attempt ledger, producer lease and durable cursor checkpoint; tests cover budget/lease/checkpoint. Restart semantics remain at-least-once, not exactly once.
  - Candidate bridge reports `freshness_basis=RECEIVED_AT_AGE_ONLY` and preserves missing provider source time. Do not equate received age with market source freshness.
  - PR #48–#51 supervisor candidate plans six 600-second passes in a 3600-second bounded run, six endpoint targets per pass (36 attempts), 300-second freshness ceiling, fatal stop codes for 429/auth/storage-lock/deadline, no retry transitions. OAuth budget, market calendar/session, monitoring owner, stale-window acceptance, live producer/scheduler remain unresolved.
  - PR #52–#54 add runtime snapshot/rejection diagnostics and synthetic tests. Process-local counters reset on restart and cannot retrospectively explain the 198 historical rejections.
  - PR #56 candidate sanitizes nested diagnostic component summaries by allowlist.
  - PR #57 is an API-only diagnostics runner mode; code is not proof of the live process version.
- PR #55 review: Draft/open/unmerged, retained as history/proposal. Earlier recorded comparison against base `2ddd5350c58adc72b7f4c9b637426890649746d6` reports divergence (2 ahead / 2 behind); do not auto-retarget or merge. A recent connector comparison call failed validation due to wrapper requiring `base` and `head`; do not present a newer compare as run.
- All findings were recorded to Issue #22; last known Issue comment from prior work was #6412256606. Add a new comment when completing this handoff backup and verify it by reading comments.

## 6. Current PR state last confirmed
PR #45–#57 relevant series remains Draft / Open / Unmerged in last inspected state. In particular:
- #54 head `2ddd5350c58adc72b7f4c9b637426890649746d6`
- #55 head `4ea0d9a126784c4f10d795d527b4804dc726b229`, base was reported as `2ddd5350c58adc72b7f4c9b637426890649746d6`
- #56 head `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`
- #57 head `4fedf5ae0f31824c2015cac4400dcec65c3c9df5`
No merges or main edits.

## 7. Next steps
1. **Current gate: policy owner review.** The policy owner should record `ACCEPT / REJECT / DEFER` for P1–P10, with rationale, evidence required, responsible owner, any numeric parameters, failure/stop behavior, and approval timestamp. Assistant must not invent the operator's approval. Until the decision is supplied, mark all items PENDING and do not implement/change configuration.
2. After policy decisions exist, update the policy decision record on the documentation branch and review only accepted decisions.
3. Do the next implementation mapping on GitHub-only basis, pinned to the selected exact source/PR SHA. Do not add feature PRs merely to show progress.
4. If Windows validation is specifically justified after the above gate, provide one PowerShell block using an isolated worktree/output folder pinned to an exact reviewed SHA. Preserve canonical checkout and all 3,162 untracked entries. First ensure all scripts handle Windows PowerShell 5.1, unique output names, manifest filename `capture-manifest.json`, CP949 console output, and exit-code retention.
5. Runtime check needs a separate explicit authorization. Do not repeat the five loopback GETs without a new bounded question and approval. No Production provider/OAuth calls, Consumer/Poller lifecycle, config/gate changes, Actions, merges or recovery declaration.

## 8. PowerShell execution policy for next chat
No PowerShell is needed just to review/approve policy; this is GitHub-only.
If a local step becomes necessary, present a single full block, not fragments. It must not:
- fetch/checkout/reset/clean or switch refs in the canonical checkout;
- print names of the 3,162 untracked files or modify them;
- start/stop/restart services or inspect/control processes unless separately approved;
- issue HTTP requests, provider requests or OAuth calls by default;
- access Production DB contents or edit config;
- run GitHub Actions.
Use a unique timestamped output folder under `D:\\chatgpr`, preserve any failure report, and record exact exit codes. A local test PASS only proves its stated offline test scope.

## 9. Overall judgement
**PARTIAL / NOT RECOVERED.** Data persistence, expected-pair coverage, payload integrity and offline mapping are evidenced for the stored capture/candidate source. Source-time verification, freshness, operating-session contract, OAuth budget and live Consumer/feed recovery are not demonstrated. Keep Issue #22 OPEN.
