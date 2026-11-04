# AI-Kiwoom-Gateway — 저장소 정상화 사전 정독 및 누락 점검
- 검토일: 2026-11-05 (KST)
- 검토 저장소: cje2142/AI-Kiwoom-Gateway
- Main 기준: `8f06d39a14a193ab9265caaa127bddc88b7a1715`
- 검토 브랜치: `docs/repository-normalization-review-20261105`
- 성격: GitHub-only 정적 검토 및 후속 작업 정리
- 상태: FINDINGS RECORDED / MAIN UNCHANGED / NO RUNTIME AUTHORIZATION

## 1. 총괄 결론
v0.1 동결 계약과 공통 Gateway 소유권 경계는 유지한다. 현재 프로젝트의 미완료 핵심은 Gateway 전체가 일반적으로 고장났다는 뜻이 아니라, 과거 Consumer 관찰에서 시장 스냅샷이 비어 있었고, 두 REST TR의 원천시각 계약이 입증되지 않았으며, 별도 OpenAPI+ 야간 콜백 문제가 남아 있다는 뜻이다.

기존 검증 PASS를 무효화하거나 되풀이하지 않는다. 반대로 과거의 Market Snapshot READY 증거를 2026-11월 현재의 Consumer 전달·Freshness 증거로 확장해서도 안 된다.

## 2. 이번 검토 범위
GitHub의 main 전체 트리 591개 항목을 조회했으며 트리 응답은 잘리지 않았다. 다음 범주를 정독·대조했다.
- 프로젝트 지침, README, VERSION_STATUS, CHANGELOG
- 고정 Data Contract, Collector/Normalizer Contract, Data Quality Policy
- Shared Gateway Runtime Policy, Gateway Operating Model, Ops Runbook, Stable Operations Readiness
- Consumer API, market REST bridge, ka20001/ka10051 normalizer, Consumer runner
- API field registry, gateway example config, shared runtime config
- SafeOffline 검증 러너와 shared state/guard/controlled-action 스크립트
- Issue #22 본문 및 확인 가능한 근거 댓글, PR #66~#71 메타데이터와 PR #71 변경 파일

검토는 GitHub 소스 정적 확인으로 수행했다. 로컬 저장소, Actions, OAuth/Provider, HTTP, DB, 프로세스 또는 운영 환경에는 접근하지 않았다.

## 3. 확인된 정리·누락 사항

### N1 — README / VERSION_STATUS의 최신 상태 참조가 11월 Issue #22보다 오래됨
- main README의 최신 운영 체크포인트 및 새 채팅 인계 링크는 2026-10-09 문서를 가리킨다. REST 시세 검증이 아직 pending이라는 표현도 11월 4일 실제 네 건의 캡처 및 HTS 표시값 대조 결과보다 앞선 상태다.
- VERSION_STATUS는 2026-09-30을 기준으로 하며, 과거 Phase 7 Market Snapshot READY 기록을 설명한다. 이 문서는 11월 Consumer 관찰(READY_NO_DATA / market snapshot 404)과 두 TR의 원천시각 불확실성을 포함하지 않는다.
- 과거 문서의 날짜별 결과 자체는 유효한 역사 기록이므로 덮어쓰거나 삭제하면 안 된다.
- 조치: 추후 별도 문서 전용 PR에서 README에 "historical baseline"과 "latest continuation"을 구분하는 V11/Issue #22 링크만 추가하고, VERSION_STATUS에는 과거 기준일과 최신 미해결 게이트를 분리해 안내한다. 이번 브랜치에서는 Main 문서를 수정하지 않는다.

### N2 — Consumer 수신시각(age) 필터와 Provider 원천시각(Freshness)은 다름
main 코드에서 확인한 사실:
- `SQLiteMarketCapturePoller._freshness_gate()`는 `received_at`으로 나이를 계산한다.
- diagnostics는 `freshness_basis=RECEIVED_AT_AGE_ONLY`라고 명시한다.
- ingestor diagnostics의 source verification은 `PENDING_DIRECT_RUNTIME`이다.
- ka20001/ka10051 normalizer는 각각 `source_time=None`, `source_time_quality=MISSING`을 유지하고 `received_at`, `normalized_at`을 별도로 보존한다.
- market bridge는 해당 이벤트의 품질 평가기를 호출할 때 `SPEC_VERIFIED`를 전달한다. 이는 해당 평가 경로의 스펙 검증 수준이지 원천시각 또는 현재 데이터 신선도 증거가 아니다.
판정:
- 수신 후 경과시간 제한은 Gateway가 방금 수신했는지는 제한하지만, 공급자 내부의 데이터 관측·집계 시점이 최신인지는 입증하지 않는다.
- 현재 all-market Fresh Input Gate가 NOT_PROVEN으로 fail-closed 되어 있으므로, 위 구현만으로 동결 계약 위반이라고 단정하지 않는다.
- 다만 BWU-19 수락 전, Consumer 및 하위 Master readiness에서 `received_at`만으로 ka20001/ka10051을 300초 신선 데이터 또는 의사결정 가능 데이터로 승격하지 않는지 확인해야 한다.
- 이 검토만으로 코드/스키마/정책을 변경하지 않는다.

