# AI-Kiwoom-Gateway — 저장소 정상화 사전 정독 및 누락 점검
- 검토일: 2026-11-05 (KST)
- 검토 저장소: cje2142/AI-Kiwoom-Gateway
- Main 기준: `8f06d39a14a193ab9265caaa127bddc88b7a1715`
- 검토 브랜치: `docs/repository-normalization-review-20261105`
- 성격: GitHub-only 정적 검토 및 후속 작업 정리
- 상태: FINDINGS RECORDED / MAIN UNCHANGED / NO RUNTIME AUTHORIZATION

## 1. 총괄 결론
v0.1 동결 계약과 공통 Gateway 소유권 경계는 유지한다. 현재 미완료 핵심은 과거 Consumer 관찰에서 시장 스냅샷이 비어 있었고, 두 REST TR의 원천시각 계약이 입증되지 않았으며, 별도 OpenAPI+ 야간 콜백 문제가 남아 있다는 것이다. 기존 PASS 증거를 현재 Freshness 증거로 확대하지 않는다. 300초 기준, 동결 스키마, FID/TR 매핑, Adapter 생명주기, 주문 제한은 변경하지 않는다.

## 2. 검토 범위
main 전체 Git tree 591개 항목을 조회했다(응답 truncation 없음). 프로젝트 지침, README/VERSION_STATUS/CHANGELOG, 고정 Data/Collector/Normalizer/DQ 계약, Shared Gateway 정책, Gateway Operating Model, Ops Runbook, Stable Operations Readiness, Consumer API·market REST bridge·ka20001/ka10051 normalizer, Consumer runner, field registry·예시 설정, SafeOffline 및 lifecycle guard 스크립트, Issue #22 증거, PR #66~#71을 대조했다. GitHub 정적 검토만 수행했고 로컬 checkout, Actions, Provider/OAuth/API, HTTP, DB, 프로세스/운영 환경은 접근하지 않았다.

## 3. 확인된 정리·누락 사항

### N1 — README / VERSION_STATUS 최신 상태 참조가 11월 Issue #22보다 오래됨
- main README의 최신 운영 체크포인트와 새 채팅 인계는 2026-10-09 문서를 가리키며, REST 시세 검증 pending이라는 표현도 11월 4일 네 건 캡처 및 HTS 표시값 대조보다 앞선 상태다.
- VERSION_STATUS는 2026-09-30 기준이며 이전 Phase 7 Market Snapshot/Consumer READY 결과를 적고 있지만, 11월 Consumer 관찰과 원천시각 미해결을 포함하지 않는다.
- 과거 날짜별 검증 기록 자체는 유효한 역사 근거이므로 덮어쓰거나 삭제하지 않는다.
- 조치: 향후 문서 전용 PR에서 README에 historical baseline과 latest continuation을 구분하는 V11/Issue #22 포인터만 추가한다. VERSION_STATUS는 과거 기준일과 현재 continuation을 분리해 안내한다. 이번 브랜치에서는 main 문서를 수정하지 않는다.

### N2 — Consumer 수신시각(age) 필터는 Provider 원천시각 Freshness가 아님
- `SQLiteMarketCapturePoller._freshness_gate()`는 `received_at`으로 나이를 계산하고 `freshness_basis=RECEIVED_AT_AGE_ONLY`로 진단한다.
- ingestor diagnostics의 `source_verification`은 `PENDING_DIRECT_RUNTIME`이다.
- ka20001/ka10051 normalizer는 `source_time=None`, `source_time_quality=MISSING`을 유지하며 `received_at`, `normalized_at`을 분리 보존한다.
- bridge는 두 후보를 품질 평가기에 전달할 때 `SPEC_VERIFIED`를 사용한다. 이는 스펙/필드 검증이지 원천시각 또는 현 시점 신선도 증거가 아니다.
- 수신 후 경과시간 제한은 Gateway 수신 시각만 제한하며 공급자 데이터 관측·집계 시각을 증명하지 않는다. 다만 현재 all-market Fresh Input Gate가 NOT_PROVEN으로 fail-closed되어 있어 이것만으로 동결 계약 위반이라고 단정하지 않는다.
- BWU-19 수락 전 Consumer 및 하위 Master readiness가 `received_at`만으로 이 두 TR을 300초 신선/의사결정 가능 데이터로 승격하지 않는지 확인한다. 구체적인 실패 증거와 승인된 계약 검토 없이는 코드 수정하지 않는다.

