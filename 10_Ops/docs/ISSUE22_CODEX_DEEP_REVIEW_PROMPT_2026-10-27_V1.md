# Codex Deep Review Request — AI-Kiwoom-Gateway Issue #22

작성 기준: 2026-10-27 KST. 목적은 저장소의 실제 소스와 근거를 대조해 프로젝트 목표, 아키텍처, 구현/운영 상태, 해결되지 않은 장애, 승인 게이트 및 대안을 심층 검토하고 증거 기반 해결 계획을 제안받는 것이다.

## 0. 작업 지시

이번 요청은 조사·진단·컨설팅이다. 즉시 코드를 수정하거나 운영을 실행하지 않는다. 저장소를 실제로 읽고 현재 상태를 확인한 뒤 FACT / INFERENCE / UNKNOWN / RECOMMENDATION / NEEDS APPROVAL을 구분한다. 충분한 근거가 없으면 root cause나 복구 성공을 선언하지 않는다.

순서: (1) 현재 저장소/브랜치/Issue/PR/문서/코드 확인 (2) 아키텍처 및 데이터 흐름 재구성 (3) 장애 가설별 증거와 미확인 사항 분석 (4) 해결 옵션 비교 (5) 안전한 단계별 실행·검증 계획 (6) 다음 단일 작업과 근거 제시. 접근할 수 없는 정보는 미확인으로 기록한다. 아래 요약과 현재 저장소가 다르면 drift를 보고하고 기존 근거를 조용히 덮어쓰지 않는다.

## 1. 프로젝트 정보

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Issue: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22
- Tracking branch: `docs/issue22-stepwise-plan-20261026`
- Canonical local path to preserve: `D:\chatgpr\AI-Kiwoom-Gateway`
- New-chat handoff: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_NEW_CHAT_HANDOFF_2026-10-27_V1.md
- Big-work-unit ledger: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md
- R3 policy interview: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_BWU05_R3_POLICY_INTERVIEW_2026-10-27_V1.md
- Also read current runtime acceptance/authorization packet, BWU-05 entry checklist, BWU-06 E1–E12 matrix, grouped local-validation manifest, R1 technical review, R2 input approval review and relevant Issue #22 comments.
- Recheck current states; do not rely on stale summary alone. Issue #22 was last confirmed OPEN in the records available here.

## 2. Project purpose and intended architecture

AI-Kiwoom-Gateway is the shared Kiwoom connectivity and data-transport layer. Read the current README and operating-model/runtime-policy documents, then map the actual code for:

- Kiwoom REST API and the Windows-only Kiwoom OpenAPI+ (OCX) Adapter.
- Shared session/Adapter lifecycle, REST request builders/collectors, canonical event contracts, normalization and data-quality gates.
- Event bridges/buffers, optional raw-capture SQLite poller, ConsumerRuntime, in-memory market state, market snapshot builder and Consumer API/diagnostics.
- Downstream consumers AI-Futures-Trading-Master and AI-Trading-Market-Master.

Answer using concrete code evidence: Who owns the Market Snapshot? Does the implemented path truly connect REST TR response → canonical market event → bridge/poller → ConsumerRuntime → snapshot builder → API? What does the OpenAPI+ stock/futures callback path supply, and how is it separate from market-level REST inputs? What is the Raw-capture DB’s role and what changes when its poller is enabled? Is there a mismatch between README “implemented/production promoted/ready” language and the Issue/runtime evidence due to differing source versions or deployment scope?

## 3. Known historical symptoms and hypotheses to revalidate

These are investigation leads, not assertions of current state.

### 3.1 Consumer snapshot 404

- Historical Consumer logs from 2026-10-15 to 23 reportedly showed `/health` 200 while KOSPI/KOSDAQ snapshot routes repeatedly returned 404. `/v1/diagnostics/market-ingest` reportedly returned 404 on 2026-10-22/23.
- Source review recorded that the snapshot route returns 404 when `ConsumerRuntime.market_snapshot(market)` is `None`. This identifies missing in-memory snapshot state at request time, not necessarily the upstream root cause.
- Earlier source-level investigation suggested REST market request builders exist but the older Consumer entrypoint/Adapter bridge may not feed canonical market events into ConsumerRuntime. This is a hypothesis, not live-root-cause proof.
- Reinspect current code, exact refs, entrypoints and configuration before retaining or rejecting this hypothesis.

