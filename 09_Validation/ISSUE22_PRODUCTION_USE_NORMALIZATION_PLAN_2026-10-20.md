# AI-Kiwoom-Gateway — Issue #22 실사용 정상화 작업안 및 실행 분리
검토 기준: 2026-10-20 KST

## 목표
KOSPI/KOSDAQ 스냅샷과 번들 API가 실제 사용 시 유효하고 최신 데이터를 지속 제공하도록 정상화한다. 검증 단계를 불필요하게 늘리지 않는다. 본 문서는 작업안을 기록하며, 운영 정상화 완료를 선언하지 않는다.

## GitHub 작업 — 완료
- 계획 문서를 `main`에 기록하고 최신 실행 상태를 반영했다.
- PR #27 로컬 Windows 검증 결과: head `7f50be8e227a7748f181f5b78d5bcaf9249900d8`, 집중 테스트 57 passed, 전체 테스트 446 passed, `git diff --check`, SafeOffline, Adapter structural self-test PASS. Starlette/httpx deprecation warning 1건. GitHub Actions 미사용.
- PR #27을 Ready for review로 전환하고 squash merge 완료: `a4ec8aa26018800acd0450ebe774b6f369e882dc`.
- `main` HEAD 확인: `a4ec8aa26018800acd0450ebe774b6f369e882dc`.
- PR #26 docs-only PR은 오래된 main/테스트 시점의 중복 문서 변경으로 판단해 superseded 사유를 기록하고 미병합 종료했다. 기록: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/26
- Issue #22는 운영 증거 게이트가 통과되기 전까지 OPEN 유지.

## 남은 단일 로컬 작업 묶음
별도 깨끗한 checkout에서 아래를 한 번의 통합 스크립트/PowerShell 실행으로 처리한다. 운영 checkout 또는 다른 작업용 checkout은 수정하지 않는다.
1. 최신 `main` HEAD가 `a4ec8aa26018800acd0450ebe774b6f369e882dc`인지 확인하고 `consumer.market_capture.enabled=false` 기본값 및 안전 플래그를 검증한다.
2. Consumer PID, 실행 경로/명령, 포트 점유, `/health`, capabilities, KOSPI/KOSDAQ snapshot/bundle/quality API를 읽기 전용으로 점검하고 민감한 값을 제거한 결과 보고서를 만든다.
3. 기존 운영 승인으로 확인된 캡처 DB 경로, freshness max-age, 명시적 sequence cursor, bounded capture 요청 수/시간 상한이 모두 확인될 때만 해당 값을 사용한다. 하나라도 확인 불가이면 서비스 변경과 Production REST 캡처를 실행하지 않고 사유를 보고한다.
4. 실제 Consumer 설정 반영/재시작 및 Production REST 캡처는 명시적이고 구체적인 운영 승인 후에만 실행한다. GitHub 커밋/PR 병합 또는 문서 기록은 해당 승인이 아니다.
5. 승인받은 실행을 하게 되면 같은 작업에서 Consumer 전환, 제한된 캡처, health/snapshot/bundle/quality/required-event/freshness 검사, 시간 간격 재조회, 단일 보고서 생성을 묶는다. 실패 시 재시작 반복이나 범위 확장은 하지 않는다.

## 통과 게이트
- `/health` 정상, `read_only=true`, `execution_enabled=false`, `orders_authorized=false` 유지.
- KOSPI 및 KOSDAQ snapshot/bundle/quality 각각 유효 응답 및 유효 payload.
- 양 시장의 필수 이벤트 `PROGRAM_FLOW`, `MARKET_INDEX_BREADTH`, `MARKET_INVESTOR_FLOW`가 데이터 생성 시각/세대 정보와 일관되게 전달됨.
- freshness가 승인된 max-age 이하이고, 시간 간격을 둔 두 차례 이상 확인에서 데이터가 계속 갱신됨.
- capabilities의 `AVAILABLE`나 HTTP 200만으로 통과 선언하지 않음.

