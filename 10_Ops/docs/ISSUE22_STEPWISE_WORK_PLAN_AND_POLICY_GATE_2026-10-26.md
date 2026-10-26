# Issue #22 — 단계별 작업 계획 및 정책 결정 게이트
기준일: 2026-10-26 KST
저장소: cje2142/AI-Kiwoom-Gateway
Issue: #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ
검토 소스 커밋: cc4d749c024caf7a659a876cbb8f28470c81b33b

## 목적과 현재 판정
테스트 보조 도구의 반복 오류를 줄이면서, 데이터 무결성/정규화와 최신성/운영 복구를 별도의 판정으로 유지한다. Issue는 OPEN, 운영 복구는 NOT_DECLARED_OPERATOR_REVIEW_REQUIRED다.

## 확인된 증거
- Consumer API-only 관찰: health/capabilities/market-ingest diagnostics는 200, KOSPI/KOSDAQ snapshots는 404. 진단상 이벤트 0, 스냅샷 없음, NO_MARKET_EVENTS_OBSERVED. 이는 그 실행의 상태이며 운영 전체의 단일 근본 원인 증명은 아니다.
- 단회 bounded capture의 여섯 조합(KOSPI/KOSDAQ × ka90005/ka20001/ka10051): 모두 저장, HTTP 200 및 return_code 0.
- SQLite quick_check 통과. 최신 그룹 감사에서 6행, 기대 조합 6개, SHA256/크기/JSON 오류 0.
- 원본 정규화 dry run은 해당 고정 소스와 캡처에 대해 6/6 성공, 기대 시장/이벤트 조합 누락 0, quality BLOCK 0을 기록했다. 캡처/보고서별 이벤트 개수는 서로 다른 실행이라 직접 비교하지 않는다.
- 최신 그룹 감사: 최대 received_at/capture_completed_at 경과 28091.84초, 300초 최신성 기준 미통과, 원본 source_time 누락/미확인 6개 행.
- raw_builder는 source_time을 임의로 채우지 않고 MISSING으로 보존한다. 요청 생성 시각이나 캡처/감사 시각으로 대체하지 않는다.
- 과거 events_rejected=198의 원인은 이벤트별 증거 부족으로 미확정이다.
- 600초 캡처 주기와 300초 최대 경과 기준은 연속 최신성 보장 관점에서 충돌한다. 어느 값도 임의로 수정하지 않는다.

## 단계별 작업 순서 / 완료 기준

### 0단계 — 기존 상태 고정 (완료, 2026-10-26)
- Issue/PR 기록, bounded-capture 산출물 및 최신 그룹 감사 결과 확인.
- 로컬 지정 경로는 D:\chatgpr\AI-Kiwoom-Gateway로 인계돼 있음. 현 PC의 실제 경로/branch/HEAD/dirty 상태는 다음 단일 로컬 확인 전까지 미확인.
- 기존 DB/log/output, canonical checkout, main 및 PR은 변경하지 않는다.
- 완료 증거: Issue comments #6406441619, #6406464328, #6406483939, #6411702729, #6411757180, #6411843325.

### 1단계 — 로컬 경로 및 증거 위치 확인 (다음)
단일 PowerShell 묶음으로 지정 저장소의 존재, branch/HEAD/status 요약, 필수 산출물 폴더의 존재/파일 목록, 최신 감사 출력 요약을 읽기 전용으로 확인한다.
- 금지: fetch/checkout/reset/clean, 파일 삭제/수정, 서비스 시작, provider/API 요청.
- dirty/untracked 수만 기록; 경로 수천 개의 이름을 출력하지 않는다.
- 완료 기준: 실제 지정 경로, checkout SHA/state, 캡처와 감사 보고서 존재 여부를 로그로 확인.

### 2단계 — 정책 결정(설계 전용, 이번 문서에서 미승인)
반드시 검토/승인할 결정:
1. source_time 누락 시 기본 처리: BLOCKED/UNVERIFIED 유지 여부 (기본값은 계속 fail-closed).
2. 300초 freshness를 지킬 수 있는 capture cadence 및 실제 의사결정 시점의 age 평가 방식.
3. 시장 운영시간/휴장일, 시계 오차, receive-time만 있는 데이터, 누락 수신 시각의 fail-closed 동작.
4. 입력 DB 경로와 파일 동일성 확인, durable start cursor/checkpoint, 재시작/중복 수신 의미.
5. 분당/시간당 endpoint 요청 및 OAuth 토큰 한도, HTTP 429/auth/storage lock/deadline 중단 규칙, 로그·보관·모니터링 책임자.
- 600초/300초 수치, request budget 및 공식 설정은 본 문서에서 변경하지 않는다.
- 완료 기준: 각 항목의 근거, 대안, 영향, 승인 상태가 명시된 별도 리뷰 가능 결정 기록. 승인 전 구현/운영 전환 금지.

### 3단계 — 설계 적합성 오프라인 검토 (2단계 승인 이후)
- 기존 고정 소스 SHA와 PR 후보들의 ancestry/scope를 읽기 전용으로 검증.
- 필요한 최소 변경만 선정; 기능 PR 추가 금지.
- 테스트 보조 스크립트는 Windows PowerShell 5.1에서 실제 ZIP 파일 배치/manifest 명칭/인코딩/exit code/unique output path를 end-to-end 검증한다.
- 완료 기준: 검토한 설계-코드-테스트 매핑표, 명시된 미검증 항목, 성공/실패 기준이 단일 문서에 있다.

### 4단계 — 별도 승인된 제한적 운영 검증 (현재 미승인 / 금지 상태)
- 새로운 명시적 승인과 사전에 정한 endpoint 수/시간/출력 경로/stop rules가 있어야 한다.
- 그전까지 Production API/OAuth 호출, Consumer/Poller lifecycle, 공식 설정 변경 금지.
- 완료 기준: 고정 소스 확인, 허용 범위 준수, 검증 시각이 기록된 신선한 증거, 품질/최신성/세션 게이트 통과, 복구 조건 전부 입증.
- OFFLINE PASS만으로 운영 복구를 선언하지 않는다.

### 5단계 — 최종 기록과 다음 단계 안내
각 단계 완료 시 Issue #22에 증거·판정·남은 장애·다음 단계·안전 경계를 기록한다. Issue는 acceptance criteria가 충족될 때까지 OPEN.
운영 복구는 정확한 실시간 증거가 승인된 기준을 모두 충족했을 때만 선언한다.

## 작업 방식 및 안전 규칙
- GitHub Actions 금지. main 수정/초기화, PR 병합 금지.
- 기존 SQLite DB, 과거 로그/출력 폴더 및 canonical checkout 변경/삭제 금지.
- 실행 기능을 가진 명령/스크립트와 진단만 하는 명령을 구분한다.
- 로컬 작업은 가능한 한 한 번의 PowerShell 묶음으로 제공한다. 실패 시 원본 결과를 보존하고 원인을 분류하며, 같은 원인 재시도 전에는 구체적 수정 근거가 있어야 한다.
- 정적/synthetic PASS와 사용자 PC 실제 실행, 실제 운영 결과를 서로 구분한다.
- 300초 freshness, source_time missing 상태, execution/orders disabled, recovery NOT_DECLARED를 승인 없는 변경 없이 유지한다.

## 현재 다음 작업
1. 지정 로컬 경로 및 증거 존재 여부를 비파괴적으로 확인 (1단계).
2. 이 결과를 Issue #22에 기록.
3. 다음은 코드 작업이 아니라 2단계 freshness/source_time/cadence 정책 결정 기록을 검토하는 단계.
