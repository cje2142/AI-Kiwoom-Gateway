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


## 10. Ready-to-send Kiwoom technical support inquiry (2026-11-04)

**Status:** Draft prepared for the user to submit through Kiwoom's official support channel. This inquiry has NOT been sent; no Kiwoom reply has been received. It does not authorize any API capture or runtime operation.

**Subject:** [REST API 기술문의] ka20001 / ka10051 응답 데이터의 실제 기준시각·시간 필드·갱신주기 확인

안녕하세요. 키움 REST API를 이용해 국내 업종 시세 및 업종별 투자자 순매수 데이터를 조회하고 있습니다. 데이터의 실제 관측·집계 기준시각과 시간 필드의 의미를 정확히 확인하고자 아래 사항에 대한 공식 기술 답변을 요청드립니다.

### 1) ka20001 — 업종현재가요청
1. 응답의 `inds_cur_prc_tm[].tm_n`(HHmmss)은 해당 배열의 개별 시계열 행이 실제로 관측 또는 집계된 시각입니까?
2. `tm_n`에 적용되는 거래일자와 시간대는 무엇입니까? 날짜가 응답에 포함되지 않는 경우, 어떤 공식 규칙으로 거래일자를 결정해야 합니까? 호출일자를 단순 결합해도 되는지 명확히 확인 부탁드립니다.
3. 최상위 요약 필드(`cur_prc`, `flu_rt`, `trde_qty` 등)도 `tm_n`과 동일한 기준시각의 데이터입니까? 아니라면 요약 필드 자체의 원천 관측시각 또는 최종 갱신시각을 확인할 수 있는 필드/API가 있습니까?
4. 해당 값의 장중 갱신주기, 지연 가능성, 장 종료 후 값의 확정 여부를 안내 부탁드립니다.

### 2) ka10051 — 업종별투자자순매수요청
1. 요청 필드 `base_dt`(YYYYMMDD)는 조회 대상 기준일자입니까, 아니면 응답에 반환되는 투자자 순매수 값의 실제 관측·집계 기준시각까지 보장하는 값입니까?
2. 응답에 실제 관측시각, 최종 갱신시각, 집계 완료시각 또는 이에 준하는 타임스탬프 필드가 존재합니까? 존재한다면 정확한 필드명, 형식, 시간대를 알려주시기 바랍니다.
3. 타임스탬프가 제공되지 않는다면, 응답 값은 장중 어느 시점의 데이터이며 실시간·지연·누적 잠정·장마감 확정 중 어떤 성격입니까? 장중 갱신주기와 데이터 지연 기준도 확인 부탁드립니다.
4. 동일한 업종별 투자자 순매수 데이터를 제공하면서 실제 데이터 기준시각을 확인할 수 있는 다른 공식 REST TR 또는 공식 데이터 경로가 있습니까? 있다면 TR 코드/endpoint, 필드명 및 데이터 범위를 안내 부탁드립니다.

### 3) 시간 필드 및 데이터 기준시각 공통 확인
1. 응답의 HHmmss 또는 YYYYMMDDHHmmss 필드는 KST 기준입니까? 날짜 경계, 휴장일·주말, 장 종료 후 처리 규칙도 확인 부탁드립니다.
2. 각 응답에서 timestamp가 의미하는 시점은 거래소 원천 발생시각, 키움 서버 수신시각, 집계 완료시각, 응답 생성시각 중 무엇입니까?
3. 공식적으로 보장되는 갱신주기나 최대 지연시간(SLA)이 있다면 알려주시기 바랍니다.
4. 위 의미가 공개 API 명세에 정의되어 있지 않다면, 적용되는 공식 계약/명세 버전 또는 확인 가능한 기술문서를 안내 부탁드립니다.

가능하면 각 TR별로 **정확한 필드명, 시간 형식, 시간대, 기준일자 결정 규칙, 관측/집계 시점의 정의, 장중 갱신 특성**을 구분하여 서면 회신 부탁드립니다. 데이터 신선도 판정과 관련된 구현에 사용하려는 목적이므로, 추정이 아닌 공식적으로 확인 가능한 정의를 요청드립니다.

감사합니다.

---

**Official links**
- Kiwoom REST API official guide: https://openapi.kiwoom.com/m/guide/apiguide
- Kiwoom Securities official REST API GitHub repository: https://github.com/Kiwoom-Securities/Kiwoom-REST-API
- Pinned official API specification reviewed: https://github.com/Kiwoom-Securities/Kiwoom-REST-API/blob/953e5dbff123f437ab4d11a78a95191a685eb51f/kiwoom/_data/kiwoom_api_spec.json

**Project handling rule:** Do not change source-time mappings, TR selection, capture contract, parser, freshness threshold, or decision eligibility based on an informal assumption. Evaluate any reply against the exact TR/field semantics first. Until authoritative evidence closes the gaps, ka20001 and ka10051 remain UNVERIFIED and ALL_MARKETS_FRESH_INPUT_GATE remains NOT_PROVEN.


## 11. Kiwoom REST API technical inquiry submitted (2026-11-04)

**Status:** SUBMITTED (user-confirmed). The user confirmed registration of the technical inquiry through the Kiwoom REST API portal's bulletin board.

- Subject: `[REST API 기술문의] ka20001 / ka10051 응답 데이터의 실제 기준시각 및 갱신주기 확인`
- Scope: `ka20001` `inds_cur_prc_tm[].tm_n` semantics and relation to top-level summary fields; trading date/timezone; `ka10051` `base_dt` meaning and response timestamp availability; update cadence/latency; official equivalent TR/data route.
- User confirmation is the evidence for submission. The actual receipt number, submission timestamp, and receipt screenshot have not been supplied or independently verified.
- Official Kiwoom technical reply: PENDING; no answer has been received or verified as of this record.

The original ready-to-send inquiry is retained in Issue #22 comment 6621965776 and this document's Section 10. The submission status is also recorded in Issue #22 comment 6622648018.

### Evidence boundary and gates
- Submission does not establish timestamp semantics. `ka20001` and `ka10051` remain UNVERIFIED.
- `ALL_MARKETS_FRESH_INPUT_GATE=NOT_PROVEN`; 300-second freshness ceiling unchanged.
- Do not alter source-time mapping, TR selection, capture contract, parser, or decision eligibility pending authoritative written semantics.
- Existing review remains authoritative for candidates: `ka10010` is not equivalent to `ka10051`; `ka20004` is a distinct tick-chart contract and not proof for `ka20001` summary fields.

### Next execution order
1. Preserve the Kiwoom reply verbatim with receipt metadata when available; evaluate each TR/field/timezone/observation-time statement against the pinned official schema.
2. Ask only targeted follow-up questions for unresolved semantics; do not infer missing dates or substitute receive/capture/normalization times.
3. Do not run BWU-19 runtime until separately authorized and all fresh-capture/BWU-18 prerequisites pass. BWU-20 remains NOT READY; Production Recovery remains NOT PROVEN.
4. Continue only bounded GitHub-only contract review while the vendor reply is pending. No Actions, main edit, merge/retarget, capture, Provider/OAuth/API request, Consumer/Adapter operation, DB mutation, or credential action.

### Current disposition
- Technical inquiry: SUBMITTED (user-confirmed)
- Receipt metadata: NOT PROVIDED
- Official written reply: PENDING
- `ka20001` / `ka10051` source time: UNVERIFIED
- All-market freshness: NOT PROVEN
- BWU-17: prior approved capture PASS, historical only
- BWU-18: PASS_LIMITED
- BWU-19: BLOCKED / NOT RUN
- BWU-20: NOT READY
- Production Recovery: NOT PROVEN
- Issue #22 remains OPEN; PR #71 remains Draft/Open/Unmerged.


## 12. Existing normalizer contract re-check while vendor reply is pending (2026-11-04)

