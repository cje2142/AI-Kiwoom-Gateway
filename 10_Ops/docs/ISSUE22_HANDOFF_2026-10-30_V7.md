# AI-Kiwoom-Gateway — Issue #22 단계별 진행 인계 V7

- 기준일: 2026-10-30 KST
- 저장소: cje2142/AI-Kiwoom-Gateway
- Issue #22: OPEN
- main HEAD: c96ac618646731ac2b006132d78612f9b7ae39ef
- 지정 로컬 경로: D:\\chatgpr\\AI-Kiwoom-Gateway
- Production recovery: NOT PROVEN

## 1. 진행 원칙

사용자 지시에 따라 Claude 검토 없이 진행한다. 필요성이 구체화된 경우에만 별도로 요청한다. 큰 작업 단위로 진행하고 로컬 검증은 단계별로 묶는다. canonical checkout은 수정하지 않는다.

## 2. Stage 4D — Snapshot Freshness Delivery Contract

**PARTIAL — 코드 후보와 Draft PR 작성 완료, 격리 로컬 검증 대기.**

PR #64: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/64

- Branch: fix/issue22-freshness-delivery-contract-20261030
- Exact HEAD: 8f28edbe50c90967b96509d30870c8da91bb0a00
- Base branch: fix/issue22-market-freshness-20261029
- Base SHA: 448a83c698b6a4da117aee67a7e5f867aaf7c2ee (PR #61 HEAD)
- 변경 파일 2개: consumer/app.py 및 test_issue22_freshness_delivery.py
- PR 상태: Draft / Open / Unmerged
- 테스트 실행 전. PASS 주장 없음.

### 구현 내용

1. 시장 Snapshot WebSocket은 큐의 과거 payload를 그대로 전송하지 않고 전송 시점 Runtime 상태를 다시 조회한다. 원천 시각이 300초를 초과하면 전송을 건너뛴다.
2. 시장 WebSocket의 최초 메시지와 큐 메시지에 freshness 상태, 사유, 경과 초, decision eligibility 메타데이터를 추가한다. UNVERIFIED는 표시 전용이며 decision_eligible=false다.
3. REST 시장 Snapshot의 기존 JSON 본문과 HTTP 상태는 유지하고 X-Market-Snapshot-Freshness, X-Market-Snapshot-Decision-Eligible, X-Market-Snapshot-Reason 헤더를 추가한다.
4. stale source_time + recent received_at, 최신 Runtime payload 재조회, non-market WebSocket 호환성, UNVERIFIED/FRESH 헤더 및 WebSocket 메타데이터 테스트를 추가했다.

### 다음 로컬 검증

PowerShell 실행 블록은 이 인계 메시지와 함께 제공한다. D:\\chatgpr 아래 새 격리 clone을 사용하며 canonical checkout에는 접근하지 않는다. 정확한 HEAD/base ancestry, 두 파일 변경 범위, git diff --check를 확인한 뒤 아래 5개 테스트 파일을 한 번에 실행한다.

- test_issue22_freshness_delivery.py
- test_market_freshness.py
- test_market_runtime.py
- test_market_rest_bridge.py
- test_market_snapshot_batch2.py

실행 결과와 로그를 보존한다. 테스트 실패 시 같은 실행 폴더에서 자동 수정 또는 재시도하지 않는다. 실제 결과가 돌아오기 전 Stage 4D 완료로 판정하지 않는다.

## 3. Stage 4E — Start/Restart 설정 일치

NOT STARTED. start_gateway.ps1와 restart_consumer.ps1의 선택적 Capture 인자 전달 차이를 별도 작업으로 검토한다. Capture 기본 비활성 상태를 유지하며 실제 활성화나 프로세스 재시작은 하지 않는다.

## 4. 남은 큰 작업 단계

| 단계 | 작업 | 상태 |
|---|---|---|
| 1~2 | GitHub 진단 및 로컬 환경 인벤토리 | 완료 |
| 3 | 제한된 loopback GET 5건 | 별도 승인 대기 |
| 4A~4B | API/Runtime/Poller/Source-time 검토 | 완료 |
| 4C | PR #61 신선도 설계 검토 | 부분 완료 |
| 4D | WebSocket/REST 전달 계약 | 부분 완료 — PR #64 검증 대기 |
| 4E | Start/Restart 설정 일치 | 미착수 |
| 5 | BWU-17 새 Capture 6건 | 차단 |
| 6 | BWU-18 원천 시각/Cursor 감사 | Stage 5 이후 |
| 7 | BWU-19 격리 Consumer 검증 | Stage 6 이후 및 별도 승인 |
| 8 | BWU-20 E2E 및 종료 판정 | 미준비 |

## 5. 안전 조건

- Claude 검토는 수행하지 않음.
- GitHub Actions 미사용.
- main 변경, PR 병합/retarget, Issue 종료 금지.
- PR #61/#64 Draft/Open/Unmerged 유지.
- Consumer/Adapter 시작·중지·재시작 금지.
- 별도 승인 없는 loopback HTTP, Provider/OAuth, Production Capture, DB 내용 접근 금지.
- Official Capture 비활성, READ_ONLY, execution_enabled=false, orders_authorized=false 유지.
- 300초 freshness 상한 유지. 240초 cadence 미승인.
- canonical checkout의 기존 변경·untracked·로그·DB·worktree 보존.

## 6. 현재 결론

Stage 4D는 Draft PR #64 코드 후보 작성까지 완료했다. 정확한 격리 로컬 검증은 아직 실행되지 않았다. Issue #22는 OPEN이며 Production recovery는 NOT PROVEN이다.