### N3 — Explicit cursor는 필요하지만 durable restart checkpoint가 아님
- poller는 명시적인 0 이상 `start_after_sequence`를 요구한다. 자동 historical backfill 및 durable checkpoint는 없다고 코드가 명시한다.
- stale/poison row 이후 cursor 진행 규칙이 있다. 따라서 BWU-19 수락 전 cursor와 capture/run/DB identity, sequence 경계를 입증해야 한다. 재시작 이후 누락/중복이 없다고 가정하지 않는다.
- durable cursor 기능을 이번 검토에서 추가하지 않는다.

### N4 — Health / diagnostics / snapshot 의미 분리
- `/health`는 ConsumerRuntime에 어떤 데이터든 있으면 READY, 없으면 READY_NO_DATA이며, 시장 스냅샷 준비 전용 지표가 아니다.
- 시장 snapshot은 runtime에 결과가 없으면 404다.
- main의 `/v1/diagnostics/market-ingest`는 poller/ingestor 미설정 시 HTTP 200 본문에 `status=DISABLED`, `reason=market_capture_db_not_configured`를 반환한다.
- 과거 diagnostics 404는 당시 실행 프로세스의 source/config identity가 입증되지 않았으므로 현재 main의 결정적 동작 또는 root cause 증거로 쓰지 않는다. 과거 관찰 자체는 역사 기록으로 유지한다.
- health/capabilities 200은 시장 데이터 전달·완전성·전체 Source-Time Freshness 증거가 아니다.

### N5 — Shared runtime 소유권 문구 해석
- 정책 2절의 Consumer process 소유는 공유 Gateway Consumer API 서비스의 lifecycle을 의미한다.
- 16절과 Gateway Operating Model은 하위 Trading/Market Master의 consumer-side adapter, runner, persistence, analysis process는 각 하위 프로젝트 소유임을 분명히 한다.
- 기존 문서에 후속 설명이 있으므로 정책 변경은 불필요하다. 운영 시 16절 및 Gateway Operating Model의 경계를 함께 적용한다.

### N6 — BWU-19 체크리스트는 과거 문서 브랜치에 보존된 원본
- 원문 전체를 Issue #22 comment 6569908975의 정확한 원본 핀에서 회수해 읽었다.
- 파일 경로: `10_Ops/docs/ISSUE22_BWU19_ISOLATED_CONSUMER_ACCEPTANCE_CHECKLIST_2026-10-30.md`
- Branch: `docs/handoff-continuation-20261030`
- Commit: `1101dc8112ab32e865fe1c9f3733c3c239ba2924`
- Blob SHA: `03f64ec8696a44301baa2d0602f6d6f3873fa466`
- 관련 PR: #65 (Draft / Open / Unmerged).
- 이 경로가 main 및 V11 tree에는 없지만, 과거 전용 문서 브랜치의 커밋과 blob에 온전하게 보존되어 있다. 따라서 체크리스트 내용의 누락이 아니라 최신 handoff에서 원본 위치와 보존 위치를 연결하지 못한 문서 참조 문제다.
- 체크리스트 원문에는 필수 선행조건, 격리 규칙, Gate A–E, stop/teardown 조건, 결과 상태 vocabulary, 증거 packet이 이미 정의되어 있다. `--disable-openapi-bridges` 사용 시 stock/futures bridge는 제외되고 market-capture poller는 독립적으로 실행된다는 소스 검토도 포함되어 있으나 이 상호작용은 런타임 검증된 것이 아니다.
- 조치: 기존 blob/commit을 원본으로 재사용한다. 새 체크리스트를 중복 생성하거나 기존 브랜치 문서를 main으로 옮기지 않는다. 필요할 경우 향후 handoff에서 정확한 commit/blob 링크를 추가하되, 이 문서 자체는 런타임 실행 권한을 부여하지 않는다.