### Exact pinned source evidence re-read
Branch: `validation/issue22-bwu18-source-time-cursor-20261102` (PR #68 tested HEAD `937e81ec6247b35cb6a1be7f7308c899e5ab43e3`).

- `04_Core/src/ai_kiwoom_gateway/normalizer/ka20001.py` blob: `648e3664ef36529e5a0dbc5d33a87fadff363f65`.
- `04_Core/src/ai_kiwoom_gateway/normalizer/ka10051.py` blob: `8ae3b2e13115fed4c5246a971987b3e2ca721371`.

### Reconfirmed implementation behavior
- Both normalizers explicitly emit `source_time=None` and `source_time_quality=MISSING`.
- Both preserve the capture's `received_at` and separately write `normalized_at` from a passed normalization clock or current UTC clock.
- The ka20001 note says its summary has no response source timestamp and runtime freshness uses received_at.
- The ka10051 note says no response source timestamp exists and freshness uses received_at.
- ka10051 retains request context and maps `base_dt` only as request context; it does not promote it to source_time.

### Assessment and next implementation boundary
This is a **reconfirmation of existing source evidence**, not a new test and not an implementation change. It confirms the technical issue precisely: the current normalizer emits a missing source timestamp, while operational freshness elsewhere may use received_at. A recent received_at can establish receipt recency only; it cannot establish the provider observation time or satisfy a source-time-based 300-second gate.

No code fix is justified before Kiwoom's written response defines an authoritative timestamp field/meaning. When the response arrives, the minimum implementation review must determine separately for each TR whether (a) a field is truly present, (b) it timestamps the exact payload fields being normalized, (c) calendar date/timezone/precision are deterministic, and (d) update cadence supports the 300-second limit. Only then propose a narrowly scoped parser/normalizer change plus negative tests for missing, malformed, ambiguous-date, future, and stale timestamps. Do not change the threshold or substitute received_at.

### Work status
- Source re-read: COMPLETE (GitHub exact blob contents fetched).
- New tests: NOT RUN / not required for this source-only recheck.
- Code changes: NONE.
- Runtime/API/DB: NONE.
- Main/Actions/merge: unchanged / not used.


## 13. Kiwoom official support reply received — disposition and follow-up (2026-11-04)

### User-supplied reply summary
The user supplied the reply text from Kiwoom Securities REST API support ("Re: 문의에 대한 답변입니다."). The reply states that REST API provides HTS data as-is and is basically the same as 영웅문4 / 영웅문G; Kiwoom cannot give detailed field semantics. It directs the user to:
- REST API portal > 게시판 > notice titled `영웅문4(HTS)-키움 REST API,키움 OPEN API+TR매칭_파일 업로드` for domestic TR-to-HTS screen matching attachment;
- directly query the chosen TR and compare the actual response with the matching HTS screen;
- FAQ 41 for rate limits, FAQ 42 for disconnection timing, FAQ 23 for continuation queries;
- FAQ 39 and the terms notice for permitted data-use scope.

The reply further states that personal customers may use REST API data only for their own investment purposes; providing or redistributing data to third parties is prohibited. It says Kiwoom does not provide a permission process for third-party sharing; corporate data-use arrangements with KOSCOM and NXT are separately required. This is recorded as vendor guidance, not independent legal advice.

Reply date, ticket number, message URL and support operator identity beyond the generic Kiwoom operator signature were not supplied.

### Technical answer classification
- Official support reply received: YES (user-supplied reply text).
- `ka20001` `tm_n` transaction date / timezone / relation to top-level summary: NOT ANSWERED.
- `ka10051` response observation timestamp / `base_dt` semantics: NOT ANSWERED.
- Precise source-time definition, KST guarantee, update cadence, maximum latency/SLA: NOT ANSWERED.
- Vendor-provided next evidence path: official TR-to-HTS mapping attachment, followed by direct TR-vs-HTS comparison.

**Decision:** This reply is authoritative evidence of the support team's recommended investigation path, but it is not a source-time contract. Keep both TRs UNVERIFIED, `ALL_MARKETS_FRESH_INPUT_GATE=NOT_PROVEN`, and the 300-second ceiling unchanged.

### Data-use / repository guardrail
Keep all Kiwoom-sourced market-data values, payloads, raw captures, and data-derived outputs restricted to the user's own investment purpose. Do not put live payloads, data extracts, screenshots containing market data, or raw DB/log content into public GitHub or share them with third parties. Public repository work must be limited to code and redacted metadata that contain no restricted market-data payloads, credentials, or personal information. Review applicable Kiwoom terms before any broader data use.

### Next steps
1. Retrieve the exact official portal notice and its attachment named in the vendor reply; record notice date and attachment filename/version.
2. Use the official mapping to identify exact HTS screen number(s) for `ka20001` and `ka10051`; do not guess screen IDs.
3. Design an operator-run, private comparison for KOSPI and KOSDAQ. Align each TR request and HTS screen observation as closely as possible; preserve local timestamps, displayed HTS time labels, request/response identifiers, and field correspondence. Keep raw values/screenshots in the user's private environment, not public GitHub.
4. Specifically test whether `ka20001` `tm_n` tracks only its time-series rows or also the top-level summary fields; and whether the `ka10051` HTS screen displays any meaningful as-of time beyond a date/session label. A one-time value match does not by itself prove timestamp semantics or a 300-second freshness guarantee.
5. If the official mapping and HTS help still do not define the relevant time semantics, send a narrower follow-up referencing the mapped screen numbers and ask whether the displayed screen time is the observation/aggregation time for the exact REST fields.
6. Do not change normalizers, source-time mapping, TR choice, capture contract or freshness policy until deterministic timestamp semantics are supported.
7. BWU-19 remains blocked pending a new separately approved fresh capture, BWU-18 review of that exact run, and separate bounded Consumer authorization. BWU-20 remains NOT READY; Production Recovery remains NOT PROVEN.

### Evidence and implementation status
- Vendor reply record: Issue #22 comment 6622822690.
- This document records the reply and next comparison path only; no TR request, HTS session access, data capture, DB access or runtime operation was performed.
- No code change or tests performed; no Actions; no main edit; PR merge/retarget unchanged.
- BWU-17: prior six-record capture PASS, historical only; BWU-18 PASS_LIMITED; BWU-19 NOT RUN / BLOCKED; BWU-20 NOT READY; Production Recovery NOT PROVEN.


## 14. Operationalizing Kiwoom's HTS/TR matching instruction (2026-11-04)

Kiwoom support's reply (Issue #22 comment 6622822690) directs the user to find the exact domestic TR-to-HTS mapping attachment in the REST API portal notice titled `영웅문4(HTS)-키움 REST API,키움 OPEN API+TR매칭_파일 업로드`, then query the TR and compare its response with the mapped HTS screen.

### Official portal routes
- Portal navigation confirms separate 게시판 > 공지사항, Q&A and 자주묻는질문 entries: https://openapi2.kiwoom.com/intro?dummyVal=0
- REST API guide: https://openapi.kiwoom.com/m/guide/apiguide
- The exact mapping notice/attachment and FAQ #41/#42/#23/#39 contents were not retrieved in this pass. No notice ID, attachment filename/version or HTS screen number is asserted here.
- The portal introduction currently summarizes domestic lookup TR limits as 5 calls/sec per account/token and mock-investment TR limits as 1 call/sec per TR. Treat that as general portal context only; verify exact operational limits from the notice/FAQ before planning any capture. Source: https://openapi2.kiwoom.com/intro?dummyVal=0

### Required private comparison evidence
1. Retrieve the exact notice and attachment; record notice date, attachment filename/version and exact mapping rows for ka20001 and ka10051.
2. Open the mapped 영웅문4 screen(s) and, for KOSPI and KOSDAQ, compare direct TR response fields with same-time HTS displayed fields. Preserve request/response timing, visible HTS clock/last-update labels, field mapping, market identity and relevant time-series rows.
3. Specifically test whether ka20001 `tm_n` corresponds only to each `inds_cur_prc_tm` row or also to the top-level summary fields. Establish date/timezone from documented HTS semantics/help, never by assuming the capture date.
4. For ka10051, determine whether the matched HTS screen exposes an as-of/aggregation time or only a date/session label. A one-time value match is not timestamp proof.
5. If help/mapping does not establish timestamp meaning, issue a targeted follow-up referencing exact screen/field names and ask which displayed time identifies the source observation time of those REST response fields.

### Data handling restriction from Kiwoom reply
The support reply states that personal customers may use REST API data only for their own investment and may not provide or redistribute it to third parties. Keep raw payloads, database captures, value screenshots and data extracts in the user's private environment. Public GitHub records may include redacted methodology, field names, notice/attachment metadata, evidence hashes and status only—not raw market-data values or redistributable extracts. Review the applicable terms before any broader use.

### Current gate decision
- Support reply received: YES; procedural instruction only.
- Exact HTS screen mapping: NOT YET RETRIEVED.
- ka20001 source_time semantics: UNVERIFIED.
- ka10051 source_time semantics: UNVERIFIED.
- ALL_MARKETS_FRESH_INPUT_GATE: NOT_PROVEN.
- 300-second threshold unchanged.
- No parser/normalizer/capture-contract change.
- BWU-19 BLOCKED / NOT RUN; BWU-20 NOT READY; Production Recovery NOT PROVEN.
- No TR/API call, HTS operation, new capture, Consumer/Adapter operation or DB access was performed in this documentation stage.

This stage records the vendor-directed evidence workflow only. It is not runtime evidence or an authorization to execute it.


## 15. Kiwoom official HTS ↔ REST API mapping attachment audit (2025-11-06 file; reviewed 2026-11-04)

### Source files and integrity scope
The user supplied both the Kiwoom mapping PDF and Excel workbook:
- PDF: \`영웅문4(HTS) - 키움 REST API, 키움 OPEN API + TR 매칭_251106.pdf\` (3 pages).
- Excel: \`영웅문4(HTS) - 키움 REST API, 키움 OPEN API + TR 매칭_251106.xlsx\` (sheet \`HTS-API 매칭\`, 145 rows × 5 columns).
- Both display update date \`2025.11.06\` and the Kiwoom REST API homepage.
- PDF pages 1–3 and Excel rows were cross-checked for project-relevant TR IDs; the relevant rows agree.

### Direct mappings established by the attachment

| 영웅문4 screen | HTS screen name | Kiwoom REST API | Project role / disposition |
|---|---|---|---|
| 0211 | 업종현재가 | ka20001 업종현재가요청; ka20002 업종별주가요청 | Primary HTS comparison screen for ka20001; ka20002 is an adjacent separate TR |
| 0213 | 업종별주가 (also appears as 업종별 주가 in a repeated row) | ka20001 업종현재가요청; ka20002 업종별주가요청; repeated row separately lists ka20002 | Secondary/duplicate screen mapping; preserve duplicate row, do not infer field-level equivalence |
| 0797 | 업종별투자자별순매수 | ka10051 업종별투자자순매수요청 | Primary HTS comparison screen for ka10051; newly resolved screen-number gap |
| 0768 | 프로그램매매 - 프로그램매매추이 | ka90005 프로그램매매추이요청 시간대별 | Existing source-time comparator; use only to validate its own program-trading dataset/time behavior |
| 0620 | 미니업종차트 | ka20004 tick, ka20005 minute, ka20006 daily, ka20007 weekly, ka20008 monthly, ka20019 yearly sector charts | Adjacent chart-family cross-check candidates, not substitutes for ka20001 summary or ka10051 investor-net-buy |
| 1052 | 장중투자자별매매종합(잠정) | ka10063, ka10064; workbook also lists OPT10041, OPT10063, OPT10064 | Provisional intraday investor-flow context only; not established as same universe/aggregation as ka10051 |
| 1053 | 장중투자자별매매상위(잠정) | ka10065 | Provisional top investor-flow rankings; not equivalent to sector investor net-buy |
| 1054 | 장마감후투자자별매매 | ka10066 | Post-close investor-flow context; not equivalent to ka10051 without field/market-scope evidence |

### Important evidence limits
1. The mapping attachment proves screen-to-TR association by Kiwoom's published mapping table. It does not specify response timestamp semantics, exact field-to-column mapping, timezone, update cadence, latency, or a 300-second freshness guarantee.
2. 0211 and 0213 each list both ka20001 and ka20002. The mapping alone does not establish which HTS fields are supplied by which TR, or whether ka20001 top-level summary values share the tm_n timestamp.
3. 0797 establishes the correct HTS screen for ka10051. It does not prove that the screen exposes an intraday observation timestamp or that base_dt is such a timestamp.
4. 0768 maps to ka90005 and is a useful separate control/reference because existing Gateway source-time implementation derives an Asia/Seoul time from cntr_tm plus request-date context. This control does not prove the semantics of ka20001 or ka10051.
5. The sheet includes multiple related investor TRs (1052–1054) and chart TRs (0620). They remain semantically distinct candidates; no substitution or capture-list expansion is justified.
6. PDF page 1 has 0211/0213; page 2 has 0768, 0797, 1052–1054; page 3 includes the 0620 chart family. The Excel sheet independently confirms the same entries.

### Applied project updates
- New verified fact: ka10051 ↔ 영웅문4 screen 0797 업종별투자자별순매수.
- New verified fact: ka20001 is mapped to screens 0211 업종현재가 and 0213 업종별주가 (also lists ka20002; field-level attribution remains unresolved).
- New verified fact: ka90005 ↔ screen 0768 프로그램매매 - 프로그램매매추이.
- Added a private operator comparison plan: inspect 0211 first for ka20001, then 0213 to resolve duplicate presentation; inspect 0797 for ka10051; use 0768 only as ka90005 control.
- No parser/normalizer/source_time mapping or 300-second threshold changed.
- No raw market-data values from future HTS/TR comparisons are to be posted to public GitHub; use only redacted metadata, screen/TR identifiers, test outcome, and private evidence hashes.

### Comparison matrix to be filled from private operator observations

| TR / screen | Observation to establish | Required private evidence | Current status |
|---|---|---|---|
| ka20001 / 0211 | Does tm_n describe only its time-series row or also the top-level summary? Which date/time does HTS show? | Same-time TR response + 0211 screen clock/update label + field-by-field mapping | MAPPING CONFIRMED; SEMANTICS NOT TESTED |
| ka20001 / 0213 | Does this screen present the same index fields or a distinct view powered by ka20002? | Same-time 0213 display + TR identity/field correspondence | MAPPING CONFIRMED; FIELD ATTRIBUTION OPEN |
| ka10051 / 0797 | Does the HTS screen expose an as-of time, aggregate time, date only, or another marker? | Same-time TR response + 0797 displayed date/time and field correspondence | MAPPING CONFIRMED; TIMESTAMP NOT TESTED |
| ka90005 / 0768 | Control: how does existing cntr_tm correspond to the 0768 time-series display? | Same-time 0768 display + the existing approved ka90005 source-time evidence pattern | MAPPING CONFIRMED; PRIOR SOURCE-TIME EVIDENCE EXISTS, NEW HTS COMPARISON NOT RUN |
| chart family / 0620 | Could a chart TR provide a corroborating timestamp for its own chart rows? | Matching chart interval/request plus HTS chart row timestamps | CANDIDATE ONLY; NOT A SUBSTITUTE |
| investor pages / 1052–1054 | Are provisional intraday or post-close fields independently useful for comparison? | Correct TR request, matched HTS display, scope/aggregation/status definitions | CONTEXT ONLY; NOT A SUBSTITUTE |

### Required next execution
1. Operator opens 영웅문4 screen 0211 and identifies exact displayed fields corresponding to ka20001 response fields; compare with 0213 if duplicate/ambiguous.
2. Operator opens screen 0797 and identifies whether any visible timestamp is an observation/aggregation time or only a date/session display.
3. Record the operator-observed KST time and HTS display labels privately alongside corresponding TR request/response observation. Do not claim comparison PASS until paired observations exist.
4. For ka10051, if 0797 offers no usable time label, check HTS on-screen help and related official user guide before considering a narrower vendor follow-up.
5. Only after timestamp semantics and date/timezone derivation are deterministic should an isolated branch propose source-time parser/normalizer code and negative tests.

### Current acceptance update
- Mapping artifact review: PASS (PDF and Excel agree on relevant mapping rows).
- ka20001 HTS screen mapping: CONFIRMED — 0211 and 0213; field-level attribution open.
- ka10051 HTS screen mapping: CONFIRMED — 0797; timestamp semantics open.
- ka90005 control screen: CONFIRMED — 0768.
- Timestamp semantics ka20001/ka10051: UNVERIFIED.
- ALL_MARKETS_FRESH_INPUT_GATE: NOT_PROVEN.
- BWU-19: BLOCKED / NOT RUN.
- BWU-20: NOT READY.
- Production Recovery: NOT PROVEN.

No API/TR request, HTS operation, new capture, Consumer/Adapter lifecycle, database access, code modification, or test execution was performed by this attachment review.


## 16. HTS-PAIR-01 next-stage execution definition (2026-11-04)

Issue #22 comment 6623106362 records the next-step decision. The operator-side observation sequence is:
1. HTS 0211: identify exact fields attributable to ka20001 summary fields and its inds_cur_prc_tm rows.
2. HTS 0213: resolve field attribution between ka20001 and ka20002; do not assume every field belongs to both.
3. HTS 0797: inspect ka10051 investor net-buy values and determine whether the screen displays an observation/aggregation time or only a date/session marker.
4. HTS 0768 is a ka90005 control only; HTS 0620 is limited to sector chart family checks.
5. If paired TR/HTS observations are supplied, preserve private raw values/screenshots and expose only redacted metadata/evidence hashes in this public repository.

### Acceptance packet fields
- market: KOSPI or KOSDAQ;
- local observation timestamp with explicit +09:00 offset;
- HTS screen number and screen title;
- TR code and request/response observation interval;
- field-name correspondence between TR response and HTS display;
- visible HTS date/time/update marker and refresh observation;
- source evidence hash and private evidence location identifier (no raw path containing personal data);
- reviewer disposition and unresolved semantics.

### Acceptance boundaries
- HTS screen-to-TR mapping is already CONFIRMED by the supplied mapping table; this stage tests visible field correspondence and time semantics.
- A matching price/flow value alone does not prove a source timestamp.
- Do not infer a date for HHmmss or derive ka10051 source_time from base_dt/received_at/normalized_at/capture time.
- Do not change the 300-second limit, source_time quality, capture contract or decision eligibility until actual semantics are independently supported.
- This HTS screen observation stage does not itself authorize API/TR calls, new capture, Gateway process lifecycle, database access or BWU-19.

### Current stage state
- Mapping artifact audit: PASS.
- HTS-PAIR-01 paired screen observation: NOT RUN.
- Source-time semantics for ka20001/ka10051: UNVERIFIED.
- All-market Fresh Input Gate: NOT PROVEN.
- BWU-19: BLOCKED / NOT RUN; BWU-20: NOT READY; Production Recovery: NOT PROVEN.
- No code changes or tests were executed for this stage.

## 17. Operator quick procedure — HTS screen observation (no API or Gateway runtime) — 2026-11-04

This procedure is for recording what the operator can see in 영웅문4. It does not ask the operator to run an API request or operate Gateway processes. It is deliberately separate from BWU-17 capture and BWU-19 Consumer authorization.

### Before starting
- Open 영웅문4 and wait until the regular market data display is stable.
- Use the confirmed official mapping: 0211 and 0213 for ka20001/ka20002; 0797 for ka10051; 0768 for ka90005 control.
- Do not change accounts, settings, shared Gateway services, Adapter, Consumer, DB, firewall or credentials.
- Note the PC clock in KST (seconds if visible). Record the HTS screen's date/time/last-update label exactly as shown. Do not infer missing dates or seconds.

### Screen-by-screen collection
1. Enter screen number 0211 in the HTS screen-number field. Record screen title and visible date/time/update labels. Identify visible market/index fields and time-series rows. Do not infer field ownership solely from matching table position.
2. Enter 0213. Record its title and displayed fields. Compare visible field labels and values with 0211. The mapping lists both ka20001 and ka20002 on the related screens; it does not identify which field is returned by which TR.
3. Enter 0797. Record title, selected market/date, visible investor net-buy columns, and every displayed time/as-of/update label. If there is no time label, explicitly record NO TIME LABEL VISIBLE; do not assume the PC clock is the data time.
4. Optional control only: open 0768 and note displayed time labels for the ka90005 program-trading chart. Do not use this as timestamp proof for ka20001/ka10051.
5. Optional context only: 0620 and 1052–1054 are distinct chart/provisional/ranking/post-close screens. Do not treat them as substitutes for the primary TRs.

### Minimum evidence to send back for review
For each screen (0211, 0213, 0797):
- Screen number and exact screen title;
- KST PC observation time (include seconds if visible);
- HTS selected market (KOSPI/KOSDAQ) and date;
- Exact visible time/as-of/last-update label, or NO TIME LABEL VISIBLE;
- Names of visible data columns / labels;
- Screenshot with account identifiers and personal data hidden.
Take the screenshot immediately after noting the PC time. A screenshot can establish what the screen displayed at that moment; it does not by itself establish API payload timestamp semantics.

### If a direct TR response is later required
Do not run an improvised script, production capture, or Consumer. First obtain a separate explicit bounded approval for exact read-only TR request(s), market, request parameters, rate limit, time window, output location, secret-safe logging and stop conditions. Follow Kiwoom's FAQ/notice on rate limits. Store raw responses privately; do not upload values, screenshots, DB files or payloads to the public GitHub repository.

### Ready-to-fill observation record (no market data values required in public GitHub)
| Field | 0211 | 0213 | 0797 |
|---|---|---|---|
| Screen title | | | |
| KST observation time | | | |
| Selected market/date | | | |
| HTS time/as-of/update label | | | |
| No time label visible? | | | |
| Visible field labels | | | |
| Screenshot privately retained? | | | |

### Decision
HTS-only observations may confirm screen layout and visible time labels. They cannot alone prove API response field semantics or source_time. The decisive paired comparison still needs a safely obtained TR response from the exact same observation interval, with field correspondence and timing provenance. Keep source_time UNVERIFIED and all-market freshness NOT_PROVEN until then.

No HTS operation, TR request, API capture, Consumer/Adapter lifecycle, DB access or code/test action was performed while authoring this procedure.

## 18. Consolidated new-chat handoff — current disposition (2026-11-04 KST)

This is the latest chronological status and supersedes earlier "reply pending" wording in Sections 2, 9, 10 and 11 where those statements predate the events below. Earlier sections remain as the audit trail.

### Governance and source of truth
- Repository: `cje2142/AI-Kiwoom-Gateway`; canonical local workspace: `D:\\chatgpr\\AI-Kiwoom-Gateway\\`.
- `main` is unchanged at `8f06d39a14a193ab9265caaa127bddc88b7a1715` (2026-10-30). This handoff remains on the existing Draft branch for PR #71; do not merge or retarget it.
- Canonical tracker: Issue #22 (OPEN). Current docs-only continuation: PR #71 (Draft / OPEN / UNMERGED), branch `docs/handoff-continuation-20261104-bwu19-review`.
- No GitHub Actions. No main edit, PR merge/retarget, deployment, issue closure, destructive cleanup, Production configuration change, or unapproved runtime operation.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, manual OpenAPI+ login, localhost-only transport, and the unchanged 300-second freshness ceiling.
- Shared Gateway policy remains active: reuse a healthy READY/PRODUCTION Adapter session; recover the lowest failed layer first. No ad-hoc restart/relogin.
- Kiwoom data and actual HTS/API values, screenshots, raw DBs and logs are restricted to the user's own private investment use. Public GitHub may contain only sanitized methodology/status/field mapping and evidence hashes, never market-data payloads or redistributable derived data.

### Latest official evidence and unresolved semantics
- Kiwoom support reply was received (user supplied). It instructs the customer to match REST TRs to HTS screens and compare the TR response directly with HTS. It does **not** answer the actual source-time semantics, timezone/date association, update cadence, latency or a 300-second guarantee for either target TR.
- Official mapping attachment audit (PDF + Excel, updated 2025-11-06) is PASS:
  - `ka20001` ↔ HTS 0211 and 0213; those screens also list `ka20002`, so field-level attribution between the two TRs remains OPEN.
  - `ka10051` ↔ HTS 0797; exact screen mapping is confirmed, but timestamp/as-of semantics remain UNVERIFIED.
  - `ka90005` ↔ HTS 0768 (control only).
  - HTS 0620 is the separate sector-chart family; it is not a substitute for the summary fields above.
- `ka20001.inds_cur_prc_tm[].tm_n` is documented as HHmmss, but public schema does not establish date/timezone association or prove it timestamps top-level summary fields.
- `ka10051.base_dt` is a request date criterion; the published response does not establish an observation timestamp.
- `ka10010` is stock-code-scoped sector program trading and is not semantically equivalent to sector investor net-buy `ka10051`. `ka20004` is a distinct tick-chart contract.
- Both current normalizers explicitly emit `source_time=None` / `MISSING`; `received_at` and `normalized_at` must not be relabelled as source time.

### Current technical work and evidence
- PR #66: Draft/Open/Unmerged; launch argument parity candidate; existing SafeOffline evidence 183 passed plus PowerShell argument-builder smoke PASS.
- PR #67: Draft/Open/Unmerged; BWU-17 one-shot capture persisted six records with numeric return_code=0. Capture/persistence only.
- PR #68: Draft/Open/Unmerged; R6 exact-head isolated validation: 6 focused tests passed; read-only SQLite inspection found six rows; DB SHA-256 unchanged.
- PR #69: V9 handoff, superseded operationally by V10.
- PR #70: V10 handoff backup.
- PR #71: this documentation-only continuation review.
- BWU-17 RunRoot: `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-KG-Issue22-FreshInput-Harness-20261104T011519Z-77abc3cf`. It is historical; do not reuse it as current freshness evidence.
- BWU-18: PASS_LIMITED. At the recorded capture observation, KOSPI/KOSDAQ `ka90005` latest source time was 10:14:00 KST, age 81.893 seconds. This observation is time-bounded and no longer proves current freshness.
- `ka20001` / `ka10051`: UNVERIFIED.
- `ALL_MARKETS_FRESH_INPUT_GATE`: NOT_PROVEN.
- BWU-19 Consumer runtime probe: BLOCKED / NOT RUN. The existing checklist in `10_Ops/docs/ISSUE22_BWU19_ISOLATED_CONSUMER_ACCEPTANCE_CHECKLIST_2026-10-30.md` is reusable; do not recreate it. A separate exact bounded authorization and fresh prerequisite evidence are required.
- BWU-20: NOT READY. Production Recovery: NOT PROVEN. Issue #22 remains OPEN.

### Exact next task — HTS-PAIR-01 operator screen observation
1. Open 영웅문4 screen **0211** and note the screen title, selected market/date, visible index fields and all visible time/update labels.
2. Open **0213** and do the same. Distinguish which displayed fields correspond to `ka20001` versus `ka20002`; do not infer attribution from the duplicated mapping row.
3. Open **0797** and note the investor net-buy fields and any as-of/aggregation/update time. If none is displayed, record exactly **NO TIME LABEL VISIBLE**.
4. Optionally inspect **0768** only as a `ka90005` control. Do not use 0620/1052–1054 as replacements for the target TRs.
5. Record local KST observation time (seconds if visible), market, screen number/title, selected date, field labels and whether the screen refreshed. Keep values and screenshots private; redact account/personal details before sharing any image for review.
6. HTS-only observation proves screen layout/visible labels, not REST response source_time. A paired TR comparison requires a separately authorized, safely obtained TR response from the same observation interval. Do not run an improvised API script or reuse BWU-17 authorization.
7. For `ka20001`, determine separately whether `tm_n` aligns with the time-series rows only or also with each top-level summary field. For `ka10051`, determine whether 0797 shows a true observation/aggregation time or only a date/session marker. One matching value or one observation does not prove timestamp semantics.
8. Only after deterministic date/timezone/observation semantics are supported may a narrow parser/normalizer mapping be proposed with negative tests. Until then, do not change source-time mappings, TR selection, capture contract, schema, DQ policy, decision eligibility or the 300-second threshold.

### Separate gates and completion definition
- BWU-19 may be considered only after a new fresh capture is separately authorized, the exact run is reviewed under BWU-18, and a separate bounded runtime authorization names the exact Consumer SHA, isolated DB, unused loopback port, endpoint allowlist, timeouts/watchdog, response-field allowlist and teardown. Health/HTTP 200 alone is not acceptance.
- BWU-20 and Production Recovery remain blocked until the source-time and runtime delivery/freshness gates are actually proven.
- Do not claim implementation, local validation, runtime execution or Production application from a design note or prepared command. Record each separately and cite exact HEAD/log evidence.
- When continuing in a new chat, first reread this document, Issue #22's latest comments (especially 6622822690, 6622831378, 6622980098, 6623106362 and 6623177281), PR #66–#71 and the project operating/runtime rules. Resume with HTS-PAIR-01; do not repeat completed schema and mapping research.


## 19. HTS-PAIR-01 screenshot evidence and normalizer contract review (2026-11-04)

### Operator screen observation — complete for supplied set

The user supplied two sets of private 영웅문4 screenshots for screens 0211, 0213 and 0797. The second set includes the PC date/time at the upper right. No raw screenshots, actual market-data values, account identifiers or payloads are stored in this public repository.

| Screen | PC observation (KST) | Confirmed visible content | Time interpretation |
|---|---:|---|---|
| 0211 업종현재가 (KRX) | 14:31:19 | KOSPI; summary index/open/high/low and breadth; time-series rows with HH:mm:ss and price/change/rate/volume/cumulative volume | Latest visible row 14:31:10, 9 seconds before PC clock. Display difference only; not REST age/latency proof. |
| 0213 업종별주가 (통합) | 14:31:35 | KOSPI; constituent name/current/previous difference/rate/volume/bid/ask/open/high/low | No field-level attribution between ka20001 and ka20002 established. |
| 0797 업종별투자자별순매수 (통합) | 14:31:35 | KOSPI; selected date 2026/11/04; investor dimensions; amount(억) selected | No intraday as-of/aggregation/last-update label visible. |

The three screens were not captured simultaneously: 0213/0797 were observed 16 seconds after 0211. PC clock is the operator observation timestamp, not a source timestamp.

Issue evidence:
- First screenshot set: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6623352353
- Second screenshot set with PC clock: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6623445738

### Exact normalizer/request-builder source re-read

Pinned branch: `validation/issue22-bwu18-source-time-cursor-20261102`, PR #68 HEAD `937e81ec6247b35cb6a1be7f7308c899e5ab43e3`.

- `normalizer/ka20001.py` blob `648e3664ef36529e5a0dbc5d33a87fadff363f65`, version `ka20001-0.2.1`.
  - Parses summary keys: `cur_prc`, `pred_pre`, `flu_rt`, `trde_qty`, `trde_prica`, `trde_frmatn_stk_num`, `upl`, `rising`, `stdns`, `fall`, `lst`.
  - It does not parse an open/high/low field in this normalizer.
  - It deliberately emits `source_time=None` and `source_time_quality=MISSING`.
  - The normalizer's note that runtime freshness uses `received_at` must not be interpreted as source-time proof or permission to substitute receive time for the true source time.
- `normalizer/ka10051.py` blob `8ae3b2e13115fed4c5246a971987b3e2ca721371`, version `ka10051-0.1.0`.
  - Maps the response's investor net-buy fields: foreign, institution, individual, securities, insurance, investment trust, bank, fund, private fund, other corporation and state.
  - It deliberately emits `source_time=None` and `source_time_quality=MISSING`.
- Request builders:
  - `collectors/rest/ka20001.py` blob `d903a82a3b6dddcd7292fbe82a777380ecee2a04`: KOSPI/KOSDAQ market and sector code are explicit request inputs.
  - `collectors/rest/ka10051.py` blob `897fea4f6a36c5564b42bf50521ed18579614fb1`: market, amount/quantity mode, exchange type and optional `base_dt` are request inputs. The HTS 0797 screenshot's amount(억) selection is visually compatible with amount mode, but no paired request proves the actual request used that mode.

### Technical conclusion

- HTS observation subtask: COMPLETE for screen identification, visible fields and PC observation metadata.
- 0211's displayed row clock and PC clock are distinct; no semantic link to REST `tm_n` has been demonstrated.
- The current ka20001 normalizer maps a bounded summary/breadth field set, not every visible 0211 field. The screen contains open/high/low values, while the reviewed normalizer does not currently parse those fields. This is a scope difference to resolve against the exact official TR response schema/field definitions before claiming full screen parity; it is not justification to expand the normalizer now.
- 0213 field attribution between ka20001 and ka20002 remains OPEN.
- 0797 investor dimensions are consistent with the purpose of ka10051; however, the screenshot does not establish the response field-by-field equivalence or source observation/aggregation time.
- No paired REST request/response exists. No source_time mapping, parser, schema, capture contract, data-quality policy, freshness threshold, or decision eligibility change is justified.

### Updated gates

- HTS-PAIR-01 operator observation: COMPLETE (visual/metadata only).
- REST↔HTS paired comparison: NOT RUN; requires separate exact bounded authorization.
- ka20001 / ka10051 source_time: UNVERIFIED.
- ALL_MARKETS_FRESH_INPUT_GATE: NOT_PROVEN; 300-second ceiling unchanged.
- BWU-19: BLOCKED / NOT RUN; BWU-20: NOT READY; Production Recovery: NOT PROVEN.
- Issue #22 remains OPEN. PR #66–#71 remain Draft/Open/Unmerged. No Actions, main change, merge/retarget, API call, Consumer/Adapter lifecycle, DB operation, or credential operation was performed.


## 20. Official Kiwoom TR example-source audit — field coverage and timestamp scope (2026-11-04)

### Pinned official source

Repository: `Kiwoom-Securities/Kiwoom-REST-API`  
Commit: `953e5dbff123f437ab4d11a78a95191a685eb51f`

1. `examples/국내주식/업종/get_domestic_sector_price.py`  
   Blob: `bf8efe30b078baa8bb1eaca0111de6337ae60f5e`  
   API: `ka20001`, endpoint `/api/dostk/sect`.

2. `examples/국내주식/업종/get_domestic_sector_investor_net_buy.py`  
   Blob: `339eb721a8e788d8fc3f980111d09569efb8e166`  
   API: `ka10051`, endpoint `/api/dostk/sect`.

These are official repository examples, not a substitute for a complete formal field contract or live paired response.

### ka20001 — official example's two distinct response areas

The official example separates:

- Summary object: `cur_prc`, `pred_pre_sig`, `pred_pre`, `flu_rt`, `trde_qty`, `trde_prica`, `trde_frmatn_stk_num`, `trde_frmatn_rt`, `open_pric`, `high_pric`, `low_pric`, `upl`, `rising`, `stdns`, `fall`, `lst`, and 52-week high/low values and dates.
- Time-series table `inds_cur_prc_tm`: `tm_n`, `cur_prc_n`, `pred_pre_sig_n`, `pred_pre_n`, `flu_rt_n`, `trde_qty_n`, `acc_trde_qty_n`.

Important timestamp conclusion:
- `tm_n` is explicitly mapped by the official example to the time column of the `inds_cur_prc_tm` time-series table.
- The example does not map `tm_n` as a field of the separate top-level summary object.
- This supports a narrow row-time interpretation only. It does not establish the row date, timezone, top-level summary observation time, or a 300-second freshness guarantee.

Comparison with Gateway normalizer `ka20001-0.2.1`:
- Existing normalizer parses a subset of summary/breadth fields and intentionally emits `source_time=None` / `MISSING`.
- It does not currently normalize the official time-series table or its `tm_n` field.
- It also does not currently parse several official summary fields, including `pred_pre_sig`, `trde_frmatn_rt`, `open_pric`, `high_pric`, `low_pric`, and the 52-week fields.
- These are verified coverage differences against the official example, not automatic proof that every field must be added to the canonical Gateway event. Scope and downstream demand require a separate compatibility decision.

### ka10051 — official investor-flow fields

The official example's `inds_netprps` row mapping includes:
- Existing Gateway-mapped fields: `frgnr_netprps`, `orgn_netprps`, `ind_netprps`, `sc_netprps`, `insrnc_netprps`, `invtrt_netprps`, `bank_netprps`, `endw_netprps`, `etc_corp_netprps`, `natn_netprps`, `samo_fund_netprps`.
- Additional official row fields not currently in Gateway `_FLOW_FIELDS`: `jnsinkm_netprps` (종신금 순매수), `native_trmt_frgnr_netprps` (내국인대우외국인 순매수).
- The example also lists row context fields such as sector code/name, current price, prior-day difference, rate and volume.

Timestamp conclusion:
- The official example's `inds_netprps` field map contains no response observation/as-of timestamp field.
- Request `base_dt` is documented as a 기준일자 input, not as a response observation timestamp.
- This confirms that the reviewed example does not expose a response timestamp in its displayed row mapping. It does not establish undocumented backend behavior or a time freshness SLA.

### Engineering disposition

1. Treat these findings as an official-example field-coverage audit, not a request to silently expand the public event schema.
2. Do not reinterpret `ka20001.tm_n` as the summary timestamp. If row-time normalization is later required, preserve it as a row-level timestamp with date/timezone semantics unresolved until separately proven.
3. Do not map receive/normalization/capture timestamps into `source_time`.
4. Preserve the existing missing/unknown status for both TRs until an authoritative timestamp contract exists.
5. Before any schema change, define the required consumer field subset, units/sign conventions, null semantics, version bump and backward-compatibility tests.
6. No source code, schema, capture list, freshness threshold, 300-second ceiling, execution policy, or runtime was changed by this audit.

### Updated gates

- Official example source audit: COMPLETE (pinned examples and field names).
- ka20001 row-time field identified: `tm_n` on `inds_cur_prc_tm`; date/timezone and summary relationship UNVERIFIED.
- ka20001 summary field coverage: PARTIAL against official example.
- ka10051 investor field coverage: PARTIAL against official example; two additional investor fields identified.
- ka10051 response source timestamp: NOT PRESENT in reviewed example mapping; backend/source-time semantics remain UNVERIFIED.
- REST↔HTS paired response: NOT RUN.
- ALL_MARKETS_FRESH_INPUT_GATE: NOT_PROVEN; 300-second ceiling unchanged.
- BWU-19: BLOCKED / NOT RUN; BWU-20: NOT READY; Production Recovery: NOT PROVEN.


## 21. Consumer dependency audit — minimum field scope (2026-11-04)

### Audited implementation path

The pinned continuation branch was inspected across the persisted-capture bridge, normalizers, market/sector snapshot builders, Consumer runtime, public sector schema, and focused tests.

The actual data path is:

`persisted Raw capture -> market_rest_bridge -> ka20001/ka10051 normalizer -> DQ gate -> ConsumerRuntime -> market/sector snapshot -> read-only REST/bundle`.

The bridge does not issue provider REST requests. It reads existing persisted captures only. The market path accepts only aggregate `MARKET_INDEX_BREADTH` and `MARKET_INVESTOR_FLOW` events; non-aggregate rows are handled by the separate sector path. Consumer API does not expose broker-native TR fields.

### Fields actually consumed downstream

| Source | Consumer-visible fields | Current purpose |
|---|---|---|
| ka20001 aggregate | `value`, `change`, `change_pct`, native volume/turnover, advancers/decliners/unchanged, upper/lower limit, formed stocks | Market snapshot index and breadth |
| ka20001 sector | Same index/breadth subset | Sector snapshot and descriptive relative strength |
| ka10051 aggregate | foreign, institution-total, individual net flow and unit | Market snapshot investor flow |
| ka10051 sector | foreign, institution-total, individual net flow, unit, sector name | Sector snapshot investor flow/name |
| event envelope | `source_time`, `source_time_quality`, `received_at`, lineage/store sequence, quality report | Event ordering, snapshot timestamp fallback, quality/readiness |

The snapshot builders do not currently consume the ka20001 time-series table, open/high/low, 52-week fields, or the full ka10051 participant subcategories. The current compact sector schema likewise exposes only foreign/institution/individual flow. No inspected downstream code or focused tests establish a current requirement for the extra official-example fields `jnsinkm_netprps` or `native_trmt_frgnr_netprps`.

### Timestamp and freshness consequence

Both market and sector snapshot builders select event time from `source_time` or fall back to `received_at`. The reviewed ka20001/ka10051 normalizers currently emit `source_time=null` and `source_time_quality=MISSING`. The persisted-capture poller and market DQ reports explicitly identify freshness as `RECEIVED_AT_ONLY` / `RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP`.

Therefore:
- Current snapshot time is a capture/receive-time proxy, not a proven provider observation time.
- Current event ordering can only use receive time and store sequence for these TRs.
- A receive-age gate, including a 300-second ceiling, does not prove that the provider data itself was observed within that interval.
- Official ka20001 `tm_n` is a time-series row field, but its date association, timezone, relationship to summary values, and freshness semantics remain unverified. It must not be promoted to top-level `source_time`.

### Scope decision

1. **Do not expand the public Consumer schema in this change.** The official-example fields absent from the normalizers are not consumed by the current market/sector snapshot builders or public schema.
2. **Do not add the two extra ka10051 participant fields yet.** They have no demonstrated current downstream consumer requirement; adding them would increase the contract surface without resolving the active freshness blocker.
3. **Keep the existing compact aggregate/sector fields and their current unit/sign contracts unchanged.** The existing sector production evidence supports its representative six-path scope; it does not establish timestamp semantics.
4. **Keep source time MISSING.** Do not infer date/timezone for `tm_n`, and do not substitute receive time into `source_time`.
5. **Treat source-time semantics as the blocking dependency for freshness proof.** A future change must first obtain an authoritative timestamp/date/timezone contract or a separately bounded same-time REST↔HTS paired observation, then define row-to-summary alignment and backward-compatible tests.
6. No strategy logic, official consumer schema, source code, API request behavior, freshness threshold, 300-second ceiling, runtime, or execution policy was changed by this audit.

### Evidence-based gate update

- Consumer field dependency audit: COMPLETE for the inspected Gateway implementation path.
- Current minimal consumer field subset: IDENTIFIED; no new optional TR fields required by current snapshot contracts.
- ka20001 time-series row consumption: NOT IMPLEMENTED / NOT REQUIRED BY CURRENT CONSUMER CONTRACT.
- ka20001 `tm_n` date/timezone and summary alignment: UNVERIFIED.
- ka10051 extra participant fields: OFF-CONSUMER-SCHEMA / no current demonstrated demand.
- Provider observation-time freshness: NOT PROVEN.
- REST↔HTS same-time paired response: NOT RUN.
- ALL_MARKETS_FRESH_INPUT_GATE: NOT_PROVEN; 300-second ceiling unchanged.
- BWU-19: BLOCKED / NOT RUN; BWU-20: NOT READY; Production Recovery: NOT PROVEN.

## 22. Apply Kiwoom official support reply and existing private HTS evidence (2026-11-04)

### Authoritative vendor guidance already recorded

Issue #22 comment 6622822690 preserves the user-supplied Kiwoom REST API support reply. Its actionable instruction is to:
- use the portal notice `영웅문4(HTS)-키움 REST API,키움 OPEN API+TR매칭_파일 업로드` and its attachment to identify the correct HTS screen for each TR;
- directly compare the selected TR response with its mapped HTS screen;
- consult FAQ 41 (rate limits), FAQ 42 (disconnect timing), FAQ 23 (continuation queries), and FAQ 39 / terms for usage scope.

The reply also says REST API data are essentially the same HTS data and that detailed field semantics are not provided by support. It therefore does **not** answer timestamp definition, source date/timezone, update cadence, maximum latency or SLA for either target TR. It is procedural vendor guidance, not source-time contract evidence.

### Official mapping attachment already retrieved and applied

Issue #22 comment 6622980098 records the user's supplied PDF and Excel mapping attachment (updated 2025-11-06; cross-checked). Exact relevant mapping:
- `ka20001` -> HTS **0211 업종현재가** and **0213 업종별주가**. Both screens list ka20001 and ka20002; field-level attribution between the two TRs remains unresolved.
- `ka10051` -> HTS **0797 업종별투자자별순매수**.
- `ka90005` -> HTS **0768 프로그램매매추이** as a separate control only.

This means the previously open screen-number mapping is closed for ka10051. No further search for the same attachment or guessing of alternative screen numbers is needed.

### Existing operator-side HTS observation already completed

Issue #22 comments 6623352353 and 6623445738 contain the sanitized observation record:
- 0211 KOSPI screen: PC clock 2026-11-04 14:31:19 KST; latest displayed time-series row 14:31:10. The 9-second difference is only between visible row label and PC observation clock; it is not REST latency or proof of source age.
- 0213 KOSPI screen: PC clock 14:31:35; visible constituent quote fields, but no definitive ka20001-vs-ka20002 field attribution.
- 0797 KOSPI screen: PC clock 14:31:35; selected business date 2026-11-04 and investor dimensions visible; no intraday as-of / aggregation / last-update timestamp label visible in the supplied view.
- The 0211 frame is 16 seconds earlier than 0213/0797. The three screenshots are not a simultaneous multi-screen capture.
- The operator-side HTS screen-observation portion is complete; the REST response pair was not provided or executed.

### Combined evidence decision

| Requirement | Current finding |
|---|---|
| Identify HTS screen for ka20001 | CONFIRMED: 0211 and 0213 |
| Resolve ka20001 vs ka20002 field ownership | OPEN |
| Identify HTS screen for ka10051 | CONFIRMED: 0797 |
| ka10051 visible intraday as-of time | NOT VISIBLE in supplied 0797 view |
| Compare ka20001 response to same-observation HTS | NOT RUN |
| Compare ka10051 response to same-observation HTS | NOT RUN |
| Prove ka20001 tm_n date/timezone / summary relationship | NOT PROVEN |
| Prove ka10051 response source timestamp | NOT PROVEN |
| Prove 300-second source freshness | NOT PROVEN |

### Next action — narrow, already mapped comparison

1. Do not repeat the completed HTS screen identification/photography as a standalone task.
2. The remaining technical evidence is a paired TR response for KOSPI and KOSDAQ, compared with the corresponding HTS screen at the closest feasible observation instant:
   - ka20001: screens 0211 and 0213, with field ownership explicitly separated; inspect both the top-level summary and `inds_cur_prc_tm` rows.
   - ka10051: screen 0797; record whether any explicit as-of/aggregation time appears, not merely the selected date or PC clock.
   - ka90005 / 0768 is only a control and must not be used to infer target-TR timestamp semantics.
3. This comparison requires its own bounded, explicit authorization before any provider/TR call or new capture. No such exact authorization is inferred from the general request to continue project work.
4. Keep real TR payload values, screenshots, data extracts, DBs and logs private. Public GitHub receives only screen/TR identifiers, sanitized process metadata, method, status and evidence hashes, consistent with the vendor's own-use-only guidance.
5. If the paired display still cannot establish a deterministic timestamp meaning, send a narrow support follow-up quoting the exact mapped screen and field(s); do not guess a timestamp contract.

### Data-use rule from the support reply

The user-supplied support reply states that a personal customer may use REST API data only for their own investment purpose and may not provide or redistribute it to third parties. This project must therefore keep Kiwoom market data, screenshots, captures and derived data in the user's private environment. Public repository commits must remain free of actual market-data values/payloads and personal information. This records vendor guidance, not independent legal advice.

### Gate status

- Kiwoom support reply reviewed: COMPLETE (procedural answer only).
- Official mapping attachment: PASS.
- HTS operator observation for 0211/0213/0797: COMPLETE.
- REST↔HTS paired response: NOT RUN / awaits separate bounded authorization.
- ka20001 / ka10051 source-time semantics: UNVERIFIED.
- ALL_MARKETS_FRESH_INPUT_GATE: NOT_PROVEN; 300-second ceiling unchanged.
- BWU-19: BLOCKED / NOT RUN; BWU-20: NOT READY; Production Recovery: NOT PROVEN.
- No source code, schema, normalizer, TR selection, capture contract, freshness threshold, runtime, DB, execution setting, main branch or PR lifecycle changed by this consolidation.


## 23. Additional HTS 0211 observation and narrowed REST-pair handoff (2026-11-04)

### Additional private operator observation

A further user-supplied screenshot was reviewed in the private conversation. No image or raw market data is committed.

- Screen: `[0211] 업종시세 - 업종현재가 (KRX)`
- Selected view: `종합(KOSPI)`, `시간대별`
- Visible PC date/time: 2026-11-04 14:55:15 KST
- Latest visible time-series row: 14:55:10
- Difference between PC clock and latest row label: approximately 5 seconds
- Visible time-series columns: time, current value, difference, rate, volume, cumulative volume.

Interpretation:
- This is another HTS-only observation, not a REST↔HTS pair.
- The ~5-second display difference is not REST latency, a source-age guarantee, or proof that `tm_n` timestamps the top-level summary.
- It does not establish the date/timezone semantics of `ka20001.inds_cur_prc_tm[].tm_n`, the summary timestamp, or field ownership between `ka20001` and `ka20002`.
- The screenshot stays private; no values or image were published.
- This observation is supplementary only. It does not reopen the already-completed screen-identification task.

Related private-observation comment: Issue #22 comment 6623776423.

### Correct next step — no repeat HTS photography

The operator-side screen/layout observation is complete. The remaining comparison should be run only by the operator through the existing approved local procedure, after a separate explicit bounded authorization for the exact read-only TR call has been recorded. Do not improvise an API script or use credentials in chat.

For each one-market-at-a-time pair:
1. Select the matching HTS market and target screen (0211/0213 for `ka20001`; 0797 for `ka10051`) and note the PC KST clock immediately before the request.
2. Issue only the specifically authorized read-only TR with the exact request parameters that match the HTS filters. Do not infer `ka10051` amount/quantity mode or exchange type from the 0211 image; obtain those from the actual 0797 selection and existing request-builder contract.
3. Record request-start and response-received PC KST timestamps, TR code, market, exact non-secret request parameter values, HTTP/return status, and whether the HTS view refreshed during the interval.
4. Capture the corresponding HTS screen as close to the request/response interval as practical, recording any visible row clock/as-of label. For 0211 distinguish the top-level summary from each `inds_cur_prc_tm` row; for 0797 distinguish selected business date from an actual as-of/aggregation time.
5. Retain the raw JSON and screenshot privately on the user's machine. Do not paste raw market values/payloads into public GitHub. The review can use a private attachment or redacted field-level comparison; public GitHub receives only statuses, field names, sanitized timings/method and hashes.

Stop conditions:
- No request if the exact parameter set, endpoint, or bounded authorization is not explicit.
- Respect Kiwoom's currently applicable rate-limit guidance; do not batch/retry or paginate unless explicitly included in the authorization.
- Do not start/restart/stop Consumer, Adapter, OpenAPI+, or touch DB/process/config/ports as part of this TR comparison.
- One matching value is not source-time proof. A same-interval match may support field correspondence, but timestamp semantics require authoritative field/date/timezone/aggregation definition.
- If the API response lacks an authoritative timestamp, record `SOURCE_TIME_NOT_EXPOSED`; do not map receipt time, `base_dt`, PC clock or `tm_n` to an unrelated summary field.

### Updated state

- HTS-PAIR-01 screen identification/layout observation: COMPLETE.
- Additional 0211 KOSPI observation at 14:55:15 KST: RECORDED.
- REST↔HTS same-observation pair: NOT RUN.
- `ka20001` / `ka10051` source-time semantics: UNVERIFIED / MISSING.
- `ALL_MARKETS_FRESH_INPUT_GATE`: NOT_PROVEN; 300-second ceiling unchanged.
- BWU-19: BLOCKED / NOT RUN; BWU-20: NOT READY; Production Recovery: NOT PROVEN.
- No provider API/TR call, capture, runtime/DB/lifecycle operation, code/schema/freshness change, Actions, main update, merge or retarget was performed by this documentation update.

## 24. Operator-run BWU-17 SQLite source-time column audit (2026-11-04)

### Exact candidate and method
The operator located and inspected this exact historical candidate:
`runtime_data/validation/issue22_bwu17_20261102/evidence/AI-KG-Issue22-FreshInput-Harness-20261102T010153Z-39b11464/raw.sqlite3`

The local inspection used SQLite URI `mode=ro` and `PRAGMA query_only=ON`. It performed no API/provider calls, process lifecycle actions, Consumer attachment, or database writes.

### Observed results
- Required columns were present.
- Six `raw_capture` rows were examined: two each for `ka90005`, `ka20001`, and `ka10051`.
- For every endpoint, `source_time_raw_present=0/2`, `source_time_present=0/2`, and `source_time_quality=MISSING` for 2/2 rows.
- All six displayed rows had `source_time_raw=NULL` and `source_time=NULL`.
- The previous payload scan found no `source_time` key in any of the six `payload_raw` JSON payloads.
- `received_at` and `capture_completed_at` were populated, separated by approximately 1–2 microseconds. They remain local capture/receipt timestamps and are not source observation timestamps.
- SHA256 before and after was identical: `D82696C2E11ADCC21B4E30F546CA325AF1BE7BED8A9808A98612C45D20531E41`; `DB_UNCHANGED=True`.
- Transcript: `runtime_data/validation/bwu19/bwu19_source_time_columns_20261104.log`.

### Evidence interpretation
This is direct evidence that this particular 2026-11-02 BWU-17 evidence DB persisted all six rows with source-time fields NULL and quality MISSING. It does not contradict the separate, limited BWU-18 ka90005 source-time PASS for a different capture; this DB does not upgrade that result.

The candidate is historical and cannot satisfy the current 300-second freshness ceiling. No current all-market freshness conclusion can be drawn from it.

### Gate disposition
- BWU-17 offline storage/schema/source-time-column audit: PASS.
- BWU-19 runtime Consumer delivery: PARTIAL / INCOMPLETE; not passed by this offline DB audit.
- BWU-20: NOT READY.
- ka20001 / ka10051 source-time: UNVERIFIED.
- ALL_MARKETS_FRESH_INPUT_GATE: NOT_PROVEN.
- 300-second ceiling and all fail-closed rules unchanged.

The next material source-time evidence remains an authoritative Kiwoom clarification or a separately authorized, correctly paired observation that establishes the actual field/date/timezone/aggregation semantics. Do not repeat this historical DB inspection, infer source time from receipt/capture timestamps, or change TR mapping/schema/freshness policy.

This addendum records operator-provided evidence only. No main update, PR merge/retarget, Actions, provider/OAuth/API request, runtime/process operation, database mutation, credential handling, or execution/order action was performed.

## 25. BWU-19 operator-authorized Consumer observation and runtime correlation (2026-11-04)

This section supersedes the earlier pre-observation status statements in Sections 4, 5 and 9 where they said the five-GET runtime observation had not yet run. It does not change the source-time or freshness gates.

### Bounded loopback GET observations
The operator separately authorized and executed the exact five read-only GET observations against the existing listener at `127.0.0.1:18766`, one attempt each, without retries or redirects:

| Route | HTTP result |
|---|---:|
| `GET /health` | 200 |
| `GET /v1/capabilities` | 200 |
| `GET /v1/diagnostics/market-ingest` | 404 |
| `GET /v1/markets/KOSPI/snapshot` | 404 |
| `GET /v1/markets/KOSDAQ/snapshot` | 404 |

The earlier attempted `/v1/snapshots/{market}` spellings were invalid and are excluded from route conclusions.

Health response reported `READY_NO_DATA`, `read_only=true`, `execution_enabled=false`, `raw_market_stream_exposed=false`, and `feature_usage_class=RESEARCH`. Capabilities returned HTTP 200 and advertised products, but declarations do not prove that the runtime has populated or fresh data.

### Process and source correlation
Operator read-only process inspection recorded:
- Listener: `127.0.0.1:18766`
- PID: `20524`
- Executable: Python 3.12 at the user's LocalAppData installation.
- Command: `09_Validation/tools/run_consumer_api.py --bind 127.0.0.1 --port 18766`
- No `--market-capture-db`, `--market-capture-max-age-sec`, or `--market-capture-start-after-sequence` arguments were present.

Current-main source inspection shows the `/v1/markets/{market}/snapshot` route returns 404 when the runtime has no market snapshot, and the optional market-capture poller is constructed only when `--market-capture-db` is supplied. This is consistent with the observed `READY_NO_DATA` and snapshot 404s. The exact imported source revision of the running process has not been proven, so this is a strong configuration correlation, not a complete runtime root-cause proof.

### Offline BWU-17 database audit
The exact historical candidate DB was inspected separately in read-only mode:
- Six rows total, two each for ka90005, ka20001 and ka10051.
- All six rows had `source_time_raw=NULL`, `source_time=NULL`, and `source_time_quality=MISSING`.
- No `source_time` key was found in the raw payloads.
- SHA256 before/after matched: `D82696C2E11ADCC21B4E30F546CA325AF1BE7BED8A9808A98612C45D20531E41`.
- Transcript: `runtime_data/validation/bwu19/bwu19_source_time_columns_20261104.log`.

This 2026-11-02 DB is historical, was not attached to the Consumer, and cannot satisfy current 300-second freshness.

### Evidence and gate disposition
- Existing Consumer process/listener and health/capabilities reachability: PASS.
- Diagnostics endpoint: 404 observed.
- Correct KOSPI/KOSDAQ snapshot routes: 404 observed; no snapshot payload obtained.
- Optional market-capture poller flags: absent from observed process command line.
- Consumer data delivery and current snapshot completeness: NOT PROVEN.
- ka20001 / ka10051 source-time: UNVERIFIED.
- ALL_MARKETS_FRESH_INPUT_GATE: NOT_PROVEN.
- BWU-19: PARTIAL / INCOMPLETE — NOT PASS.
- BWU-20: NOT READY.
- Production Recovery: NOT PROVEN.

Issue #22 evidence references:
- 6631053012: first bounded Consumer probe and process identity.
- 6631116434: health/capabilities payload interpretation.
- 6631173779: corrected KOSPI/KOSDAQ route results.
- 6631328191: process command-line and historical DB candidates.
- 6632118631: dedicated source-time column audit.
- 6632178081: source-time audit linked to this continuation review.

### Next executable path
Do not attach the historical DB or restart/reconfigure the running Consumer. Do not repeat the same five GETs or historical DB inspection. The remaining route to a valid BWU-19/BWU-20 proof requires a newly scoped and separately approved operational run using a current, fresh capture source, an exact Consumer source revision, isolated DB/cursor identity, and the existing acceptance checklist. The unresolved ka20001/ka10051 source-time semantics remain an independent blocker; a Consumer HTTP 200 alone cannot satisfy them.

No Adapter/Consumer lifecycle change, provider/OAuth request, new Production capture, DB mutation, Actions, main update, PR merge/retarget, or execution/order action was performed in this follow-up documentation update.

## 26. Repository-state reconciliation and next-step decision (2026-11-04)

### Governance and source-of-truth recheck
The following current-main governance sources were re-read:
- `PROJECT_INSTRUCTIONS.md`
- `PROJECT_OPERATING_GUIDE.md`
- `README.md`
- `10_Ops/architecture/GATEWAY_OPERATING_MODEL.md`
- `01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md`

The current main SHA pinned by PR #71's base is `8f06d39a14a193ab9265caaa127bddc88b7a1715`. PR #71 compares as 18 commits ahead / 0 behind and changes only this review document. No main change is included.

### PR #66 — reconnect argument candidate is not the present runtime fix
PR #66 was re-reviewed, including its exact changed-file list, diff, config on its branch and current-main config.

Verified:
- PR #66 is Draft/Open/Unmerged and is based on `fix/issue22-freshness-delivery-contract-20261030`, not directly on current main.
- Its five-file scope centralizes Consumer launch-argument construction in `Get-ConsumerLaunchArguments` and reuses it for normal start and controlled Consumer reconnect.
- Its existing operator-recorded SafeOffline evidence on exact HEAD `e0f5802682e25ce080706d45b3a021317b31cbb1` reports 183 Ops tests passed and the PowerShell argument-builder smoke passed.
- The current-main `10_Ops/config/ops_config_v0.1.json` explicitly has `consumer.market_capture.enabled=false`, empty database path, and null max-age/cursor. The same default-off configuration is present on PR #66's branch.
- Therefore the observed live command line lacking `--market-capture-db` is consistent with the current default-off config; it is not, by itself, proof that PR #66's reconnect fix is missing or that enabling the feature is safe.
- PR #66's source-level fix applies only when an operator has explicitly configured market capture. It does not supply a valid current DB, cursor, source-time semantics, or fresh data.

Decision:
1. Do not merge or retarget PR #66 as part of this BWU-19 task. Its base is stacked and it does not solve the current no-data/freshness blockers.
2. Do not change the checked-in default to enable capture. A current database path, explicit cursor, approved capture cadence/session, source-time gate and operational authorization are not established.
3. Preserve PR #66 and its 183-pass SafeOffline record as a conditional reconnect-argument candidate only.

### PR #67 / #68 dependency-chain disposition
- PR #67 is Draft/Open/Unmerged and is based on `fix/issue22-manifest-numeric-return-code-20261030`.
- PR #68 is Draft/Open/Unmerged and is based on PR #67's branch `tooling/issue22-bwu17-window-0930-1100-20261102`.
- Their history is a dependent candidate chain, not independent main-based PRs. Existing exact-head offline evidence remains historical and should not be rerun without a source change or a specific evidence discrepancy.
- PR #71 remains a separate documentation-only branch based directly on main. No retarget or merge is proposed.

### Official Kiwoom guide cross-check
The current official REST API guide index lists:
- `ka10051` — 업종별투자자순매수요청
- `ka20001` — 업종현재가요청

Official guide: https://openapi.kiwoom.com/m/guide/apiguide

This confirms the current TR names/category only. The index does not publish the field-level date/timezone, observation-time, aggregation-time or update-cadence semantics needed for the active freshness gate. It does not supersede the pinned official schema audit or the pending vendor clarification. No source-time mapping change follows from this web check.

### Current consolidated status and project-owner decision
| Gate / work item | Status | Decision |
|---|---|---|
| Governance and shared runtime rules | RECONFIRMED | Preserve |
| BWU-17 six-record capture/persistence | PASS for that run only | Historical evidence |
| BWU-17 candidate DB source-time columns | PASS as an offline audit; all six source-time fields MISSING | Do not claim source freshness |
| BWU-18 | PASS_LIMITED | ka20001/ka10051 remain UNVERIFIED |
| BWU-19 | PARTIAL / INCOMPLETE | No snapshot body; no data-delivery pass |
| BWU-20 | NOT READY | Blocked by prerequisites |
| ALL_MARKETS_FRESH_INPUT_GATE | NOT_PROVEN | Keep fail-closed; 300 seconds unchanged |
| PR #66 reconnect args | Conditional source fix reviewed; exact-head SafeOffline evidence exists | Preserve draft; do not enable capture |
| Issue #9 stock live acceptance | NOT VERIFIED | Separate exact-symbol/window approval required |
| Issue #23 history continuation | Existing candidate PR #24 remains unvalidated on exact deployed OCX behavior | Preserve Collector fail-closed; do not run live |

### Minimum remaining work to reach the Issue #22 goal
The remaining work is not another generic source review, mapping search, HTS screen-identification pass, or historical DB scan. Sections 13–25 supersede earlier statements in this document that the Kiwoom reply or HTS mapping was still pending.

1. **Vendor guidance and HTS mapping are already obtained.** The Kiwoom support reply is recorded in Issue #22 comment 6622822690; the official 2025-11-06 PDF/Excel mapping attachment is audited; and operator-side HTS observations for 0211, 0213 and 0797 are recorded. The reply did not define source-time semantics.
2. **The next source-time evidence is a paired REST↔HTS observation**, not another HTS-only screenshot. Cover KOSPI and KOSDAQ with exact request parameters taken from the actual HTS selections: ka20001 against 0211/0213 (separating ka20001/ka20002 field ownership) and ka10051 against 0797. A separate explicit authorization is required before any TR/API request or new capture; general project autonomy is not that authorization. Use one market/request at a time, respect the verified Kiwoom rate limit, and retain raw responses/screenshots privately.
3. Compare only corresponding fields and time labels. A matching value or PC clock does not prove source time. If no authoritative source timestamp/date/timezone/aggregation meaning is exposed, record `SOURCE_TIME_NOT_EXPOSED` / `UNVERIFIED`; do not derive it from `received_at`, `capture_completed_at`, `normalized_at`, `base_dt`, or an unrelated `tm_n` row.
4. Only after a new current capture and its source-time/cursor review pass may a separate BWU-19 operational authorization be prepared with exact Consumer SHA, isolated DB/cursor, loopback port, GET allowlist, watchdog and teardown. Do not attach the historical 2026-11-02 DB or restart/reconfigure the shared Consumer.
5. Run BWU-20 only after BWU-19 and all-market source freshness are actually proven.

No new runtime action, Provider/OAuth/API request, production capture, process lifecycle change, database mutation, config enablement, GitHub Actions, main update, PR merge/retarget, or order/execution action was performed by this reconciliation.

## 27. Consolidated continuation checkpoint — superseding status (2026-11-04)

This section is the latest authoritative checkpoint for this review branch. It supersedes earlier statements in Sections 3–26 wherever they say that the REST↔HTS capture/reconciliation or the bounded Consumer diagnostic observation is still pending. Historical evidence and its limitations remain preserved.

### 27.1 Governance and branch state rechecked

- Current `main` base: `8f06d39a14a193ab9265caaa127bddc88b7a1715`.
- PR #66–#71 were re-read on 2026-11-04; all remain Draft / Open / Unmerged.
- PR #66 is a conditional Consumer reconnect-argument candidate on a stacked base; its SafeOffline tests do not prove fresh-data delivery or justify enabling capture.
- PR #67/#68 are a dependent capture/validation candidate chain; their existing exact-head evidence remains historical and should not be repeated without a source change or specific discrepancy.
- PR #69/#70 are older handoff backups. PR #71 remains the active documentation-only continuation branch based directly on main.
- No main update, PR merge/retarget, Actions run, deployment, issue closure, destructive cleanup, runtime/process/lifecycle action, shared DB/config change, provider/OAuth/API call, or order/execution action was performed.

### 27.2 Kiwoom support and official HTS mapping — status corrected

The REST API technical inquiry was submitted by the operator and a Kiwoom support reply was received (Issue #22 comment 6622822690). The reply recommends using Kiwoom's official HTS↔TR mapping attachment and comparing the selected TR response with the mapped HTS screen. It does not define the target TRs' source observation timestamp, date/timezone semantics, aggregation time, update cadence, maximum latency, or a 300-second guarantee.

The official mapping attachment (PDF and Excel, update date 2025-11-06) was audited:
- `ka20001` maps to HTS 0211 and 0213; both screens also list `ka20002`, so field-level attribution between the two TRs remains unresolved.
- `ka10051` maps to HTS 0797.
- `ka90005` maps to HTS 0768 as a separate control.
- HTS 0620 is the distinct sector-chart family, not an automatic substitute.

Operator-side HTS screen/layout observations for 0211, 0213 and 0797 are complete. They establish visible fields and labels only; they do not independently establish REST source-time semantics.

**Do not describe the REST support reply or HTS mapping attachment as still pending.** The separate OpenAPI+ night-session callback inquiry is independent and remains pending; do not conflate the two inquiries.

### 27.3 Bounded REST↔HTS capture and value reconciliation — completed

The operator supplied the execution transcript for the separately approved four-request read-only capture. Issue #22 comment 6633074528 records:
- Exactly four requests: `ka20001` KOSPI/KOSDAQ and `ka10051` KOSPI/KOSDAQ.
- All four provider return codes were zero and all four responses were persisted to the isolated local evidence DB.
- `ka10051` used amount basis and `stex_tp=3); the exchange choice remains qualified as inferred from the HTS global integrated-quote mode, not an explicit 0797 selector.
- Raw payloads, SQLite DB and complete manifest remain local/private.

