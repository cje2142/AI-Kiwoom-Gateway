# GitHub-First Remaining Work Plan — AI-Kiwoom-Gateway

Date: 2026-10-19
Status: PLAN / NO IMPLEMENTATION IN THIS CHANGE
Baseline main: c04b3ab6c58a0a218e25afa577f133ef6a237718
Scope: GitHub-only planning and code/docs/test review until the final consolidated local validation gate. GitHub Actions are not used.

## 1. Purpose and frozen boundary

AI-Kiwoom-Gateway is the shared read-only Kiwoom connectivity/data-transport infrastructure for AI-Futures-Trading-Master and AI-Trading-Market-Master.

Gateway owns:
- Shared Kiwoom REST/OpenAPI+ connection and login-state observation.
- The one shared Windows OpenAPI+ Adapter lifecycle, duplicate prevention, local transport/API, health/diagnostics and controlled recovery.
- Common event receive/buffer/sequence/continuity and transport-level contracts.
- Stable, versioned, read-only API contracts and infrastructure quality metadata.

Consumer projects continue to own their schedules/runners, selection of needed data, domain persistence, freshness/quality/readiness for their use case, strategy and output semantics. In particular, AI-Kiwoom-Daily-Automation remains owned by AI-Futures-Trading-Master.

Frozen safety invariants:
- read_only=true
- execution_enabled=false
- orders_authorized=false
- automatic login/restart remain disabled
- localhost-only Adapter/Consumer bindings
- no orders, deployment, runtime or scheduler changes without explicit separate approval
- no GitHub Actions

The v0.1 read-only data contract remains frozen. Any contract change must be versioned/reviewed, not silently widened.

## 2. Current baseline confirmed from GitHub

- Main HEAD at planning time: c04b3ab6c58a0a218e25afa577f133ef6a237718.
- Roadmap reports Phase 0-7 required v0.1 read-only gates complete, contract freeze dated 2026-09-28, execution review/Phase 8 locked.
- Main commit c04b3ab includes the Issue #4 stale market/sector diagnostic-notification fix; it adds two publish calls and the four-case synthetic test matrix. PR #21 merged 2026-10-18 with exact-head Windows SafeOffline evidence (417 Python tests), and Issue #4 is closed.
- PR #19 was superseded and closed without merge; do not revive its old behavior.
- PR #20 is a Draft documentation-only handoff backup; it is not merged and should not be merged blindly because its candidate base is historical.
- Issue #23 tracks research history pagination/continuation for opt50011 and opt50029.
- Issue #22 tracks the KOSPI/KOSDAQ Consumer market snapshot 404 diagnosis.
- Issue #9 tracks separately approved live stock ingestion acceptance. It is not approval to perform live activity.
- Issue #11 is a process-safeguards review; preserve it as a record, and do not turn it into unrelated code work.

Primary references:
- README: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/main/README.md
- Roadmap: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/main/01_Docs/ROADMAP_v0.1.md
- Ownership model: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/main/10_Ops/architecture/GATEWAY_OPERATING_MODEL.md
- Shared runtime policy: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/main/01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md
- SafeOffline guide: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/main/10_Ops/SAFE_OFFLINE_LOCAL_VALIDATION.md
- Current handoff draft: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/20
- Continuation issue: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/23
- Market snapshot diagnosis: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22
- Live stock acceptance gate: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/9

## 3. Staged execution plan (do not create sub-issues for every step)

### Stage 1 — Canonical baseline and issue triage (GitHub-only; no source mutation)
1. Use current main SHA above as baseline; refresh it immediately before any later mutation.
2. Preserve Issue #23 as the single tracker for opt50011/opt50029 continuation handling; do not make a duplicate issue.
3. Preserve Issue #22 for market snapshot 404 diagnosis; do not imply an existing root cause.
4. Treat Issue #9 as a separate, explicit live-stock acceptance gate. No live subscription/restart/relogin/deployment is authorized here.
5. Mark Issue #4 work complete based on merged PR #21; keep PR #19 closed/superseded and PR #20 as a separate draft backup.
6. Record this plan in an existing handoff/issue, not by editing the frozen contract or adding a new planning issue.