### N3 — Consumer poller cursor는 명시적이지만 durable restart checkpoint가 아님
- poller는 명시적인 0 이상 `start_after_sequence`를 요구한다.
- 코드 주석과 diagnostics는 자동 과거 backfill이나 durable checkpoint가 없다고 명시한다.
- stale/poison row 이후 cursor 진행 규칙도 존재한다.
- 따라서 새 BWU-19 수락 전에 cursor 값이 어떤 capture/run/DB identity에 속하는지, 선택 기준과 sequence 범위가 무엇인지 증명해야 한다. 프로세스 재시작 후 같은 구간이 중복/누락되지 않는다는 가정을 하면 안 된다.
- durable cursor 기능을 이번에 추가하는 것은 승인된 범위가 아니다.

### N4 — Health / diagnostics / snapshot 응답의 의미를 구분해야 함
- `/health`는 ConsumerRuntime에 어떤 데이터든 있으면 READY, 없으면 READY_NO_DATA이다. 시장 스냅샷 준비 여부만을 표시하지 않는다.
- 시장 snapshot은 메모리 runtime에 결과가 없으면 404가 된다.
- main의 `/v1/diagnostics/market-ingest`는 poller/ingestor가 설정되지 않았을 때 HTTP 200 본문에 `status=DISABLED`, `reason=market_capture_db_not_configured`를 반환한다.
- 과거 관찰의 diagnostics 404는 당시 실행 중인 프로세스와 현재 main의 source/config identity가 확인되지 않아, 현재 main 동작의 결정적 증거로 사용하면 안 된다. 과거 HTTP 404 관찰은 역사적 결과로 유지하되 root cause를 확정하지 않는다.
- capabilities 200 또는 health 200은 시장 데이터 전달·완전성·Freshness를 입증하지 않는다.

### N5 — 공통 운영 정책의 소유권 용어를 해석할 때 주의
- 공통 정책 2절의 "Consumer process: owned by AI-Kiwoom-Gateway"는 공유 Gateway 제공 Consumer API 서비스의 생명주기 소유를 뜻한다.
- 16절 및 Gateway Operating Model은 하위 Trading/Market Master의 consumer-side adapter, runner, persistence, analysis process는 각 하위 프로젝트 소유임을 명확히 한다.
- 이미 문서가 후속 설명을 포함하므로 별도 정책 변경은 필요하지 않다. 운영 시 16절의 경계 및 Gateway Operating Model을 함께 적용한다.

### N6 — BWU-19 체크리스트 참조 경로가 확인되지 않음
- 기존 handoff/evidence는 `10_Ops/docs/ISSUE22_BWU19_ISOLATED_CONSUMER_ACCEPTANCE_CHECKLIST_2026-10-30.md`를 참조한다.
- 해당 경로는 현재 main 및 확인한 V11 branch 트리에서 조회되지 않았다.
- Issue #22 comment 6569908975가 설계 기록으로 지목되어 있지만, 이 리뷰에서 원문 전체를 가져와 경로·내용을 재확인하지 못했다.
- 조치: 실제 원본이 댓글/PR review artifact인지 확인한 뒤 정확한 위치와 최신 내용을 인계 문서에 연결한다. 찾지 못하면 "tracked checklist missing / source record to retrieve"로 남긴다. 추측해서 같은 체크리스트를 다시 만들지 않는다.

### N7 — Issue #22의 댓글 999개 제한으로 최신 회신 부재를 단정할 수 없음
- Issue API 응답은 999개로 제한되며, 반환 결과만으로 가장 최근 댓글 페이지가 빠짐없이 포함됐다고 증명할 수 없었다.
- 알려진 comment ID 직접 조회로 REST support reply 6622822690은 확인했다. 답변은 HTS/TR 매핑과 비교라는 절차 안내일 뿐, ka20001/ka10051 source-time semantics를 정의하지 않는다.
- REST와 별개인 OpenAPI+ 야간 콜백 문의는 독립 항목이다.
- 조치: 최신 회신 판단은 Issue 목록 길이에 의존하지 말고, 알려진 공식 문의 증거/신규 사용자 제공 원문/PR 최신 본문을 직접 대조한다. 댓글 목록 제한을 넘는다고 최신 답변이 없다고 단정하지 않는다.

### N8 — PR #66~#68은 stacked branch 의존관계
확인된 base 구조:
- PR #66 base: freshness-delivery branch
- PR #67 base: manifest-numeric-return-code branch
- PR #68 base: PR #67 작업 branch
- PR #69/#70: main base의 이전 인계 백업
- PR #71: main base의 최신 V11 continuation/evidence
이 구조에서 #66~#68은 독립적인 main 기반 PR이 아니다. PR을 개별 병합하거나 retarget하면 선행 변경이 빠지거나 중복될 수 있다.
조치: 기존 exact-head test evidence를 보존하고, 현재 프로젝트 금지사항대로 merge/retarget하지 않는다.