Issue #22 comment 6633093342 records the value-level reconciliation:
- `ka20001` displayed KOSPI/KOSDAQ summary and breadth values matched the supplied HTS 0211 observations.
- `ka10051` aggregate investor rows matched the supplied HTS 0797 amount(억) observations.
- These are same-date displayed-value matches only. They do not prove synchronized observation time, provider timestamp semantics, general all-session behavior, or a freshness SLA.

No repeat of this four-call capture or value comparison is required absent a material source change or a specific evidence discrepancy.

### 27.4 Source-time evidence — current exact disposition

The official source pin remains Kiwoom-Securities/Kiwoom-REST-API commit `953e5dbff123f437ab4d11a78a95191a685eb51f`.

- `ka20001`: official schema describes `inds_cur_prc_tm[].tm_n` as HHmmss. The official example maps it to the time-series rows, not to the separate top-level summary. Its trading date, timezone, and relationship to summary fields remain unproven.
- `ka10051`: `base_dt` is a request 기준일자. The pinned published response schema/example does not expose a response observation timestamp. No timestamp-bearing market-wide sector-investor equivalent has been established.
- `ka20004.cntr_tm` is a full date-time field on a separate sector tick-chart contract; it is not an automatic source-time substitute for `ka20001` summary or `ka10051` investor flow.
- `ka20005`, `0J`, `0U`, and other adjacent candidates do not provide a proven equivalent contract for the target fields.
- `ka10010` is stock-code-scoped program-trading data, not sector-wide investor net-buy; it is excluded as a `ka10051` substitute (Issue comment 6633527221).
- Existing `ka20001` and `ka10051` normalizers emit `source_time=None` / `MISSING`. `received_at`, `normalized_at`, capture time, PC clock, `base_dt`, or an unrelated TR timestamp must not be promoted to source_time.