## 금지/보호 조건
- GitHub Actions 미사용.
- 보호 파일 `production-capture-6calls-20261020.consumed`에 접근하지 않는다.
- 승인되지 않은 runtime SQLite 데이터 읽기 금지.
- Adapter 재시작/재로그인/재구성, 주문·계좌·정정·취소 API, 주문 권한 활성화 금지.
- DB 경로, cursor, freshness 임계값을 추측하지 않는다.
- 유지할 설정: `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- 정규장 이후의 HTTP 200만으로 장중 최신성 또는 지속 공급을 입증했다고 하지 않는다.

## 현재 판정
- PR #27 코드/로컬 테스트: 완료/통과, `main`에 병합됨.
- GitHub 계획/기록 및 중복 PR 정리: 완료.
- 실시간 데이터의 지속 공급과 최신성: 현재 runtime으로 아직 입증되지 않음.
- 다음 작업: 위 기준의 단일 로컬 검증 묶음. 운영 전환/Production REST 캡처는 명시적이고 제한된 승인 이후에만 진행.
- Issue #22: OPEN.

## 권장 실행 순서 — 2026-10-20 KST 추가 기록

작업은 다음 3개의 묶음으로 고정하며, 새로운 하위 단계는 검증 결과가 실제로 범위 변경을 요구할 때만 추가한다.

### 묶음 1 — 읽기 전용 연결 사전점검 (다음 실행)
- 목적: 최신 main/설정 기본값, 실행 중인 Consumer 및 Adapter, 포트/health/capabilities/API 응답을 읽기 전용으로 한 번에 점검한다.
- 로컬 실행: 단일 PowerShell 블록으로 실행하고 단일 보고서를 만든다. 별도 깨끗한 checkout/폴더만 사용하고 기존 운영 checkout과 다른 작업용 checkout은 건드리지 않는다.
- 금지: Consumer/Adapter 재시작·재구성, production REST 캡처, runtime SQLite 조회, 보호된 consumed 파일 접근, 주문 관련 API 호출.
- 산출물: 확인된 HEAD, safety flags, 프로세스/포트/health/API 응답 요약, 미확인 항목 및 차단 사유.
- 판정: 정상 연결 여부와 관계없이 이 단계만으로 Issue #22를 닫거나 데이터 최신성을 선언하지 않는다.

### 묶음 2 — 소스 경로 분리 판정
- KOSPI/KOSDAQ 현물 스냅샷(REST 캡처 경로)과 KOSPI 야간선물/미국선물 경로를 분리해서 확인한다.
- 기존 소스 코드와 설정에 명시된 endpoint/bridge만 점검하고 경로를 추측하지 않는다.
- 야간선물/미국선물 연결 성공은 현물 스냅샷 Issue #22의 성공 증거로 대체하지 않는다.
- 이 묶음은 묶음 1의 보고서와 기존 저장소 코드/설정만으로 판정 가능한 부분을 우선 처리한다. 추가 운영 접근이 필요하면 접근 범위와 영향을 먼저 기록한다.

### 묶음 3 — 운영 연결 반영 및 반복 신선도 증명 (별도 명시 승인 후)
- 실행 전에 운영자가 승인한 기존 DB 경로, freshness max-age, 명시적 sequence cursor, 캡처 횟수/시간 상한을 확인한다. 값이 없거나 불명확하면 추측하지 않고 중단한다.
- 별도의 구체적 승인 없이 Consumer 설정 변경/재시작 또는 Production REST 캡처를 실행하지 않는다. 승인 범위는 대상 프로세스, 대상 endpoint/시장, 횟수/기간, 허용 변경을 명시한다.
- 허용된 범위 내에서 설정 반영, health/snapshot/bundle/quality/필수 이벤트 검사, 간격을 둔 반복 조회를 같은 실행 묶음으로 수행하고 단일 보고서를 남긴다.
- 어떤 오류가 나도 재시작 반복, 권한 활성화, 범위 확대는 하지 않는다.

### 공통 안전 게이트
- `read_only=true`, `execution_enabled=false`, `orders_authorized=false` 불변.
- GitHub Actions 미사용.
- `production-capture-6calls-20261020.consumed` 파일은 절대 접근/변경하지 않는다.
- 승인 없는 runtime SQLite 조회, 주문/계좌/정정/취소 API, Adapter 재시작·재로그인·재구성 금지.
- Issue #22는 KOSPI/KOSDAQ payload의 유효성, 필수 이벤트, 승인 freshness 한도, 간격을 둔 반복 갱신이 증거로 확인될 때까지 OPEN 유지.

### 지금 실행할 작업
현재 첫 실행은 **묶음 1: 읽기 전용 연결 사전점검**이다. 운영 연결 변경은 하지 않으며, 로컬 작업은 사용자에게 단일 PowerShell 실행 블록으로 제공한다.

