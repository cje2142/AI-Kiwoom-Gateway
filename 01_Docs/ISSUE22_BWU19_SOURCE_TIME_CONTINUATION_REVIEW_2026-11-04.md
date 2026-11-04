# AI-Kiwoom-Gateway — BWU-19 / Source-Time Continuation Review
- Date: 2026-11-04 (KST)
- Repository: cje2142/AI-Kiwoom-Gateway
- Base main: 8f06d39a14a193ab9265caaa127bddc88b7a1715
- Status: GitHub-only review record; no runtime action and no operational authorization.

## 1. Governance and pinned project rules
Reviewed current main:
- PROJECT_INSTRUCTIONS.md
- PROJECT_OPERATING_GUIDE.md
- README.md
- 10_Ops/architecture/GATEWAY_OPERATING_MODEL.md
- 01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md

Preserve:
- No GitHub Actions.
- No main edits, PR merge/retarget, deployment, issue closure, or destructive cleanup.
- READ_ONLY=true; execution_enabled=false; orders_authorized=false; auto-promotion disabled.
- Official capture remains default-off; a one-shot capture approval cannot be reused.
- No credential/token values in code, logs, issue or PR comments.
- Shared Adapter/OpenAPI+ lifecycle remains Gateway-owned; reuse healthy READY/PRODUCTION session.
- Lowest failed layer first; consumer-only issue does not justify Adapter restart.
- Localhost-only transport and manual OpenAPI+ login.
- 300-second freshness ceiling unchanged.
- Never substitute received_at, capture_completed_at, normalized_at, request base_dt, or another TR's timestamp for source_time without a separately approved, authoritative mapping.
- Canonical local checkout D:\chatgpr\AI-Kiwoom-Gateway and all existing work/evidence remain untouched.

## 2. Verified current checkpoint
- Main SHA: 8f06d39a14a193ab9265caaa127bddc88b7a1715
- PR #66: Draft/Open/Unmerged; HEAD e0f5802682e25ce080706d45b3a021317b31cbb1; 5-file change; existing SafeOffline evidence 183 passed in 11.46s plus PowerShell argument-builder smoke PASS. Review concluded launch argument parity/default-off fail-closed behavior is covered. No live Consumer recovery proven.
- PR #67: Draft/Open/Unmerged; HEAD debdadcd8479c446708f5cfa587edae12700a980. BWU-17 2026-11-04 one-shot capture produced six persisted records with numeric return_code=0; capture/persistence only.
- PR #68: Draft/Open/Unmerged; HEAD 937e81ec6247b35cb6a1be7f7308c899e5ab43e3. R6 exact-head isolated validation: 6 focused tests passed in 0.67s; SQLite read-only probe found six rows; DB SHA-256 unchanged; no Consumer/Adapter/provider operations.
- PR #69: Draft/Open/Unmerged; V9 handoff, superseded operationally by V10.
- PR #70: Draft/Open/Unmerged; V10 handoff backup; one documentation file, based on main 8f06d39a14a193ab9265caaa127bddc88b7a1715.
- Issue #22: OPEN.

BWU-17 RunRoot:
`C:\Users\CJE\AppData\Local\Temp\AI-KG-Issue22-FreshInput-Harness-20261104T011519Z-77abc3cf`
BWU-18 source evidence at observation:
- KOSPI/KOSDAQ ka90005 latest source time 10:14:00 KST, age 81.893 sec at the recorded capture observation only.
- ka20001 and ka10051 remain UNVERIFIED.
- ALL_MARKETS_FRESH_INPUT_GATE=NOT_PROVEN.
- The 2026-11-04 RunRoot is now historical and must not be reused to claim current freshness.

## 3. Source-Time contract disposition
Official Kiwoom schema pin:
- Repository: Kiwoom-Securities/Kiwoom-REST-API
- Commit: 953e5dbff123f437ab4d11a78a95191a685eb51f
- Spec blob: 15ee3a916d266a0e4c0a4f77e286e4ec9017ca84

ka20001 (업종현재가요청):
- inds_cur_prc_tm[].tm_n is documented as HHmmss.
- Public schema does not provide calendar date/timezone association or prove it timestamps the top-level summary fields.
- Gate remains UNVERIFIED. No guessed date may be combined with tm_n.