The follow-on official example audit is recorded in Issue #22 comment 6633674628. It does not supersede the earlier pinned complete-schema findings; it narrows what the example field mappings alone demonstrate.

Disposition:
- `ka20001` source time: UNVERIFIED.
- `ka10051` source time: UNVERIFIED / NOT EXPOSED in the pinned published response schema.
- `ALL_MARKETS_FRESH_INPUT_GATE`: NOT_PROVEN.
- 300-second freshness ceiling: unchanged.
- No parser, normalizer, schema, capture-list, TR-selection, freshness-policy, or decision-eligibility change is justified.

### 27.5 Consumer observation — diagnostic pass is not acceptance

The bounded five-GET diagnostic observation against the already-existing loopback listener at `127.0.0.1:18766` was separately authorized and performed in the earlier evidence set:
- `/health`: HTTP 200.
- `/v1/capabilities`: HTTP 200; health state `READY_NO_DATA`.
- `/v1/diagnostics/market-ingest`: HTTP 404.
- KOSPI and KOSDAQ snapshot routes: HTTP 404.
- No snapshot payload was obtained; actual Consumer data delivery and current snapshot completeness remain NOT PROVEN.
- The observed process command line lacked market-capture DB/poller arguments; exact imported source revision was not proven.

This diagnostic observation is complete and must not be repeated as if it were still pending. It is not a successful fresh-data acceptance run. Any further BWU-19 acceptance operation requires a new, exact scope and authorization, including current Consumer source SHA, fresh capture source, isolated DB/cursor identity, endpoint allowlist, loopback port, timeout/watchdog, response-field allowlist, stop conditions and teardown. Do not attach the historical DB or restart/reconfigure the shared Consumer. A new operational authorization is not supplied by this documentation update.

