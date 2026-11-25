# AI-Kiwoom-Gateway — Project Continuation Handoff (2026-11-10)

- 기준일: 2026-11-10 (KST)
- Repository: cje2142/AI-Kiwoom-Gateway
- Backup branch: docs/handoff-continuation-20261110
- Base branch: main
- Base / current Main HEAD verified: 8f06d39a14a193ab9265caaa127bddc88b7a1715
- Canonical local workspace: D:\chatgpr\AI-Kiwoom-Gateway\
- Primary trackers: Issue #22 (Consumer market snapshot), Issue #23 (history continuation), Issue #82 (Source-Time provenance)
- Overall state: PARTIAL — capture persistence evidence exists, but all-market 300-second Source-Time freshness and Consumer end-to-end acceptance remain NOT PROVEN.

## 1. Resume from this handoff

This document supersedes the older V10 (2026-11-04) continuation snapshot for current status. Preserve older issue comments, PR evidence and historical records; do not overwrite them.

Before coding or local work, read the current Main versions of:
1. PROJECT_INSTRUCTIONS.md
2. PROJECT_OPERATING_GUIDE.md
3. README.md (architecture reference only; its operational-status section and handoff pointer are stale)
4. 10_Ops/architecture/GATEWAY_OPERATING_MODEL.md
5. 01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md
6. Issue #22, Issue #23, Issue #82 and the relevant open PR descriptions/comments
7. 01_Docs/GATEWAY_NORMALIZATION_3_STAGE_EXECUTION_PLAN_2026-11-05.md on PR #75's documentation branch

Main was compared directly to the pinned SHA above on 2026-11-10: status IDENTICAL, ahead_by=0, behind_by=0. No Main change is part of this handoff.

## 2. Project purpose, ownership and architecture

AI-Kiwoom-Gateway is the sole owner of shared Kiwoom connectivity/session observation, the single shared OpenAPI+ Adapter lifecycle, localhost transport/API, common event reception/buffering, common normalization contracts, infrastructure diagnostics and controlled shared-runtime recovery.

Downstream ownership remains separate:
- AI-Futures-Trading-Master owns Futures strategy/research/risk/validation, daily Collector scheduling, Task Scheduler, runner and Futures artifacts.
- AI-Trading-Market-Master owns Korean-equity analysis, domain feature/readiness rules, local domain persistence and dashboard semantics.
- Each Consumer owns its own data selection, domain persistence, freshness/quality gates and decision readiness.

Do not treat any of these as equivalent:
1. OpenAPI+ connected / Adapter READY
2. Realtime subscription registered
3. Raw callback observed
4. Parsed/published event observed
5. Consumer ingestion
6. Fresh and complete snapshot
7. Downstream analysis or decision readiness

A 404 or missing Consumer feature does not, by itself, establish an Adapter fault or justify Adapter restart.

## 3. Non-negotiable project constraints

- No GitHub Actions: do not add or run workflows.
- No direct Main edits, PR merge/retarget/promotion, deployment or branch cleanup.
- Preserve the v0.1 architecture/data-contract freeze. Do not change frozen field mappings, schema versions, policies or ownership boundaries by inference.
- Keep READ_ONLY=true, execution_enabled=false and orders_authorized=false.
- Keep localhost-only transport and manual OpenAPI+ login. No unattended login, duplicate OCX/Adapter, blind restart/relogin or hidden retry.
- Official market-capture config remains disabled by default. A prior one-time approval is limited to its exact approved scope/window and is not reusable.
- No production API/TR/OAuth/provider request, capture, process lifecycle operation, DB/cursor/config/scheduler mutation, credential access, deployment or order path without the separate, exact authorization required by the relevant gate.
- Never put App Key, App Secret, token, account identifier, password, raw private payload or local database into GitHub.
- Preserve all local worktrees, tracked changes, untracked files, databases, logs and run folders. Do not clean/reset the canonical checkout.
- Canonical local path is exactly D:\chatgpr\AI-Kiwoom-Gateway\. If unavailable or ambiguous, stop; do not create a replacement checkout at a guessed location.
- Prefer GitHub-only work. When local verification is essential, use a fresh isolated clone/worktree pinned to exact SHAs and group related PowerShell steps into one execution.
- Keep work stepwise: complete one evidence-backed task, record its result, then identify the next remaining task. Do not repeat passing suites without a source change or a focused reason.