### N9 — README / CHANGELOG / VERSION_STATUS의 문서 역할
- CHANGELOG는 9월의 Ops 및 계약 작업 이력을 보존하는 역사 기록으로 취급한다. Issue #22의 매일 진행을 CHANGELOG에 반복 기록할 필요는 없다.
- VERSION_STATUS는 v0.1 동결 상태의 기준일을 명확히 보여 주고, 최신 continuation 상태는 별도 handoff 문서에서 관리하는 것이 중복과 충돌을 줄인다.
- 따라서 즉각적인 정리 작업은 V11 continuation에 이 review를 연결하는 정도로 제한한다. README/Main의 현재 포인터 교체는 별도 PR 범위다.

## 4. 올바른 상태 표현
- BWU-17: 특정 승인된 capture/persistence run에 한정한 PASS. 현재 Freshness가 아니다.
- BWU-18: exact offline audit에 대한 PASS_LIMITED. ka90005 결과는 해당 capture에 한정된다.
- 2026-11-04 REST↔HTS: 표시값 대조 PASS (그 날짜·그 paired observation만).
- Consumer 과거 관찰: health/capabilities 도달성 200, READY_NO_DATA; market snapshot routes 404. 성공한 데이터 전달 수락이 아니다.
- BWU-19: PARTIAL / INCOMPLETE. 진단 관찰과 성공한 수락 런을 구분한다. 새로운 정식 runtime acceptance는 NOT RUN / BLOCKED (신규 capture/BWU-18/별도 범위 승인 전).
- ka20001 / ka10051 Source-Time: UNVERIFIED.
- ALL_MARKETS_FRESH_INPUT_GATE: NOT_PROVEN, 300초 기준 변경 금지.
- BWU-20: NOT READY.
- Production Recovery: NOT PROVEN.
- REST 기술지원 답변: 수령했으나 절차 안내만 제공. 타임스탬프 의미 답변 아님.
- OpenAPI+ 야간 callback 문의: REST 문의와 독립적으로 대기.

## 5. 공식 답변과 무관하게 수행 가능한 최소 작업 순서
1. 현재 Gateway/Adapter/Consumer의 운영 상태는 그대로 두고, 정적 GitHub 검토·문서 정리만 수행한다.
2. comment 6569908975에서 기존 BWU-19 체크리스트 원문을 정확히 찾고, 해당 문서 경로 참조가 왜 해결되지 않았는지 확인한다.
3. V11 handoff에서 N1~N9의 중요도와 참조 문서를 간단히 연결한다. 동결 계약/실행 제한은 수정하지 않는다.
4. 추후 BWU-19 승인 패킷에는 최소한 Consumer source SHA, 별도 run-scoped Raw DB identity, 정확한 capture IDs 및 TR/market scope, explicit cursor lineage, receipt age bound, endpoint allowlist, no redirect/retry, timeout/watchdog, allowlisted diagnostics, stop/teardown 조건을 요구한다.
5. ka20001/ka10051은 source_time=MISSING/UNVERIFIED 상태를 별도 조건으로 고정한다. Consumer data delivery PASS가 all-market 300초 Freshness PASS로 승격되지 않도록 한다.
6. OpenAPI+ 야간 콜백 답변은 별도 관리한다. 이 답변 전에는 FID/registration/session lifecycle을 변경하지 않는다.
7. Source-Time을 확정할 새 증거가 생긴 후에만 해당 필드·TR 계약과 DQ mapping에 대한 별도 검토를 수행한다.
8. BWU-20은 Consumer delivery/completeness와 모든 source-time/Freshness gate가 입증된 이후 재검토한다.

## 6. 보안·운영 경계
- GitHub Actions 사용 금지.
- Main 수정, PR 병합/Retarget, 배포, Issue 종료, 파괴적 정리, 브랜치 reset 금지.
- Provider/OAuth/API 호출, Production capture, HTTP probe, DB 접근·변경, 프로세스/서비스 생명주기, 포트/PID/firewall/config 변경 금지.
- 기존 로컬 변경, 미추적 파일, worktree, DB, run directory, log, evidence 보존.
- `READ_ONLY=true`, `execution_enabled=false`, `orders_authorized=false`, `auto_promotion=false`; 공식 recurring capture default-off 유지.
- 키움 개인 고객의 데이터/파생 시장 데이터는 개인 투자 목적 범위로 비공개 유지. 실제 raw payload, SQLite DB, credential, 재배포 가능한 시장 데이터는 GitHub에 업로드하지 않는다.

## 7. 실제 실행 결과
- 전체 트리 열람: 완료 (591 entries, not truncated)
- 핵심 코드/계약/운영 스크립트 정적 검토: 완료
- 코드 변경: 없음
- 런타임/API/DB/프로세스 작업: 없음
- 테스트: 실행하지 않음 (GitHub-only 정적 리뷰)
- Main: 변경 없음
- 본 문서는 검토 결과만 기록하며 운영 승인이나 런타임 작업 권한을 부여하지 않는다.
