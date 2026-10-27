# AI-Kiwoom-Gateway — New Chat Handoff V22 (2026-10-27 KST)

## 1. Project identity and objective
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Tracking/documentation branch: `docs/issue22-stepwise-plan-20261026`
- Main investigation: Issue #22, “Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ (2026-10-19)”
- Issue #22 remains OPEN.
- Workflow: GitHub-first, record each large work unit, complete one stage at a time, and group local tasks into one operator batch per approved stage.

## 2. Current decision — read first
**BWU-05 remains BLOCKED / NOT READY. BWU-06 recovery remains NOT PROVEN. Do not run a local batch or live runtime operation yet.**

The last recorded read-only local preflight on 2026-10-27 observed no listener at `127.0.0.1:18766`. Therefore:
- Do not run the proposed five-GET observation.
- Do not start/restart Consumer or change services/processes/ports/PIDs to make a probe possible.
- Do not infer live recovery from offline tests or historical normalization.
- Existing cadence 600 seconds conflicts with the unchanged 300-second maximum freshness.
- A 240-second cadence is only an unapproved proposal, not an approved configuration.
- No approved Raw DB path or explicit non-backfill `start_after_sequence` is recorded.
- The documented packet does not grant service-start or HTTP-observation authorization.

## 3. Current big work unit status
- **BWU-00 — Repository and safety boundaries:** COMPLETE; ongoing invariant.
- **BWU-01 — Historical capture integrity/timezone normalization:** COMPLETE for bounded rows only. Freshness NOT EVALUATED; live recovery not proven.
- **BWU-02 — Read-only preflight/source drift:** COMPLETE for the recorded point-in-time inventory only.
- **BWU-03 — GitHub source/PR review:** COMPLETE for recorded metadata and offline test evidence; live recovery not proven.
- **BWU-04 — Runtime acceptance/authorization packet:** COMPLETE as design documentation only; grants no authorization.
- **BWU-05 — One grouped local validation run after approval:** BLOCKED / NOT READY.
- **BWU-06 — Integrated recovery evidence and closure:** BLOCKED; recovery NOT PROVEN.

Canonical ledger:
`10_Ops/docs/ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md`
- Current blob: `90013f3d5b37b61a223ce09c46d417b04cfb825c`
- URL: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md