## 4. Current evidence and acceptance state (2026-11-10)

### Issue #22 — market snapshot delivery / BWU sequence

- BWU-17 harness work is tracked by PR #67 (Draft / Open / Unmerged). The PR body records the original one-shot capture/persistence acceptance; Issue #82 also records a separate 2026-11-10 six-record KOSPI/KOSDAQ capture persistence/read-only result.
- The six-record scope is KOSPI/KOSDAQ × ka90005 / ka20001 / ka10051. Capture persistence and read-only manifest success do not prove that all six records contain valid provider Source-Time, do not prove the unchanged 300-second freshness gate, and do not prove Consumer delivery.
- No approval for repeating that capture or running a recurring collector is implied.
- Historical BWU-18 result in the 2026-11-04 V10 record is PASS_LIMITED for a specific earlier capture: ka90005 source-time evidence was supported for that run; ka20001 and ka10051 remained UNVERIFIED. Do not transfer the old result to the 2026-11-10 capture.
- Current all-market freshness disposition: ALL_MARKETS_FRESH_INPUT_GATE = NOT_PROVEN.
- BWU-19 Consumer runtime acceptance: BLOCKED / NOT RUN.
- BWU-20 end-to-end readiness: NOT READY.
- Issue #22 remains OPEN.

The existing BWU-19 checklist and approval packet must be reused; do not create another checklist. The bounded observation previously specified is exactly five allowlisted GETs against 127.0.0.1:18766:
1. /health
2. /v1/capabilities
3. /v1/diagnostics/market-ingest
4. KOSPI snapshot
5. KOSDAQ snapshot

Previously specified limits: 5-second timeout per request, 30-second total budget, no redirects, retries, credentials, provider/OAuth requests, DB/config writes or process changes. If the endpoint is unavailable, stop; do not start/restart Consumer or Adapter. This observation still requires its own explicit operator authorization. General project autonomy is not that authorization.

### Issue #82 — Source-Time provenance (latest design checkpoint)

Issue #82's Steps 1–18 record the official schema/portal/SDK/community evidence survey. Step 18 is marked PASS for the breadth of the documentation survey, but the endpoint extraction gate remains BLOCKED. The design baseline is complete; missing authoritative provider temporal semantics—not missing coding effort—is the blocker.

Current endpoint disposition:
- ka90005: request date is YYYYMMDD; response cntr_tm is HHmmss. The date-to-row binding, timezone and event-vs-aggregate/observation meaning are not authoritatively established. HOLD / CANDIDATE ONLY; no extraction.
- ka20001: response tm_n is HHmmss with no proven response date/timezone or event/observation semantics. UNSUPPORTED for the current 300-second Source-Time gate.
- ka10051: no response timestamp/date field in the pinned official schema. base_dt is a request input, not response Source-Time. UNSUPPORTED.
- No endpoint currently qualifies for approved Source-Time extraction under the current evidence.

Evidence collected:
- Pinned first-party Kiwoom REST API repo revision: c7a3d25449ed4b4238bef378780c41103c67b9e9.
- Official schema: kiwoom/_data/kiwoom_api_spec.json, blob 15ee3a916d266a0e4c0a4f77e286e4ec9017ca84.
- Full pinned JSON survey covered 337 API entries. It found 15 response-field occurrences in YYYYMMDDHHmmss format, 64 HHmmss-style occurrences and 7 HH:mm occurrences. Shape/labels do not establish timestamp semantics.
- First-party examples mostly pass row values through; they do not define timezone, row-date binding, event-vs-bar/aggregate meaning, bar finalization/correction or provider publication time.
- Secondary wrappers, mirrored docs, AI-generated examples and community snippets are lower-quality evidence and must not be used to promote an extractor.
- Candidate-only fields/endpoints identified by the survey include ka10079, ka10080, ka20004 and other date/time candidates. None is approved merely because a field looks complete.
- Request-date concatenation, neighboring-row inference, local-machine DateTime.Today fallback and top-level/nested date combination are prohibited.
- The generic Gateway REST capture builder remains fail-closed: source_time_raw=None, source_time=None, source_time_quality=MISSING; received_at is stored separately.