Exit criteria:
- Current main SHA and relevant issue/PR state recorded.
- Each remaining work item has one owner/tracker.
- No duplicate issue/branch/PR created for the same work.

### Stage 2 — Pagination API contract decision (GitHub-only)
Owner: Gateway; coordinate with Futures Master as consumer.
Tracker: Issue #23.
1. Read the exact current Adapter method and all relevant OpenAPI+ request/response helpers.
2. Agree whether Gateway returns a fully combined, complete response or an explicit page-wise contract. Preferred consumer contract: Gateway handles TR continuation internally and exposes completion/row-count metadata, provided page requests can be serialized safely in the existing OCX STA model.
3. Define bounded maximum pages/rows, request-spacing/backoff, timeout and failure behavior; deduplicate by stable record identity while preserving source ordering and timestamps; indicate incomplete/truncated results explicitly.
4. Verify opt50029 time-unit semantics. Source currently sets 시간단위="5" while consumer calls variants named OPEN_PLUS_5/10/15 and filters by exact target bars. Resolve whether the name/config is consistent with actual TR semantics before implementation.
5. Do not remove Collector guards in the consumer project until the gateway contract proves complete pagination.
6. No live requests, no binary build/deploy, no Gateway restart. Source research and proposed tests only.

Exit criteria:
- A decision comment on Issue #23 names the API behavior, error semantics, limits, contract/version implications and owner.
- Ambiguities about opt50029 time-unit semantics are resolved or explicitly left as a blocking decision.

### Stage 3 — Implement Gateway pagination on a separate branch/PR (GitHub-only source work)
Only after Stage 2 contract is clear.
1. Create one new branch from the then-current main; never edit main directly.
2. Implement the smallest change in ResearchHistoryProbe/related adapter helpers for both opt50011 and opt50029.
3. Keep OpenAPI+ calls serialized through the existing adapter/STA lifecycle; do not introduce another OCX process or login.
4. Add deterministic/synthetic tests where architecture allows: continuation empty/0, continuation 2 then completion, multi-page merges, maximum-page hit, timeout/request failure, duplicate rows, ordering, correct row_count, and non-exposure of partial success as complete.
5. Ensure errors return explicit incomplete/error status, rather than silently accepting a continuation="2" page as complete.
6. Preserve common API fields and compatibility; if a response schema change is unavoidable, version/document it.
7. Update only the issue/PR notes required to explain evidence; no general architecture rewrite.

Exit criteria:
- One narrowly scoped PR with source, tests and contract note.
- Tests demonstrate complete/incomplete behavior.
- No behavior promotes research features or exposes execution/order methods.

### Stage 4 — Diagnose Consumer KOSPI/KOSDAQ snapshot 404 (GitHub-only; keep separate from pagination)
Tracker: Issue #22.
1. Trace current Adapter callback kinds through Raw event extraction, mapping, Consumer bridge/runtime ingestion and accepted snapshot construction.
2. Use synthetic tests and source-level evidence first; determine which required source events are absent for each market: PROGRAM_FLOW, MARKET_INDEX_BREADTH and MARKET_INVESTOR_FLOW.
3. Verify supported Adapter event codes exist and are actually mapped/forwarded; distinguish advertised capabilities from actual snapshot payload.
4. If a new common event transport capability is required, scope that separately in Gateway; if it is only consumer ingestion/persistence/readiness, send the fix to the owning consumer repository.
5. Do not restart Adapter or alter market-data registrations during the diagnosis.

Exit criteria:
- Issue #22 has a supported lowest-failed-layer finding with source/test evidence and clear ownership.
- No guessed root cause or unsupported claim that a 404 is fixed.