ka10051 (업종별투자자순매수요청):
- base_dt is a request YYYYMMDD criterion.
- Published response has no observation timestamp field.
- Gate remains UNVERIFIED; base_dt is not a source timestamp.

Candidate alternatives are not automatic substitutes:
- ka20004 cntr_tm is YYYYMMDDHHmmss for sector tick-chart rows, a distinct contract from ka20001 summary.
- ka20005 lacks fully documented time semantics.
- ka20006/ka20009 are date-only.
- 0J/0U have HHmmss without a documented date association and require separate realtime contract/session considerations.
- ka10010 is named sector program trading; no equivalence to ka10051 investor net-buy is established.
No capture contract, parser, schema, or DQ mapping change is authorized by these findings.

Existing Issue #22 records:
- Comment 6620499907: official source-time schema audit.
- Comment 6620576336: timestamp-bearing sector alternative review.
- Comment 6621965776: ready-to-send Kiwoom technical clarification packet; does not claim inquiry sent/reply received.
- Comment 6622081118: ka10010 discovery and mapping exclusion.
Do not duplicate or overwrite these records.

## 4. BWU-19 existing design — reuse; do not recreate
An isolated Consumer acceptance checklist was already authored in:
`10_Ops/docs/ISSUE22_BWU19_ISOLATED_CONSUMER_ACCEPTANCE_CHECKLIST_2026-10-30.md`
Historical design record: Issue #22 comment 6569908975.
Source-time audit and exact normalizer/request-builder pins were recorded in comment 6569973403.
Official sample source comparison was recorded in comment 6570013838.

Required runtime acceptance evidence from existing design:
1. Exact Consumer source SHA and isolated build/workspace identity.
2. Dedicated fresh DB or explicitly bounded isolated evidence DB; never operate against shared Production DB.
3. Dedicated unused loopback port, explicitly allowlisted endpoint set, no redirect/retry, strict per-request timeout and overall watchdog.
4. Explicit cursor / start-after-sequence with exact source and consumer run identity.
5. Read-only health, capabilities, diagnostics, KOSPI snapshot and KOSDAQ snapshot observations.
6. Allowlisted response fields only; record HTTP status, diagnostic reason counters, snapshot presence/completeness, market identity, cursor/sequence continuity, timestamps and process identity.
7. No process start/restart/stop, Adapter lifecycle, OAuth/provider, DB mutation, port/PID/config/firewall changes, or credential handling as part of a probe unless separately authorized for that exact operation.
8. Teardown/stop conditions and evidence retention are predeclared.
9. Consumer HTTP 200/health alone does not prove data delivery, freshness, or decision eligibility.
10. For every source input, freshness is checked against its true source_time and the unchanged 300-second ceiling. The two unresolved TRs remain UNVERIFIED; a Consumer delivery PASS cannot upgrade the all-market Fresh Input Gate.

Historical Issue #22 body mentions a five-GET bounded probe. V10's current handoff explicitly says no loopback HTTP, DB or process observation without separate explicit authorization. Treat the historical probe packet as design material only, not active authorization. No Consumer runtime probe was run during this review.

## 5. Updated BWU-19 acceptance decision
- Design/documentation: EXISTING / REUSABLE.
- Static/source review: existing Stage D and Stage E review available; no duplicate test run needed.
- Runtime Consumer probe: BLOCKED / NOT RUN pending a separate exact, bounded runtime authorization and preflight.
- Freshness for ka20001/ka10051: UNVERIFIED.
- All-market freshness: NOT PROVEN.
- BWU-20: NOT READY.
- Production Recovery: NOT PROVEN.
- Issue #22 remains OPEN.