### 27.6 Consolidated gate status

| Work item / gate | Current status |
|---|---|
| BWU-17 bounded capture/persistence | PASS for the exact historical runs only |
| BWU-18 offline source-time/cursor audit | PASS_LIMITED |
| REST↔HTS displayed-value reconciliation | PASS for the paired same-date evidence; not timestamp proof |
| Official REST support reply and HTS↔TR mapping | RECEIVED / AUDITED; source-time semantics not answered |
| OpenAPI+ night-session callback inquiry | PENDING |
| `ka20001` source time | UNVERIFIED |
| `ka10051` source time | UNVERIFIED / NOT EXPOSED in published response schema |
| `ALL_MARKETS_FRESH_INPUT_GATE` | NOT_PROVEN; 300-second ceiling unchanged |
| Consumer diagnostic reachability | PASS for health/capabilities only |
| Consumer snapshot delivery/completeness | NOT PROVEN; snapshot routes returned 404 |
| BWU-19 | PARTIAL / INCOMPLETE |
| BWU-20 | NOT READY |
| Production Recovery | NOT PROVEN |
| Issue #22 | OPEN |

### 27.7 Next work order

1. Await the separate OpenAPI+ night-session callback response. Preserve the full response and inquiry reference; make no FID, registration, relogin, restart or binary change while it is pending.
2. Do not repeat the already completed REST↔HTS four-call capture, value reconciliation, HTS screen identification, official mapping/schema audit, five-GET diagnostic observation, or historical SQLite source-time scan.
3. Continue only genuinely new, bounded GitHub-only review while waiting. The next implementation decision depends on authoritative evidence or a separately authorized new operation; do not manufacture progress by repeating completed work.
4. Keep `ka20001`/`ka10051` source time UNVERIFIED, the 300-second gate fail-closed, BWU-19 PARTIAL/INCOMPLETE, and BWU-20 NOT READY until their actual prerequisites are met.

This checkpoint is documentation-only. It does not authorize or perform a new TR/API request, Production capture, Consumer/Adapter operation, database access/mutation, configuration change, or any order/execution action.