Official Q&A:
- An operator-provided portal screenshot records the question “키움 REST API 데이터 시간 기준 문의” as posted on 2026-11-10 at 12:10.
- The screenshot did not expose a ticket/reference number or direct post URL. No technical response has been evidenced in Issue #82 through Step 18.
- The prior first-party repository support response only routed users to the official portal Board > Q&A; it was not a technical answer.
- Do not submit another generic inquiry. When the official reply arrives, record its exact text, reply timestamp and post URL/reference in Issue #82 before reconsidering any endpoint.

Frozen Source-Time policy:
- MAX_AGE_SECONDS=300 remains unchanged.
- received_at is transport receipt time only and must never substitute for provider Source-Time.
- Missing, malformed, timezone-naive, ambiguous, unbindable, future or stale timestamps remain fail-closed.
- Receive-time freshness is a separate policy and is not authorized by this design.
- Do not retrofit or upgrade the completed capture.

Issue #82 synthetic contract test:
- Test-only branch: test/issue82-source-time-synthetic-contract-20261110.
- Tested HEAD: ad41ecefddc7936ceaa8261a5650dfd54987ce81.
- File: 08_Tests/unit/contracts/test_source_time_synthetic_contract.py.
- Operator revalidation in a fresh detached worktree: 46 passed in 0.10s, Python 3.12.10, exit 0, clean worktree.
- This is synthetic fail-closed contract coverage only. It does not establish provider semantics and is not a production implementation branch.

### Issue #23 — Futures history continuation

- Gateway PR #24 contains bounded serial continuation handling for opt50011 / opt50029, with fail-closed completion metadata and runtime-free synthetic coverage.
- Recorded Gateway Windows x86 publish/self-test passed at the implementation head; paired Futures PR #25 has 18 focused tests passed at its recorded exact head.
- Real deployed-OCX acceptance remains NOT RUN: actual continuation page delivery, terminal sPrevNext, timeout/late-callback quarantine, ordering and row/count contract still require separately controlled runtime acceptance.
- Issue #23 and the paired PRs remain open/draft/unmerged; do not start a second OCX session, relogin or restart Adapter to test this.
- Night futures OpenAPI+ callback for A016C000 is officially unsupported / data consistency not guaranteed per the recorded Kiwoom response. Do not add FIDs, re-register, relogin or restart Adapter as a workaround.

## 5. Gateway normalization — three-stage execution register

The current consolidated plan is on PR #75, file:
01_Docs/GATEWAY_NORMALIZATION_3_STAGE_EXECUTION_PLAN_2026-11-05.md

- Stage 1 — Shared Adapter / Consumer path: PARTIAL / BLOCKED. Existing evidence does not yet prove same-run Adapter callback delivery, exact running Consumer imported-source/config identity, or complete KOSPI/KOSDAQ Consumer snapshot acceptance. BWU-19 remains gated.
- Stage 2 — Source-Time / freshness / Futures history: PARTIAL / BLOCKED. The 300-second policy stays fixed; Source-Time semantics remain unresolved; deployed-OCX continuation acceptance is not run.
- Stage 3 — Cross-project operational acceptance: BLOCKED / NOT STARTED until Stage 1 and Stage 2 prerequisites are accepted.

