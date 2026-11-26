# AI-Kiwoom-Gateway — Project Continuation Handoff V10

- 기준일: 2026-11-04 (KST)
- Repository: cje2142/AI-Kiwoom-Gateway
- Backup branch: docs/handoff-continuation-20261104-v10
- Branch base (main at backup creation): 8f06d39a14a193ab9265caaa127bddc88b7a1715
- Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`
- Main unresolved work: [Issue #22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
- State: **PARTIAL — BWU-17 capture/persistence PASS; BWU-18 PASS_LIMITED; all-six-input freshness NOT PROVEN; BWU-19 BLOCKED/NOT RUN; BWU-20 NOT READY.**

## 1. Mandatory project references

Before further work, re-read the current `main` versions of:

1. `PROJECT_INSTRUCTIONS.md`
2. `PROJECT_OPERATING_GUIDE.md`
3. `README.md`
4. `10_Ops/architecture/GATEWAY_OPERATING_MODEL.md`
5. `01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md`
6. Issue #22 and current PRs #66–#69.

The project operating guide makes ChatGPT the execution lead for ordinary analysis, design, isolated changes, tests and records. Avoid repeated approval requests for ordinary technical work; obtain approval for high-risk actions and never report an unexecuted task as complete.

## 2. Non-negotiable safety and repository constraints

- Do not add or run GitHub Actions.
- Do not modify `main`, merge/retarget PRs, close Issue #22, deploy, enable operational configuration, or perform irreversible cleanup without explicit approval.
- Keep `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, and auto-promotion disabled.
- Official market-capture configuration remains default-off. A one-shot approval applies only to its exact run/window and is not reusable operational authorization.
- Never expose or store App Key, App Secret, OAuth token, account number, password or personal account data in GitHub, logs or chat. Check presence only without printing values.
- Keep OpenAPI+ Adapter / shared session lifecycle Gateway-owned. Reuse a healthy READY/PRODUCTION/RealtimeRegistered session. A Consumer 404 alone does not justify Adapter restart or relogin.
- Diagnose the lowest failed layer first: downstream consumer → Consumer → Adapter → OpenAPI+.
- Keep localhost-only transport, manual OpenAPI+ login, duplicate-run protection and protected checkpoints (10:00, 11:00, 13:00, 14:00, 15:00, 15:30 KST ±10 minutes).
- Never reset/clean/delete the canonical checkout, pre-existing tracked changes, untracked files, databases, logs, worktrees or run directories. Local validation must use a fresh isolated clone pinned to exact SHAs.
- Preserve the 300-second freshness ceiling. Never substitute received_at, capture_completed_at, normalized_at or request base_dt for source_time.

## 3. Ownership and architecture boundary

Gateway owns shared Kiwoom REST/OpenAPI+ connectivity/authentication observation, shared Adapter lifecycle, localhost transport/API, common event reception/buffering, normalization contracts, infrastructure diagnostics and controlled shared-runtime recovery.

- AI-Futures-Trading-Master owns Futures strategy/risk/research/validation and its daily automation, scheduler, runner and artifacts.
- AI-Trading-Market-Master owns Korean equity market/sector/stock analysis, feature/readiness semantics, persistence and dashboard.
- Each Consumer owns its own symbol/event selection, persistence and domain freshness/quality/readiness.

Do not conflate Gateway READY, raw callback received, parsed event, Consumer ingest, fresh/complete snapshot and decision readiness. They are separate evidence stages.

## 4. Issue #22 current evidence (updated 2026-11-04)

### BWU-17 — COMPLETE / PASS (capture and persistence only)

