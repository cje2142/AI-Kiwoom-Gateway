# AI-Kiwoom-Gateway — Issue #22 실사용 정상화 작업안 및 실행 분리
검토 기준: 2026-10-20 KST

## 목표
KOSPI/KOSDAQ 스냅샷과 번들 API가 실제 사용 시 유효하고 최신 데이터를 지속 제공하도록 정상화한다. 검증 단계를 불필요하게 늘리지 않는다. 본 문서는 작업안을 기록하며, 운영 정상화 완료를 선언하지 않는다.

## GitHub 작업 — 완료
- 계획 문서를 main에 기록했다.
- PR #27은 squash merge 완료: a4ec8aa26018800acd0450ebe774b6f369e882dc.
- PR #27의 기존 로컬 Windows 검증 기록: 집중 테스트 57 passed, 전체 테스트 446 passed, SafeOffline 및 Adapter 구조 검사 PASS. GitHub Actions 미사용.
- PR #26 docs-only PR은 중복/구시점 문서로 미병합 종료.
- Issue #22는 현재 운영 증거 게이트를 통과하기 전까지 OPEN 유지.

## 확인된 실행 경로
- 현재 main의 `run_consumer_api.py`는 `--market-capture-db`, 양수 `--market-capture-max-age-sec`, 명시적 비음수 `--market-capture-start-after-sequence`가 제공될 때만 캡처 poller를 시작한다.
- `start_gateway.ps1`는 ops config의 `consumer.market_capture` 설정이 활성화된 경우에만 옵션을 전달한다.
- config 기본값은 `market_capture.enabled=false`, DB 경로 빈 값, max-age/cursor null이다.
- 기존 데이터 경로 또는 sequence cursor를 추측해서는 안 된다. Poller는 캡처 DB를 읽기 전용으로 열지만 첫 cursor는 명시 값이 필요하며 durable checkpoint가 없다.
- 기존 테스트는 이미 통과한 것으로 기록됐으므로 반복하지 않는다. GitHub Actions 금지.

## 현재 런타임 증거
- 2026-10-21 로컬 사전점검 기록: original checkout에서 Consumer PID 20780, port 18766; 실행 명령에 market-capture DB/max-age/cursor 인자가 없었다.
- 그 관측에서 health READY/read_only true/execution_enabled false, capabilities 200, KOSPI/KOSDAQ snapshot 404, 양 시장 quality event count 0, `/v1/diagnostics/market-ingest` 404였다. 관측 당시 실행 중인 코드/설정과 현재 main source 사이에 차이가 있는 상태다.
- 격리 worktree `D:\\chatgpr\\AI-Kiwoom-Gateway-issue22-main-verify-20261021-014325` branch `validation/issue22-main-verify-20261021-014325`, HEAD `a7f46f31b32f0980ead008942174011cc0d6bd74`는 사용자 최근 점검에서 clean이었다.
- 사용자가 승인한 bounded capture 진행을 위해 예상됐던 helper `AIKG_Issue22_ApprovedCapture.ps1`는 지정한 후보 3곳과 `D:\\chatgpr` 아래 검색에서 발견되지 않았다. 실행하지 않았다. PowerShell 붙여넣기에서 검색 중단 이후 후속 명령이 계속 입력됐으나 helper 호출은 null 경로로 실패했다. 최종 녹색 문구는 실행 성공을 뜻하지 않는다.
- 그 실패 시도에서 Production REST 호출, DB 생성, Consumer/Adapter 프로세스 제어, config 변경, main/PR 변경은 수행되지 않았다.

## 남은 작업 — 단계는 기존 3개 묶음 유지

### 묶음 1 — 읽기 전용 연결 사전점검
사전점검은 이미 실행했고 같은 health/API/test 검사를 반복하지 않는다. 최근 실행결과 기준으로 시장 snapshot/quality feed가 비어 있는 상태와 source/runtime mismatch가 관측됐다.

### 묶음 2 — source path/config proof
기존 main source와 문서화된 이전 V2 실행 근거만으로 최소 변경 경로를 고정한다. 별도 구현을 중복하지 않는다. 캡처 helper는 알려진 SHA-256 `7ad8a4d50019424ec473627513a86a85cf22116c12fe00e72cbe5554f69820b9`과 정확히 일치할 때만 실행 후보로 쓸 수 있다. helper가 없으면 새로운 스크립트를 자동 생성하거나 실행하지 않는다. DB 경로, freshness max-age, start-after sequence cursor가 근거로 확인되지 않으면 blocker 하나로 중단한다.

### 묶음 3 — 승인된 운영 전환/신선도 증명
명시된 운영 범위 안에서만, 유효한 bounded capture와 Consumer 전환을 단일 PowerShell 작업 묶음으로 처리한다. 성공 조건은 양 시장의 snapshot/bundle/quality payload, 필수 이벤트 lineage, 승인된 freshness 기준, 간격을 둔 반복 갱신이다. HTTP 200 또는 과거 PASS만으로 성공 선언하지 않는다. 필수값 또는 helper 검증 실패 시 추가 요청·재시작 없이 중단한다.

## 통과 게이트
- `/health` 정상, `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- KOSPI/KOSDAQ 각각 snapshot/bundle/quality에 유효 payload.
- 필수 이벤트 `PROGRAM_FLOW`, `MARKET_INDEX_BREADTH`, `MARKET_INVESTOR_FLOW`와 시장 키, generation/시간 정보 확인.
- 승인된 max-age 이내이며 시간 간격을 둔 재조회에서 계속 갱신.
- capabilities의 AVAILABLE이나 HTTP 200만으로 통과 선언하지 않음.

## 공통 보호 조건
- GitHub Actions 미사용.
- `production-capture-6calls-20261020.consumed` 및 다른 `*consumed*` 마커 접근/변경 금지.
- 기존 runtime SQLite 내용 읽기 금지.
- Adapter 재시작/재로그인/재구성, 주문·계좌·정정·취소 API, 주문 권한 활성화 금지.
- 원본 checkout과 dirty/untracked 파일 보존.
- main/PR merge 또는 source changes는 별도 지시 없이 하지 않는다. 이 업데이트는 계획 문서에만 국한된다.
- Issue #22 OPEN 유지.

## 현재 판정 / 다음 단일 로컬 액션
- 소스 경로/옵트인 poller의 설계 기록: 완료.
- 로컬 helper 찾기 및 SHA 검증: BLOCKED (검색 결과 0).
- 최신 운영 데이터 수집 및 Consumer 전환: 미실행, 정상화 미입증.
- 다음 로컬 실행은 helper의 존재를 정확히 제한된 기대 위치에서 찾고 SHA를 확인하는 짧은 묶음으로 한다. 발견되지 않으면 폴더 전체 재검색·helper 신규 작성·운영 호출을 하지 않고 차단을 기록한다.