### N7 — Issue #22 댓글 999개 제한으로 최신 답변 부재를 단정할 수 없음
- Issue API가 999개 댓글을 반환했으나 가장 최근 페이지까지 빠짐없이 반환됐는지 확인할 cursor가 없었다.
- 알려진 ID 직접 조회로 REST support reply 6622822690은 확인했다. 이 답변은 HTS/TR 매핑과 비교 절차 안내일 뿐 ka20001/ka10051 Source-Time을 정의하지 않는다.
- REST 답변과 별도 OpenAPI+ 야간 콜백 문의는 독립 항목이다.
- 최신 회신 판단은 댓글 목록 길이에 의존하지 않고 알려진 공식 문의 근거, 신규 답변 원문, PR 최신 본문을 직접 확인한다.

### N8 — PR #66~#68 stacked dependency
- #66은 freshness-delivery branch를 base로 한다. #67은 manifest/capture branch를 base로 하고 #68은 #67 branch를 base로 한다.
- 따라서 세 PR은 독립 main-base PR이 아니다. 개별 merge/retarget 시 선행 변경 누락 또는 중복 위험이 있다.
- #69/#70은 과거 handoff, #71은 최신 V11 continuation이다. 기존 tested pins를 보존하고 merge/retarget하지 않는다.

### N9 — README / CHANGELOG / VERSION_STATUS 역할
- CHANGELOG는 9월 Ops/계약 작업의 역사 이력으로 보존하며 Issue #22 일일 진행을 중복 기록하지 않는다.
- VERSION_STATUS는 v0.1 freeze 당시 기준일을 표시하는 역사 문서로 두고, 최신 진행은 별도 handoff에서 관리한다.
- 즉시 정리는 이 review를 continuation에 연결하는 수준으로 제한한다. README/main pointer 교체는 별도 PR 범위다.

## 4. 상태 표현 기준
- BWU-17: exact bounded capture/persistence run에 한정한 PASS. 현재 Freshness 증거 아님.
- BWU-18: exact offline audit의 PASS_LIMITED. ka90005 Source-Time은 해당 capture 범위에 한정.
- 2026-11-04 REST↔HTS: 해당 paired observation의 표시값 대조 PASS.
- Consumer 과거 관찰: health/capabilities 도달성 200, READY_NO_DATA, market snapshot 404. 데이터 전달 acceptance PASS가 아님.
- BWU-19: PARTIAL / INCOMPLETE. 진단 관찰과 성공한 acceptance run을 구분하며, 신규 정식 runtime acceptance는 NOT RUN / BLOCKED (신규 capture/BWU-18/별도 승인 전).
- ka20001 / ka10051 Source-Time: UNVERIFIED.
- ALL_MARKETS_FRESH_INPUT_GATE: NOT_PROVEN, 300초 기준 변경 금지.
- BWU-20: NOT READY. Production Recovery: NOT PROVEN.
- REST 기술지원 답변: 수령했지만 절차 안내만 제공, 타임스탬프 의미 답변 아님.
- OpenAPI+ 야간 콜백 문의: REST 문의와 독립적으로 대기.

## 5. 다음 작업 순서
1. 런타임을 읽기 전용 현상 그대로 유지한다. Adapter/Consumer lifecycle, API, DB, config, port, OAuth, capture 실행은 하지 않는다.
2. comment 6569908975의 기존 BWU-19 체크리스트 원문을 찾아 완전한 조건을 확인한다. 못 찾으면 부재 사실만 기록한다.
3. 이 review를 최신 continuation에 연결하고, 오해를 부르는 continuation pointer만 문서 전용 PR에서 정리한다. 동결 계약은 수정하지 않는다.
4. 향후 BWU-19 승인 packet은 Consumer source SHA, run-scoped isolated DB, source capture ID 및 TR/market scope, explicit cursor lineage, receipt-age limit, endpoint allowlist, timeout/watchdog, response allowlist, no redirect/retry, stop/teardown, ka20001/ka10051 source_time=MISSING fail-closed 조건을 포함한다.
5. OpenAPI+ 야간 콜백 답변은 별도로 추적한다. 그 답변 전 FID/registration/session lifecycle은 변경하지 않는다.
6. 권위 있는 답변 또는 별도 승인된 새 증거가 확보된 뒤 해당 TR의 field/date/timezone/aggregation semantics만 재평가한다. 그 전까지 UNVERIFIED 유지.
7. BWU-20은 Consumer 전달/완전성과 모든 source-time/freshness gate 입증 후에만 재검토한다.