- Harness PR: [#67](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67), Draft/Open/Unmerged.
- Approved harness window: 09:30:00–11:00:00 KST inclusive; boundary tests block 09:29:59 and 11:00:01.
- The 2026-11-04 one-shot capture was separately approved for 10:15–10:25 KST.
- Exact RunRoot: `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-KG-Issue22-FreshInput-Harness-20261104T011519Z-77abc3cf`.
- Exactly six records: KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`.
- Manifest: `MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS`; read-only; execution disabled; auto-promotion disabled.
- This proves capture/persistence for that one-shot run only; it does not prove source-time freshness for all six inputs or Consumer recovery.
- No retry or reusable capture authorization is implied.

### BWU-18 — COMPLETE / PASS_LIMITED (offline evidence audit)

- Verifier PR: [#68](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/68), Draft/Open/Unmerged.
- Current exact PR HEAD: `937e81ec6247b35cb6a1be7f7308c899e5ab43e3`.
- Current branch: `validation/issue22-bwu18-source-time-cursor-20261102`.
- Exact scope: three added files (offline verifier, focused tests, implementation handoff).
- R6 operator validation on 2026-11-04: exact-head isolated clone/pin/ancestry/scope/diff checks PASS; focused pytest **6 passed in 0.67s**; SQLite read-only probe PASS with six capture rows; report `bwu18_verification_report_20261104_r6.json`; approval sidecar created with create-new semantics.
- DB SHA-256 before/after identical: `9C06415257151B3EAE6C123531A8C8AAA900A51D8395B6097EACACFEC5E76D47`; `database_mutated=false`; no provider network calls or Consumer/Adapter operations.
- Cursor lineage and manifest/persistence: PASS.
- KOSPI and KOSDAQ `ka90005` source time: PASS; latest source time 10:14:00 KST, age 81.893 seconds at recorded observation.
- `ka20001` source time: UNVERIFIED.
- `ka10051` source time: UNVERIFIED.
- Raw-layer `source_time` is MISSING for all six records.
- `ALL_MARKETS_FRESH_INPUT_GATE=NOT_PROVEN`.
- Result is an offline audit of the exact capture, not an all-market freshness or Consumer E2E pass.

### Official Kiwoom source-time schema audit — 2026-11-04

Pinned official repository: `Kiwoom-Securities/Kiwoom-REST-API`, commit `953e5dbff123f437ab4d11a78a95191a685eb51f`, spec blob `15ee3a916d266a0e4c0a4f77e286e4ec9017ca84`.

- `ka20001.inds_cur_prc_tm[].tm_n` is documented as HHmmss, but published schema does not establish timezone, trading-date association or that it timestamps the associated summary values.
- `ka10051` has no response observation-time field in the published schema; request `base_dt` is not a response timestamp.
- `ka20004.cntr_tm` is YYYYMMDDHHmmss for sector tick-chart rows, but is a distinct contract and is not an automatic substitute for `ka20001`.
- No equivalent timestamp-bearing market-wide sector-investor source was established for `ka10051`.
- Do not invent or infer timestamps, silently map across TR contracts, or relax the 300-second ceiling.

## 5. Current PR inventory

| PR | Purpose | Current known state |
|---|---|---|
| [#69](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/69) | V9 continuation handoff | Draft/Open/Unmerged; based on main; V9 is now stale relative to 2026-11-04 BWU-17/BWU-18 evidence. |
| [#68](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/68) | BWU-18 offline source-time/cursor verifier | Draft/Open/Unmerged; HEAD `937e81ec6247b35cb6a1be7f7308c899e5ab43e3`; 6 focused tests pass; PASS_LIMITED. |
| [#67](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67) | BWU-17 harness window and capture record | Draft/Open/Unmerged; HEAD `debdadcd8479c446708f5cfa587edae12700a980`; one-shot capture evidence is documented. |
| [#66](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/66) | Preserve market-capture arguments on Consumer reconnect | Draft/Open/Unmerged; HEAD `e0f5802682e25ce080706d45b3a021317b31cbb1`; prior isolated SafeOffline 183 passed and PowerShell argument-builder smoke PASS; not live Consumer recovery evidence. |

Other older PRs remain Draft/Open/Unmerged unless current GitHub inspection proves otherwise. Do not merge or close them as part of this handoff.

## 6. Credential / OAuth preflight (2026-11-03)

Operator-reported local PowerShell checks confirmed process-only `KIWOOM_APP_KEY` and `KIWOOM_APP_SECRET` variables were present, with `persisted=False`. Auth implementation locations identified: `kiwoom_issuer.py` and `token_manager.py`. No credential values were exposed. That preflight did not itself prove OAuth success or authorize an OAuth/provider request. The next auth-specific action, if still required, is limited to source review and one separately authorized token issuance; do not add market-data requests, DB access or Consumer/Adapter changes to it.

## 7. Next work — ordered and bounded

1. **BWU-19 remains BLOCKED / NOT RUN.** First perform GitHub-only source/document review to define the smallest Consumer acceptance evidence needed after BWU-18. Do not issue loopback HTTP requests, access the DB, start/restart processes, or alter ports/PIDs/config without separate explicit authorization for that exact bounded observation.
2. Determine whether any defensible source-time evidence can be obtained for `ka20001` and `ka10051` under their published contracts. Do not substitute a different TR or receipt timestamp without a separately reviewed contract and approval.
3. Keep BWU-20 NOT READY until both markets have proven source-time freshness, completeness, Consumer delivery, runtime identity and decision eligibility.
4. Keep Issue #22 OPEN while `ALL_MARKETS_FRESH_INPUT_GATE` is NOT_PROVEN.
5. Reuse exact-head test results; do not rerun passing suites unless source refs change or a specific gap requires targeted follow-up.
6. Use GitHub-only work first. If local verification is essential, use one fresh isolated clone with exact SHA pins and one grouped PowerShell invocation. Preserve all prior run folders/logs.

## 8. Canonical new-chat instruction

Continue AI-Kiwoom-Gateway from the 2026-11-04 V10 handoff. First verify current main instructions, shared runtime policy, Issue #22 and PR #66–#69 state/comments. BWU-17 capture/persistence is PASS for the separately approved 2026-11-04 one-shot run. BWU-18 is PASS_LIMITED: KOSPI/KOSDAQ ka90005 source time PASS, but ka20001/ka10051 source time UNVERIFIED and ALL_MARKETS_FRESH_INPUT_GATE NOT_PROVEN. BWU-19 is BLOCKED/NOT RUN; BWU-20 is NOT READY; Issue #22 stays OPEN. Start with GitHub-only source and evidence review. Do not repeat tests already passed at exact SHAs. No GitHub Actions, no main edit, no merge/retarget, no issue closure, no credential disclosure, no unapproved OAuth/provider/Production capture/HTTP/DB/process/port/PID/config/lifecycle operation. Preserve READ_ONLY, execution_enabled=false, orders_authorized=false, auto-promotion disabled, default-off capture configuration, localhost-only and the 300-second freshness policy. Never clean/reset/delete canonical checkout or previous evidence. Report implementation, validation and operational application separately.

## 9. Handoff classification

This file is a status backup and continuation record only. It does not perform or authorize Production capture, OAuth/provider calls, HTTP probes, DB mutation, Consumer/Adapter lifecycle changes, configuration activation, deployment, main modification, PR merge or Issue closure.