## 4. Confirmed local evidence — historical evidence only
### Read-only preflight
- Script: `10_Ops/scripts/Issue22-ReadOnly-Preflight-2026-10-27-v2.ps1`
- Local root: `D:\chatgpr\AI-Kiwoom-Gateway`
- Evidence folder: `D:\chatgpr\Issue22-ReadOnly-Preflight-20261027-141957-50856`
- Report: `read-only-preflight.txt`
- Result: `PREFLIGHT_STATUS=COMPLETE_READ_ONLY`, `EXIT_CODE=0`, `PORT_18766_STATUS=NO_LISTENER_OBSERVED`.
- Observed local branch: `tooling/safe-offline-local-validation-20261014`.
- Observed local HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`.
- App, runner and config matched that local HEAD. That app lacked the diagnostics route; runner lacked `SQLiteMarketCapturePoller` and `--market-capture-db`. The local config lacked the nested `consumer.market_capture` section.
- At that time: one tracked-change entry and 3,162 untracked entries. Preserve these and all prior run folders/logs. Do not clean/reset/checkout/delete or overwrite.
- The preflight made no HTTP/provider requests, did not access Production DB contents, did not control processes/services/ports/PIDs, and did not mutate source/config or run tests/Actions.

### Historical timezone-normalization retest
- Evidence folder: `D:\chatgpr\Issue22-Tzdata-Verification-20261027-135447-e5e7b75d`
- Isolated venv used `tzdata=2026.5`; Python 3.12.10.
- Two `ka90005` rows passed integrity and normalization: P00101 (56 events), P10102 (38 events), 94 normalized events total.
- `FRESHNESS_DECISION=NOT_EVALUATED_BY_THIS_TARGETED_RETEST`; recovery was not proven.
- Captures were approximately 88,482 seconds old versus the 300-second limit. Four previously observed `ka20001`/`ka10051` events had MISSING/DEGRADED source-time quality and were not resolved by this two-row retest.

## 5. PR #52–#56 — last recorded status
All were recorded as Draft/Open/Unmerged. Do not merge or retarget. Recheck current PR metadata only when needed for a concrete next task.
- PR #52 head `6f13694b61706d4b23973e2088183614921ab58a`; recorded offline result 129 passed.
- PR #53 head `0bfae4f62baaf96134619878a8978697e0a86ab0`; recorded offline result 135 passed.
- PR #54 head `2ddd5350c58adc72b7f4c9b637426890649746d6`; recorded 141 passed, 1 warning.
- PR #55 head `4ea0d9a126784c4f10d795d527b4804dc726b229`; documentation-only observation packet. Previous opt-in probe stopped before any HTTP request during `HttpClientHandler` initialization. Do not claim live statuses or a current-head test pass from that attempt.
- PR #56 head `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`; recorded exact-head offline result 142 passed, 1 warning.
- Offline/synthetic tests do not establish live recovery.
- Historical `events_rejected=198` remains unexplained absent original per-event evidence.

## 6. Current GitHub documents
1. **Big work unit ledger** — `10_Ops/docs/ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md`
   https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md
2. **Runtime acceptance and authorization packet, design only** — `10_Ops/docs/ISSUE22_RUNTIME_ACCEPTANCE_AUTHORIZATION_PACKET_2026-10-27_V1.md`
   https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_RUNTIME_ACCEPTANCE_AUTHORIZATION_PACKET_2026-10-27_V1.md
3. **BWU-05 entry-gate checklist** — `10_Ops/docs/ISSUE22_BWU05_ENTRY_GATE_CHECKLIST_2026-10-27_V1.md`
   https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_BWU05_ENTRY_GATE_CHECKLIST_2026-10-27_V1.md
4. **BWU-06 E1–E12 evidence acceptance/status matrix** — `10_Ops/docs/ISSUE22_BWU06_EVIDENCE_ACCEPTANCE_MATRIX_2026-10-27_V1.md`
   https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_BWU06_EVIDENCE_ACCEPTANCE_MATRIX_2026-10-27_V1.md
5. **One-shot grouped local run manifest** — `10_Ops/docs/ISSUE22_LOCAL_GROUPED_RUN_MANIFEST_2026-10-27_V1.md`
   https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_LOCAL_GROUPED_RUN_MANIFEST_2026-10-27_V1.md

## 7. Next single task
**Review and resolve/document BWU-05 entry-gate gaps before any local command is offered.** Required decisions/evidence:
1. Exact candidate source SHA, ancestry, and an independent way to prove the running build identity.
2. Reviewed config revision/hash; `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`; explicit capture status.
3. Real approved Raw DB path and read-only metadata evidence, without copying or dumping Production DB contents.
4. Explicit non-negative `start_after_sequence` to avoid implicit backfill; positive `max_age_sec`.
5. Source timestamp/`received_at` semantics and reviewed cadence/freshness compatibility with the unchanged 300-second ceiling. Current 600s cadence remains incompatible; 240s is not approved.
6. Official session/holiday calendar, request limits, OAuth token budgets, 429/auth/storage-lock stop policy, and stale-data fail-closed behavior.
7. Monitoring/log owner, runbook, alert handoff and stop/rollback criteria.
8. Separate explicit permissions for service lifecycle actions, if proposed, and for the exact five-GET observation.
9. A fresh preflight must observe an already-existing listener before any approved probe. No listener means skip, not start/restart Consumer.

Do not fabricate values or infer operational approval from a general request to continue work. If decisions are not supplied/reviewed, record the exact unresolved fields and remain blocked.

## 8. Later local execution — one grouped run only
After every prerequisite is approved, group remaining local work into one operator-invoked run in a **fresh isolated clone/worktree** pinned to approved refs:
- Verify source/base refs, ancestry, changed-file scope and approval references.
- Run only still-needed offline tests for changed refs/findings; do not repeat successful unchanged PR #52–#56 bundles without a targeted reason.
- Run diff/whitespace checks and preserve the transcript.
- Validate only approved Raw DB metadata/path/access/cursor, without database copy or content dump.
- Perform the exact five one-time loopback GETs only with separate approval and an already-existing validated listener; 5 seconds per request, 30 seconds total, no redirects/retries/credentials/provider/OAuth/writes/lifecycle actions, allowlisted output only.
- Record E1–E12 status with artifact references and before/after canonical HEAD/status checks.
- Preserve all prior logs/reports/run folders. Never reset/clean/checkout/mutate the canonical checkout.

## 9. Safety and workflow rules
- Use GitHub-first work and update the ledger/checkpoint after each major stage.
- Complete one stage at a time; after each stage record result, evidence link, unresolved risks and the next single task.
- Group local tasks by major stage and present one combined PowerShell batch only when the stage is approved and ready.
- Do not run GitHub Actions.
- Do not merge or retarget PRs #52–#56; do not change `main`; keep Issue #22 OPEN.
- Do not change official P1–P10 rules or the 300-second freshness limit.
- Keep capture disabled and execution/order authorization false unless a separately reviewed and approved change says otherwise.
- No provider/OAuth calls, Production DB content access, credential logging, or service/process/port/PID changes without separate explicit approval.
- Do not mark recovery PASS unless E1–E12 all pass; otherwise use PARTIAL/BLOCKED/FAIL accurately.
- Keep historical `events_rejected=198` unresolved unless original per-event evidence is found.

## 10. Resume prompt for the next chat
“Continue AI-Kiwoom-Gateway Issue #22 from handoff V22. First read this handoff and the linked current ledger. Recheck relevant GitHub state, then work on the next single task: resolve/document BWU-05 entry-gate decisions without inventing approvals or values. Record each completed stage in GitHub. Do not run Actions, merge PRs, modify main, start/restart Consumer, call HTTP/provider/OAuth, or access Production DB contents. Do not issue local commands until all entry gates are explicitly resolved and approved. Keep local work grouped into one approved isolated batch at `D:\chatgpr\AI-Kiwoom-Gateway` without changing the canonical checkout.”