### Stage 5 — Review existing security/ops gates and stale handoffs (GitHub-only)
1. Confirm the current validator still checks safety flags, prevents main-branch execution, preserves untracked artifacts and isolates x86 build outputs.
2. Refresh documentation that is demonstrably stale (PR #20 handoff SHA and issue/PR state) only when there is substantive reason; retain PR #20 as backup until its content is reviewed against current main. Do not merge it blindly.
3. Keep Issue #9's live stock gate open until explicit symbol/window approval and separate live acceptance evidence exist.
4. Preserve Issue #11 as process safeguards; no cross-project edits or filesystem recovery work under this plan.

Exit criteria:
- Existing local-validation guide is accurate against current code and main SHA.
- Draft backups and superseded PRs are clearly marked, not merged/deleted blindly.
- No live operational gate is accidentally treated as completed.

### Stage 6 — One consolidated final local validation pass (only unavoidable local step; defer until all code changes are ready)
GitHub Actions remain unused.
1. Freeze the selected candidate PR SHA(s); check out or create one isolated non-main worktree after inspecting the user's existing workspace and preserving modified/untracked files.
2. Run the existing `10_Ops/scripts/validate_local.ps1 -Profile SafeOffline` once against the final combined candidate tree after all source/test changes have landed on the candidate branch.
3. Review summary.md and results.json; require git checks, focused tests, full Python suite and isolated win-x86 publish/self-test to pass (optional skips must be explained).
4. If failure occurs, stop and identify the exact cause. Fix only confirmed defects and rerun the necessary focused check; rerun the consolidated validator only for a changed final candidate SHA.
5. User-run local evidence must include exact HEAD SHA, command, exit code and report path. This is not live OCX acceptance.
6. Do not start/restart Gateway/Consumer, log in, subscribe stock symbols, capture production data, deploy DLL/EXE or place orders.

Exit criteria:
- Exact candidate SHA is validated offline.
- Summary/results evidence is committed or linked to the PR/issue without uploading raw high-frequency data or secrets.
- No GitHub Actions used.

### Stage 7 — Review, merge and post-merge check (GitHub-only)
1. Review the exact diff and test evidence.
2. Wait for explicit operator approval before merge; do not auto-merge.
3. After any approved merge, fetch main SHA/tree and each changed file from GitHub; verify it matches the tested candidate tree/source.
4. Update Issue #23 and the canonical handoff with actual merged SHA and evidence.

Exit criteria:
- Merge only after explicit approval.
- Remote main and changed files re-read after merge.
- No unsupported claims of live runtime verification.

### Stage 8 — Separate live acceptance gate (last; explicitly authorized separately)
Tracker: Issue #9 for stock ingestion, and separate operational retest evidence for the continuation fix as appropriate.
This stage is outside the GitHub-only implementation plan and must not run unless the operator separately approves the exact scope/window/symbols.
- Preserve existing Gateway session if healthy.
- Use the current logged-in shared runtime; no second OCX process, duplicate login or automatic restart.
- Capture before/after Adapter and Consumer health, processes, event counts/sequences/timestamps, quality history and bundle/snapshot generations.
- Stop if any unexpected symbol, missing sequence progress, incomplete continuation, altered safety flag or hash mismatch occurs.
- Execution/orders remain disabled.

## 4. Consolidated completion definition
Gateway remaining work is complete only when:
- Issue #23's pagination contract is decided and implemented with bounded, explicit completeness semantics plus regression coverage.
- Issue #22 has an evidence-based root cause and an owner-aligned disposition (fixed in Gateway only if it is a shared infrastructure boundary).
- SafeOffline passes on the exact final candidate SHA with report evidence, without GitHub Actions.
- Review and explicit merge approval are obtained, and remote main is re-verified after merge.
- Issue #9 live stock acceptance remains explicitly separate; the read-only source/test milestone must never imply live OCX acceptance.
- Execution/order safety invariants remain disabled throughout.

## 5. Current status
- Plan created from GitHub sources only.
- No source/runtime/config/contract files changed in this planning step.
- No local command run.
- No GitHub Actions run.
- The only remote writes planned are the handoff/issue record updates when approved; source implementation waits for Stage 2 contract clarity.