Reuse recorded exact-head validation results:
- PR #76 reconnect path preserves optional market-capture args and PYTHONPATH; exact-head SafeOffline focused validation: 3 passed.
- PR #77 adds --disable-openapi-bridges for isolated Consumer acceptance while preserving default behavior; exact-head focused tests: 24 passed, 1 warning; compileall and diff checks passed.
- These are offline code checks, not live Consumer acceptance.

## 6. Current PR / branch inventory

The following are observed open PRs; titles and recorded validation summaries should be re-read before acting:
- #67 — BWU-17 harness/window and capture evidence; Draft/Open/Unmerged.
- #68 — BWU-18 offline Source-Time/cursor verifier; V10 recorded PASS_LIMITED for the specific earlier capture.
- #70 — V10 handoff backup; superseded by this 2026-11-10 handoff.
- #71 — BWU-19 / Source-Time continuation review; reuse its existing checklist and evidence.
- #72 / #73 — repository normalization documentation and stale-reference review.
- #74 — Adapter/Consumer runtime identity review and official night-session support reply record.
- #75 — authoritative three-stage documentation execution plan.
- #76 — Consumer reconnect market-capture argument preservation; offline focused validation passed.
- #77 — Consumer bridge opt-out for isolated acceptance; offline focused validation passed.
- #78 — RawCapture market metadata preservation; focused capture/collector tests 35 passed at tested HEAD b5796bb21f95370e9f5dfcf915551b796b2652d3. The earlier full-suite run on a prior HEAD had 603 passed / 3 failed / 9 warnings, and the same three failures reproduced at its base; the full suite was not rerun at the latest PR head.
- #80 — snapshot schema timestamp metadata alignment; exact recorded head adce5542db0cec30615c650af72649c2540ecf4e had integration 2 passed and schema-contract 4 passed; Draft/Open/Unmerged. Issue #79's contract decision and review must be respected; do not merge or change frozen runtime freshness.
- #81 — common private-project operating guide update; documentation-only, recorded 1 commit ahead / 0 behind main, no runtime/source change; Draft/Open/Unmerged.
- #24 — bounded futures history continuation implementation; runtime acceptance remains pending.

Do not assume any PR is merge-ready solely because its focused offline tests passed. Do not retarget, promote, approve, merge or close these PRs as part of ordinary handoff work.

## 7. Working procedure for the next chat

1. Start with GitHub-only verification: re-read Issue #82's newest comments and check whether Kiwoom posted a technical answer to the 2026-11-10 Q&A. Do not repeat the already completed public-source survey unless new official material has appeared.
2. If no authoritative answer exists, retain the endpoint decisions and the 300-second fail-closed rule. Do not write a Source-Time extractor.
3. Continue Issue #22 from the existing BWU-19 checklist and PR #71 evidence. Do not run the five-GET Consumer observation without its exact separate authorization. Do not start/restart any process if the port is unavailable.
4. Review open PRs #78 / #80 / #81 only for their declared scope and exact-head evidence; preserve Draft/Open/Unmerged and Main unchanged.
5. Keep Issue #23 real OCX acceptance held until a separately approved, tightly bounded plan exists.
6. Advance Stage 3 only after Stage 1 and Stage 2 acceptance gates have direct evidence.
7. If local work becomes essential, inspect the canonical path and git status first, preserve all existing material, then provide one grouped PowerShell procedure pinned to exact SHAs. Report actual output; never infer execution from command preparation.

## 8. Completion reporting

For every step, record:
- exact repo / branch / HEAD / file scope;
- the observation or modification actually performed;
- exact command and test result where applicable;
- evidence URL or sanitized log path;
- what the evidence proves and what it does not prove;
- next remaining gate and any separate operator authorization required.

Distinguish design, implementation, offline validation, local runtime observation and operational acceptance. A design PASS or test PASS is not a live integration PASS.

**Current completion state: PARTIAL.** The documentation/source audit and synthetic fail-closed tests are recorded. Source-Time extraction, BWU-19 Consumer runtime acceptance, all-market freshness and end-to-end readiness remain blocked/not proven.