## 6. Next actions (minimal order)
1. Reuse the existing BWU-19 checklist; update only if the pinned current source or proven criteria materially differ.
2. Use the prepared support inquiry from Issue #22 comment 6621965776 to obtain authoritative written semantics for ka20001 and ka10051. Do not claim it has been sent unless evidence is supplied.
3. If Kiwoom replies, compare exact wording/field/TR/date/timezone semantics against the pinned contract before proposing a narrowly scoped mapping change.
4. Until source-time proof exists, keep both TRs UNVERIFIED and fail closed for all-market freshness/decision eligibility.
5. Run BWU-19 runtime only under a separate exact authorization covering Consumer SHA, isolated DB, loopback port, endpoint allowlist, timeout/watchdog, allowed response fields and teardown. Do not run it from this document or V10 alone.
6. BWU-20 only after its prerequisite gates are actually proven.

## 7. Implementation / validation / runtime distinction
- Implemented: existing PR #66 launch-argument parity candidate; #67 capture harness; #68 offline verifier; V10 handoff in PR #70.
- Validated: the exact-head offline/SafeOffline results documented above; BWU-17 capture persistence; BWU-18 PASS_LIMITED.
- Not validated: BWU-19 Consumer runtime/data delivery and BWU-20 E2E recovery.
- Operational application: no new runtime action performed by this review.

This review changes no official contract, freshness threshold, execution policy, shared lifecycle rule or repository main state.


## 8. Follow-up audit — official ka10010 sample (2026-11-04)

The prior Issue #22 note 6622081118 identified ka10010 as an unreviewed adjacent TR. This follow-up inspected the exact official sample at:
- Repository: Kiwoom-Securities/Kiwoom-REST-API
- Commit: 953e5dbff123f437ab4d11a78a95191a685eb51f
- File: `examples/국내주식/업종/get_domestic_sector_program.py`
- API ID: `ka10010`, name: `업종프로그램요청`
- Endpoint: `/api/dostk/sect`
- GitHub file: https://github.com/Kiwoom-Securities/Kiwoom-REST-API/blob/953e5dbff123f437ab4d11a78a95191a685eb51f/examples/%EA%B5%AD%EB%82%B4%EC%A3%BC%EC%8B%9D/%EC%97%85%EC%A2%85/get_domestic_sector_program.py

Exact sample findings:
- The request requires `stk_cd` (individual stock code), e.g. 005930.
- The response field map contains arbitrage/non-arbitrage program trading quantities and amounts, including `dfrt_trst_*`, `ndiffpro_trst_*`, and `all_dfrt_trst_*`.
- It does not represent the sector-wide investor net-buy dimensions exposed by ka10051.
- Its mapped response fields contain no date/time/source-observation timestamp.
- The official sample is a field mapping/example, not a full response contract; findings are limited to the reviewed mapping.

Decision:
- `ka10010` is NOT an equivalent replacement for `ka10051`: it is stock-code scoped and reports program trading, not sector investor net-buy.
- It does not close the source-time gap.
- No TR mapping, capture list, normalizer, schema, or freshness policy change is justified.
- `ka20001` and `ka10051` remain UNVERIFIED; 300-second threshold unchanged; aggregate Fresh Input Gate remains NOT_PROVEN.

The public official guide currently lists these TRs under Domestic Stocks > Sector, confirming their names/categories only; it does not establish semantic equivalence or timestamp semantics: https://openapi.kiwoom.com/m/guide/apiguide

## 9. Current execution decision

No explicit BWU-19 runtime authorization is recorded in the reviewed Issue #22 comments after the 2026-11-04 capture. The existing checklist requires a separate authorization specifying exact Consumer SHA, new run-scoped DB, dedicated loopback port, duration/watchdog, allowed GET endpoints and teardown. Therefore BWU-19 remains NOT_RUN / BLOCKED. The general project-owner instruction is not treated as authorization for those bounded runtime probes or shared lifecycle operations.

The existing 2026-11-04 capture is historical and cannot establish current 300-second freshness. No new capture authorization is currently recorded. Do not reuse the expired 10:15–10:25 window or old RunRoot.

Next executable work:
1. Obtain written Kiwoom support semantics for ka20001 and ka10051, using the prepared inquiry packet in Issue comment 6621965776; do not claim sent/replied without evidence.
2. If/when a fresh capture and BWU-18 review are separately authorized and pass, request the exact BWU-19 runtime authorization packet.
3. Until then, continue only GitHub-only contract/source review and preserve all gates fail-closed.