## 6. 안전 및 데이터 제한
- GitHub Actions 금지.
- Main 수정, PR merge/retarget, 배포, Issue 종료, 파괴적 cleanup, branch reset 금지.
- Provider/OAuth/API, Production capture, HTTP probe, DB 접근/변경, process/service lifecycle, port/PID/firewall/config 변경 금지.
- 모든 로컬 변경, untracked files, worktrees, DB, run dirs, logs, evidence 보존.
- `READ_ONLY=true`, `execution_enabled=false`, `orders_authorized=false`, `auto_promotion=false`; recurring capture default-off 유지.
- 키움 개인 고객 데이터 및 파생 시장 데이터는 개인 투자용으로 비공개 유지. Raw payload, SQLite DB, credentials, 재배포 가능한 시장 데이터는 GitHub에 올리지 않는다.
- 본 검토는 동결 규칙, schema, source mapping, freshness limit, runtime 동작을 변경하지 않는다.

## 7. 후속 증거 대조 — 2026-11-05

최신 Issue #22 댓글 및 V11의 기존 기록을 대조해 다음을 추가 확정했다.

### 7.1 BWU-17 SQLite 원본 증거(2026-11-02 RunRoot)
- 정확한 DB: `runtime_data/validation/issue22_bwu17_20261102/evidence/AI-KG-Issue22-FreshInput-Harness-20261102T010153Z-39b11464/raw.sqlite3`
- 6행: ka90005/ka20001/ka10051 각 2행.
- 여섯 행 모두 `source_time_raw=NULL`, `source_time=NULL`, `source_time_quality=MISSING`.
- DB SHA256 before/after: `D82696C2E11ADCC21B4E30F546CA325AF1BE7BED8A9808A98612C45D20531E41`; unchanged.
- 원본 근거: Issue #22 comments 6631856085, 6632118631.
- 이 결과는 2026-11-02의 해당 RunRoot에만 적용된다. 별도 BWU-18의 ka90005 제한적 PASS와 합치지 않는다. 그 BWU-18 결과는 별개의 exact capture에 한정한다.

### 7.2 REST↔HTS paired value observation
- 2026-11-04 네 건의 read-only REST request는 모두 return_code=0으로 별도 DB에 저장되었다.
- ka20001 KOSPI/KOSDAQ 및 ka10051 aggregate rows의 표시 값은 같은 날짜 HTS 0211/0797 관찰과 일치했다.
- 적용 범위는 해당 paired observation뿐이다. Source-Time semantics 또는 일반 Freshness가 입증된 것은 아니다.
- 원본 근거: Issue #22 comments 6633074528, 6633093342 및 `ISSUE22_REST_HTS_VALUE_RECONCILIATION_2026-11-04.md` on PR #71.

### 7.3 Consumer 관찰은 acceptance가 아님
- 기존 loopback 관찰: /health 및 /v1/capabilities HTTP 200, health=READY_NO_DATA.
- /v1/diagnostics/market-ingest와 KOSPI/KOSDAQ snapshot routes는 404; snapshot response body 없음.
- 이는 데이터 전달 acceptance PASS가 아니다. 실행 프로세스의 imported source revision도 입증되지 않았다.
- 원본 근거: Issue #22 comments 6632189985, 6633218612 및 PR #71 V11.

### 7.4 체크리스트 원본
BWU-19 체크리스트는 누락된 것이 아니라 과거 문서 브랜치에 보존된 원본이다.
- PR #65 / branch `docs/handoff-continuation-20261030`
- commit `1101dc8112ab32e865fe1c9f3733c3c239ba2924`
- blob `03f64ec8696a44301baa2d0602f6d6f3873fa466`
- Gate A–E, prerequisites, stop/teardown, result vocabulary, evidence packet 모두 원문에서 확인했다.
- 중복 체크리스트를 만들지 않는다.