### 3.2 Runtime/source/config drift

- Previously observed local checkout HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`; previously observed GitHub `main`: `cc4d749c024caf7a659a876cbb8f28470c81b33b`. They differed at that time.
- The local app/runner reportedly matched local HEAD but lacked the diagnostics route and market-capture ingestion. Then-current `main` reportedly had diagnostics and optional raw-capture poller, but capture was disabled by default and DB path was not configured.
- A prior read-only preflight found no PID record 3284 and no listener at port 18766. This is point-in-time evidence, not current state.
- Do not start or inspect live runtime as part of this review; treat runtime identity as unknown unless existing evidence proves it.

### 3.3 `events_rejected=198`

The historical aggregate of 198 rejected events reportedly lacks retained per-event evidence. Do not fabricate a retrospective explanation or claim new counters explain old events. If necessary, retain “historically unexplained” as the honest result.

### 3.4 Existing offline test evidence (revalidate exact refs, do not rerun needlessly)

- PR #52 HEAD `6f13694b61706d4b23973e2088183614921ab58a`: recorded 129 passed.
- PR #53 HEAD `0bfae4f62baaf96134619878a8978697e0a86ab0`: recorded 135 passed.
- PR #54 HEAD `2ddd5350c58adc72b7f4c9b637426890649746d6`: recorded 141 passed, 1 warning.
- PR #55 is a runtime-observation approval-packet documentation change. A predecessor test bundle was recorded as 141 passed, but the current docs-only head was not retested. Its opt-in HTTP probe attempt failed during HttpClientHandler initialization before any request; no response statuses were obtained.
- PR #56 HEAD `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`: recorded 142 passed, 1 warning; diagnostics nested-field allowlist hardening.
- Exact results attach only to their exact refs. These tests are offline/synthetic and do not prove live Consumer recovery. Avoid redundant test runs unless a ref changed or targeted evidence requires them.

## 4. Existing policy decisions — preserve and check scope

- I-01 A: fail closed for stale/missing timestamps, malformed schema, sequence/cursor or storage/persistence uncertainty; no automatic retries, silent skip, backfill, cursor reset or retry of uncertain writes; stop on HTTP 429/auth errors; resume only after operator review and separate approval.
- I-02 A: official KRX trading/holiday calendar, checking relevant official exception notices.
- I-03 A: proposed operating window 09:00–15:30 KST only on officially confirmed KRX trading days. This does not authorize a run/schedule.
- I-04 A: after R1 proves the exact API variant, use only that variant’s official hard limit. Provisional serialized pacing ≤1 data request/sec, no bursts or parallelism, stricter official limit wins. Internal hourly/run quota remains unapproved.
- I-05 A: one token manager per approved environment/credential identity; reuse valid token and coordinate concurrent issuance; at most one planned renewal attempt 5 minutes before `expires_dt` (provisional internal design value, not Kiwoom-mandated); no automatic retries; stop dependent collection and require review on token/auth/429/malformed/ambiguous outcomes.
- I-06: the available interview document contains options and recommendation but was last assessed as unanswered; recheck latest comments. Do not select I-06 on the operator’s behalf.

Non-negotiable invariants:
- Preserve official P1–P10 rules and maximum freshness of 300 seconds.
- Recorded 600-second cadence conflicts with 300-second freshness; 240 seconds is an unapproved proposal. Do not silently select either.
- Keep `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`; official market capture disabled unless separately approved.
- Do not guess the real Raw SQLite path, cursor, `max_age_sec`, API/auth variant, request/OAuth budgets, owner, alert route, evidence path or retention duration.
- Five-minute token renewal margin is an internal proposal, never describe it as a provider rule.

## 5. Major work stages / blockers

Independently verify these statuses against current files, Issue comments, source and PR refs; report drift.

| Stage | Previously recorded status | Required exit evidence |
|---|---|---|
| R1 source/runtime/config and freshness design | PARTIAL / BLOCKED | Exact source candidate SHA and ancestry; independent loaded-runtime identity method; reviewed config revision/hash/safe flags; source_time/received_at semantics; feasible cadence under 300s |
| R2 Raw SQLite provenance/cursor/max age | BLOCKED | Operator-approved real path/provenance; explicitly approved metadata-only read; explicit `start_after_sequence >= 0`; positive justified `max_age_sec` |
| R3 operations policy and permissions | IN PROGRESS / BLOCKED | Complete policy details and explicit monitoring/evidence-retention decisions; separate permission for probe and service lifecycle |
| R4 integrated entry-gate review | WAITING | R1–R3 evidence and approvals all pass, or missing fields explicitly remain blocked |
| R5 grouped isolated local run | NOT AUTHORIZED | Only after R4 passes; fresh isolated clone/worktree, exact refs, scoped tests, diff checks, approved metadata-only checks, preserved transcript |
| R6 optional loopback probe | NOT AUTHORIZED / CONDITIONAL | Separate explicit approval, current preflight proves listener already exists, loaded runtime/config identity independently proven; if no listener, skip, never start/restart Consumer |
| R7 E1–E12 recovery adjudication | BLOCKED / RECOVERY NOT PROVEN | Real timestamped artifacts for all required gates; no silent waivers |
| R8 final handoff/closure | NOT READY | Evidence review and recovery criteria pass; keep Issue #22 open until then |

## 6. Required PR #52–#56 review

Fetch current metadata, exact head/base SHAs, changed-file lists, dependency ancestry, comments and recorded tests. Previously these PRs were to remain Draft/Open/Unmerged; do not merge, retarget, or change PR state. If current state differs, report drift only.

Assess:
1. Are the PR boundaries and dependencies appropriate? Identify duplicated scope, missing implementation, stale-base or dependency risks.
2. Are diagnostic additions alone sufficient, or is a market REST/capture-to-ConsumerRuntime ingestion path still missing?
3. Does PR #56’s allowlist protect against nested data leakage and schema drift, unknown enums and serialization errors?
4. Does PR #55’s bounded five-GET proposal adequately constrain operations before explicit approval?
5. What can be learned via GitHub-only static review without merge/retarget? Distinguish code change needs from evidence/policy-only blockers.

## 7. Required consulting report

Write a Korean report with English technical terms as helpful, organized as follows:

### A. Executive summary
Project goal/current state, whether root cause is confirmed, top 3–5 blockers, recommended and discouraged approaches.

### B. Architecture and data-flow reconstruction
Concrete file paths, classes/functions, entrypoints; REST collector → response → canonical event → bridge/poller → ConsumerRuntime → snapshot builder → API; separate OpenAPI+ stock/futures route; storage/replay and ownership/process boundaries. Attach exact SHA/path/PR/Issue evidence.

### C. Evidence matrix
For each claim: status CONFIRMED / LIKELY / UNKNOWN / CONTRADICTED, exact source/path/symbol/SHA/log/test, missing proof, safe next verification.

### D. Competing root-cause analysis
Evaluate at least: missing REST ingest wiring; capture disabled or DB path missing; loaded source/config drift; event type/market key/gate/timestamp mapping; bridge exception/delivery/process lifetime; diagnostics and snapshot route version mismatch; builder/time semantics; and the limited diagnostic meaning of 404. For each hypothesis provide evidence for/against, missing evidence and smallest discriminating test. Design-only for any live test that has not been approved.

### E. At least three solution options
Compare (A) minimal wiring that preserves existing components, (B) explicit read-only Raw capture DB poller/bridge, (C) separate REST collector supervisor/ingestion component. Compare scope, compatibility, operational complexity, freshness, duplicate/sequence risks, retry/provider limits, observability, rollback and test cost. Do not fabricate scores. Recommend a path with rationale; do not implement it yet.

### F. Freshness/cadence feasibility
Analyze 300-second max vs 600-second cadence; do not approve 240 seconds by assumption. Identify missing quantities: target count, latency per target, source timestamp semantics, official rate limits for the actual API variant, session window, token cost, scheduler/poll overhead, error budget. Describe minimum measurement needed for a valid decision without changing P1–P10 or freshness 300 seconds.

### G. Recovery and validation plan
Separate static source review, synthetic tests, exact-head offline tests, diff/static checks, approved metadata-only preflight, separately approved five-GET loopback probe, and E1–E12 adjudication. Define entry criteria, artifacts, pass/fail/block conditions, retained logs and stop behavior. Do not equate offline PASS with live recovery or rerun tests unnecessarily.

### H. Security and operations
Token/credential hygiene, single-flight token acquisition, no automatic retry, stop-on-429/auth; data minimization/diagnostic allowlist; redacted logs/retention; shared Gateway ownership; no DB content access without approval; safe flags; blast radius, rollback and stop behavior.

### I. Phased plan
For each stage list purpose, GitHub-only/local, required approval, deliverable, verification, completion criterion and next stage. Keep local work grouped into one PowerShell batch only after R4 approval. Name the next smallest single task.

### J. Operator decision packet
Ask only essential missing decisions, one at a time, with recommended A/B/C options. Do not re-ask I-01 to I-05. Recheck whether I-06 is still unanswered; if so, present I-06 first but do not select it without an explicit user reply. Clearly separate policy preference from operational execution authority.

### K. Final recommendation
One recommended option and evidence, currently permitted work, blocked work, minimum evidence required to declare recovery, residual risks and one next action.

## 8. Safety constraints — absolute for this request

This is diagnosis and consulting only. Do not interact with operations to obtain evidence.
- No GitHub Actions or workflow reruns.
- No PR merges, retargets, PR state changes, changes to `main`, or Issue #22 closure.
- No local commands or PowerShell; do not modify the canonical local checkout/files/logs.
- Do not start/stop/restart Consumer, Adapter, Gateway or other services.
- Do not run the five-GET HTTP probe.
- Do not access Production DB content, copy or dump a DB.
- Do not call Kiwoom REST/provider/OAuth or access credentials/tokens.
- Do not enable collector/capture or change config, cursor, cadence, freshness, quota, session policy, process/service, port/PID/firewall.
- Do not delete/reset/clean evidence, artifacts, backups or repository state.
- Preserve `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`.
- Do not override P1–P10 or 300-second freshness.
- If README “ready/promoted” conflicts with runtime evidence, investigate version/scope mismatch; never treat it as permission to enable behavior.

## 9. GitHub-only investigation checklist

Read current versions of README; Gateway Operating Model; Shared Gateway Runtime Policy; contract/field registry; Consumer API/runtime/snapshot builder; REST builders/collectors for `ka90005`, `ka20001`, `ka10051` and actual orchestration/scheduling; `SQLiteMarketCapturePoller` and its config/schema/cursor/freshness/tests; Adapter `OpenApiHostForm.cs`, `LocalStatusServer.cs`, Consumer entrypoint and stock/futures bridges; Issue #22 comments; handoff/ledger; BWU-05 review/checklist; runtime authorization packet; R1/R2 reviews; grouped test bundle; E1–E12 matrix; PR #52–#56 changes and dependency ancestry; branch diffs among main, tracking branch and PR heads. Search every relevant config key/source path before claiming something is absent; a search miss does not prove absence. Inspect existing tests to find minimum coverage gaps.

## 10. Reporting standard and completion criterion

Use Korean as primary language, English technical terms where useful. Cite concrete file paths/symbols/SHA/Issue/PR links. Keep FACT / INFERENCE / UNKNOWN / RECOMMENDATION / NEEDS APPROVAL separate. State source-state drift explicitly.

Completion means a evidence-backed report with reproducible data-flow map, evidence matrix, competing root-cause hypotheses, at least three option comparisons, safe phased recovery plan, unresolved operator decisions and one next action. **Do not claim live recovery without independent runtime evidence.**