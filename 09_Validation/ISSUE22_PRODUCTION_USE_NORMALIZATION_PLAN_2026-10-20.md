# AI-Kiwoom-Gateway — Issue #22 실사용 정상화 작업안 및 실행 분리
검토 기준: 2026-10-20 KST

## 목표
KOSPI/KOSDAQ 스냅샷과 번들 API가 실제 사용 시 유효하고 최신 데이터를 지속 제공하도록 정상화한다. 검증 단계를 불필요하게 늘리지 않는다. 본 문서는 작업안을 기록할 뿐이며, 운영 정상화 완료를 선언하지 않는다.

## GitHub에서 완료 가능한 작업
1. PR #27의 실제 로컬 검증 결과를 최신 증거로 기록: PR head `7f50be8e227a7748f181f5b78d5bcaf9249900d8`; 집중 테스트 57 passed; 전체 Python suite 446 passed; `git diff --check`, SafeOffline, Adapter structural self-test PASS; GitHub Actions 미사용.
2. PR #27 설명의 낡은 “로컬 검증 미완료” 문구를 최신 결과로 정정하되, 운영 검증 미완료 상태를 분명히 한다.
3. 이 작업안과 운영 증거 게이트를 이슈/PR에 기록한다.
4. PR #27을 병합하거나 Draft를 해제하는 작업은 별도의 운영상 승인이 필요한 행동으로 간주하고, 이 기록 작업만으로 수행하지 않는다.
5. PR #26은 문서 편집 PR이다. 실사용 정상화의 필수 의존성으로 강제하지 않는다.

## 로컬에서만 가능한 작업 — 단일 묶음
1. PR #27 병합 및 최종 main HEAD를 확인한 별도 깨끗한 checkout에서 설정/launcher 기본값과 안전조건을 점검한다. 더러운 운영 checkout, 다른 작업용 checkout은 수정하지 않는다.
2. Consumer의 현재 PID, 실행 경로, 포트 소유 프로세스, health 및 설정 상태를 읽기 전용 사전 점검한다. 이미 필요한 설정을 안전하게 바꿀 수 없는 상태면 중단하고 그 사유를 기록한다.
3. 승인받은 기존 DB 경로, freshness max-age, 명시적 sequence cursor가 검증된 경우에만 bounded capture producer/Consumer 전환을 수행한다. 경로·cursor를 추측하지 않는다. 보호 파일 `production-capture-6calls-20261020.consumed`는 절대로 접근하지 않는다.
4. Adapter 재시작/재로그인/재구성, 주문·계좌·정정·취소 API, 주문 활성화는 금지한다. REST capture는 요청 수/시간 상한을 사전 고정하고, 무한 polling/무제한 캡처로 바꾸지 않는다.
5. 같은 작업 묶음에서 health, snapshot, bundle, quality, data timestamp/freshness, required events (`PROGRAM_FLOW`, `MARKET_INDEX_BREADTH`, `MARKET_INVESTOR_FLOW`) 및 두 번의 시점 차이가 있는 재조회 결과를 수집하고 비밀값을 제거한 단일 보고서를 작성한다.
6. 장중 최신성 판단은 정규장 중 수행한다. 장 마감 이후의 HTTP 200만으로 장중 지속 공급을 입증했다고 보지 않는다.

## 통과 게이트
- `/health` 정상이고 `read_only=true`, `execution_enabled=false`, `orders_authorized=false` 유지.
- KOSPI와 KOSDAQ 각각 snapshot/bundle/quality API가 유효한 payload 제공.
- 필수 이벤트가 양 시장에 도달하며 데이터 시간/세대 정보와 일관됨.
- freshness가 승인된 max-age 이하이고 새 행/이벤트 수신이 재조회 사이에 확인됨.
- 재조회에서도 정상 상태 유지. 단순 capabilities=AVAILABLE 또는 HTTP 200만으론 통과가 아니다.

## 승인 및 중단 정책
본 문서나 GitHub 기록 요청은 운영 명령 승인으로 간주하지 않는다. 실제 Consumer 재시작/설정 반영 및 Production REST 캡처는 명시적이고 제한된 운영 승인 후에만 한다. 승인된 파라미터/기존 안전 경로를 확인하지 못하면 자동으로 중단하고, 추정값으로 대체하지 않는다. 실패 시 추가 재시작, 범위 확장, 다른 DB 선택 없이 증거만 보고한다.

## 현재 판정
- PR #27 로컬 검증: PASS (57 focused, 446 full, SafeOffline, diff check, Adapter structural self-test).
- GitHub 기록/설계 작업: 가능.
- 현재 지속적인 live delivery/freshness: 미입증.
- Issue #22: OPEN 유지.
- GitHub Actions 사용 금지.