### 7.5 운영 소유권과 게이트 분리
- Gateway는 shared runtime, adapter, common event/normalization, infrastructure boundary를 관리한다.
- Market Master는 자체 ingestion, persistence, analysis readiness와 dashboard semantics를 소유한다.
- Gateway HTTP/Consumer liveness PASS는 하위 Market Master의 decision readiness를 보증하지 않는다.
- source_time이 MISSING/UNVERIFIED이면 display/diagnostic 관찰은 가능하더라도 all-market freshness/decision-eligible 상태로 승격하지 않는다.

### 7.6 최신 hard gate
| Gate | Status |
|---|---|
| BWU-17 | PASS — bounded run only |
| BWU-18 | PASS_LIMITED — exact audit/run only |
| REST↔HTS | PASS — paired display values only |
| ka20001 Source-Time | UNVERIFIED |
| ka10051 Source-Time | UNVERIFIED |
| ALL_MARKETS_FRESH_INPUT_GATE | NOT_PROVEN; 300 sec unchanged |
| BWU-19 | PARTIAL / INCOMPLETE |
| BWU-20 | NOT READY |
| Production Recovery | NOT PROVEN |
| OpenAPI+ night callback inquiry | PENDING independently |

이 후속 대조 결과는 Issue #22 comment 6634717742에도 기록했다.

### 7.7 BWU-19 재개 사전조건 판정표

다음은 작업 재개 전에 충족 여부를 확인할 고정 gate다. 현재는 미충족 항목이 있으므로 runtime 실행은 NOT AUTHORIZED 상태다.

| 사전조건 | 필요한 증거 | 현재 상태 |
|---|---|---|
| 신규 BWU-17 one-shot capture | 새 시간창의 별도 승인, 정확히 6개 manifest/persisted capture, run-scoped DB | NOT AVAILABLE / 별도 승인 필요 |
| BWU-18 exact-run audit | 위 신규 RunRoot만 대상으로 manifest/cursor/source-time 검증, DB hash before/after | BLOCKED — 신규 capture 선행 |
| Consumer candidate pin | 정확한 source commit, base, clean isolated clone, allowed file list, test/config hash | NEEDS FINAL PIN |
| Isolated Consumer execution scope | 신규 DB path, loopback host, unused port, explicit cursor, max-age ≤300 sec, exact GET allowlist | NOT AUTHORIZED |
| Duration / teardown | fixed watchdog, ≤approved duration, process provenance, deterministic teardown, stop conditions | NOT AUTHORIZED |
| Poller isolation | `--disable-openapi-bridges`와 market poller 분리 동작 | SOURCE-REVIEWED ONLY; runtime untested |
| Source-time eligibility | ka20001/ka10051 source_time semantics and current decision gate | UNVERIFIED |
| Gateway/shared-runtime safety | no Adapter restart/relogin; read-only; execution/order disabled; capture default-off | POLICY FIXED; no runtime operation |
| Market Master readiness | consumer-owned ingest/persistence/readiness gate proof | OUTSIDE GATEWAY OWNERSHIP; separate consumer repository required |

**Stop immediately** if DB is absent/ambiguous, cursor lineage is uncertain, port is occupied, source SHA differs, watchdog/teardown is missing, non-loopback bind is selected, source-time is promoted from receipt time, or any shared Adapter/Consumer lifecycle operation would be required.

The historical 2026-11-02 DB must not be reused for new current-freshness acceptance. Repeating the old five-GET observation, four-call paired capture, or offline BWU-18 audit without changed source evidence is not a useful next step.

## 8. 실행 결과
- main 전체 tree 열람: 완료 (591 entries, not truncated)
- 핵심 지침/계약/코드/Ops 경로 정적 검토: 완료
- 코드 변경: 없음
- 런타임/API/DB/process action: 없음
- 테스트: 실행하지 않음 (GitHub-only review)
- Main: 변경 없음
- 본 문서는 운영 승인 또는 runtime 작업 권한을 부여하지 않는다.
