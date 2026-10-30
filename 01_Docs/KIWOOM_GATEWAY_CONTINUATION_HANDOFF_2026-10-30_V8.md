# AI-Kiwoom-Gateway — Project Continuation Handoff V8

- 기준일: 2026-10-30 (KST)
- 저장소: cje2142/AI-Kiwoom-Gateway
- 현재 main HEAD: c96ac618646731ac2b006132d78612f9b7ae39ef
- 프로젝트 지정 로컬 경로: D:\chatgpr\AI-Kiwoom-Gateway
- 핵심 미해결 이슈: [Issue #22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
- 전체 상태: PARTIAL — 기반 Gateway 기능은 구축되었으나 Issue #22의 실시간 시장 데이터 전달/신선도 및 Production 복구는 미입증

## 1. 새 채팅에서 가장 먼저 적용할 규칙

작업 시작 전 다음 문서를 다시 확인한다.

1. [PROJECT_OPERATING_GUIDE.md](../PROJECT_OPERATING_GUIDE.md) — 개인 프로젝트 공통 운용지침
2. [README.md](../README.md) — 프로젝트 구조와 현재 기준 상태
3. [GATEWAY_OPERATING_MODEL.md](../10_Ops/architecture/GATEWAY_OPERATING_MODEL.md) — 프로젝트 소유권/기능 경계
4. [SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md](SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md) — 공유 Adapter/Consumer 세션과 Lifecycle 규칙
5. 본 문서와 [Issue #22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)의 최신 기록

운영 원칙:
- GitHub Actions를 추가하거나 실행하지 않는다.
- 사용자의 별도 승인 없이 main 수정, PR 병합/retarget, Issue 종료, 배포, 운영 설정 활성화, 비가역적 삭제를 하지 않는다.
- 실제 주문 경로는 비활성/미승인 상태를 유지한다: READ_ONLY, execution_enabled=false, orders_authorized=false.
- Claude 별도 검토 없이 진행하라는 최신 사용자 지시를 따른다. 이를 이유로 필요한 코드 검토나 검증을 생략하지는 않는다.
- 일반적인 분석·설계·문서화·격리 브랜치 작업은 반복 승인 요청 없이 수행한다. 운영 HTTP, Provider/OAuth, Production Capture, DB 내용 접근, 공유 프로세스 Lifecycle 변경은 해당 단계의 승인과 사전조건을 별도로 확인한다.
- 로컬 검증은 지정 canonical checkout에서 직접 수행하지 않는다. 새 격리 clone에서 exact SHA를 고정하고 단계별 로컬 실행을 하나의 PowerShell 블록으로 묶는다.
- 기존 canonical checkout의 변경 파일, untracked 파일, logs, DB, worktree, run directory를 삭제·초기화·정리하지 않는다.
- 실행하지 않은 검증을 PASS로 기록하지 않는다. 설계/코드후보/테스트/로컬 실행/운영 적용을 서로 구분한다.

## 2. 프로젝트 목적과 소유권

AI-Kiwoom-Gateway는 AI-Futures-Trading-Master 및 AI-Trading-Market-Master가 공유하는 Kiwoom 연결·세션 관찰·OpenAPI+ Adapter Lifecycle·localhost transport/API·이벤트 수신/버퍼·공통 계약/정규화·인프라 진단·통제된 복구를 소유한다.

Gateway가 소유하지 않는 항목:
- Futures 전략/리스크/리서치 및 Futures 일일 자동화/Task Scheduler/일일 산출물: AI-Futures-Trading-Master 소유
- 국내 주식시장 분석, 섹터/종목 feature, 시장 readiness 및 dashboard: AI-Trading-Market-Master 소유
- 각 Consumer의 도메인별 symbol/event 선택, 분석 저장소, freshness/quality/readiness 판단: 해당 Consumer 프로젝트 소유

Gateway의 READY 상태가 Consumer 데이터 정상 또는 투자 판단 가능 상태를 의미하지 않는다. 연결 상태, raw callback, parsed event, fresh/complete snapshot, decision readiness는 별개의 단계다.

## 3. 안정 기반 아키텍처와 고정 계약

README에 기록된 기존 구현 기반:
- REST collector / capture: read-only 수집 경로와 검증 도구
- OpenAPI+ Windows Adapter: STA entrypoint, 실시간 이벤트 수신 및 로컬 transport
- Realtime 0B/0D 및 Futures orderbook/trade adapter
- Snapshot / Feature Engine, Consumer API, Market Snapshot / Sector Snapshot
- Paper/Shadow runtime과 실제 downstream adapter 연동 검증
- Phase 7 Direct Runtime preflight 및 SafeOffline 검사

README의 기준 체크포인트에는 REST collector의 일부 endpoint Production DIRECT_RUNTIME 승격, realtime 0B/0D 검증, OpenAPI+ futures capture/normalizer, KOSPI/KOSDAQ market snapshot replay, representative sector path 및 Consumer batch 검증이 기록되어 있다. README의 역사적 승격 기록을 현재 Issue #22의 종단간 운영 승인으로 확대 해석하지 않는다. Issue #22의 최신 실시간 증거가 별도로 통과해야 한다.

고정 계약:
- Read-only v0.1 data contract는 2026-09-28 기준 FROZEN.
- Auto-promotion은 비활성. RESEARCH 기능은 RESEARCH로 유지하며 자동 승격하지 않는다.
- Feature/quality/schema/threshold/field registry 및 계약을 암묵적으로 바꾸지 않는다.
- 주문·계좌·정정·취소 경로는 본 프로젝트 범위 밖이며 실행은 비활성/미승인.

## 4. 공유 Gateway Runtime 운용 규칙

Adapter가 READY, Connected=true, ServerType=PRODUCTION, RealtimeRegistered=true, ExecutionEnabled=false이면 기존 세션을 재사용한다. 단순한 데이터 요청이나 Consumer 404만으로 Adapter 재시작/재로그인을 하지 않는다.

장애 시 낮은 계층부터 진단한다:
1. downstream Consumer/bundle
2. Consumer
3. Adapter
4. OpenAPI+ session/login

Consumer 또는 downstream endpoint만 실패하면 우선 해당 계층만 진단·복구한다. Adapter/OpenAPI+ 재시작은 Adapter 자체 장애 또는 승인된 코드 변경/연구 사유가 있을 때만 controlled Gateway Ops 경로로 수행한다. 수동 로그인 정책, localhost-only, 중복 방지, 보호된 intraday checkpoint(10:00, 11:00, 13:00, 14:00, 15:00, 15:30 KST ±10분)를 유지한다.

## 5. Issue #22 — 현재 문제와 확정 증거

목표: Consumer의 KOSPI/KOSDAQ market snapshot 404 문제를 실제 수집 → 정규화 → 품질 게이트 → Consumer ingest → snapshot 전달 경로로 검증하고, source-time freshness 및 decision eligibility를 확인한다.

### 5.1 원인 진단과 구현 경계

기존 소스 검토에서 확인한 canonical event mapping:
- ka90005 → PROGRAM_FLOW
- ka20001 → MARKET_INDEX_BREADTH
- ka10051 → MARKET_INVESTOR_FLOW

확인된 연결 공백:
- REST request builder/collector 및 raw capture가 있다는 사실만으로 canonical Consumer event가 생성/전달되는 것은 아니다.
- 기존 ConsumerRuntime은 위 3개 event type을 받으면 일부 데이터만으로 PARTIAL snapshot을 만들 수 있고, 세 구성요소가 있어야 COMPLETE가 된다.
- REST raw capture 이후 기존 Normalizer/Quality 결과를 canonical market event로 만들고 ConsumerRuntime.ingest_event()까지 이어 주는 실제 bridge가 핵심 통합 경계다.
- 기본 endpoint registry는 비활성 상태를 유지한다. 특정 validation capture tool의 opt-in resolver는 일반 운영 활성화를 의미하지 않는다.
- source_time을 생성·대체하지 않는다. source timestamp가 없으면 실제 received_at으로만 기록하고 source-time verified로 취급하지 않는다.

### 5.2 2026-10-30 운영 관찰

Operator-provided read-only evidence:
- Adapter /status (127.0.0.1:18765): READY, Connected=true, ServerType=PRODUCTION, RealtimeRegistered=true, SetRealRegReturnCode=0, ExecutionEnabled=false.
- Raw callback count가 29,501에서 약 5초 후 29,651로 증가(+150). 마지막 관찰 타입은 선물호가잔량, key A016C000.
- Consumer /health (127.0.0.1:18766): READY, read_only=true, execution_enabled=false, raw_market_stream_exposed=false, feature_usage_class=RESEARCH.

이 결과가 입증하는 것은 관찰 구간의 Futures order-book callback 수신뿐이다. KOSPI/KOSDAQ market REST capture, source-time freshness, market snapshot 생성, end-to-end 해결은 입증하지 않는다.

이전 2026-10-29 endpoint 관찰에서는 /health 200, /v1/capabilities 200, /v1/diagnostics/market-ingest 404 및 KOSPI/KOSDAQ snapshot 404가 기록되었다. 2026-10-30 read-only callback 관찰을 이 endpoint들이 정상화되었다는 증거로 간주하지 않는다.

과거 events_rejected=198은 원래 per-event 증거가 보존되지 않았다면 계속 HISTORICALLY UNEXPLAINED로 둔다. 임의로 원인을 단정하지 않는다.

### 5.3 Source-time / cursor 감사 결과

정적 소스 검토 기준:
- ka20001 및 ka10051 Normalizer는 source_time=None / MISSING을 유지하고 received_at-only 상태로 남긴다.
- ka90005는 요청 날짜와 응답 cntr_tm으로 source_time을 계산할 수 있지만, 별도 Production series freshness 증거 전에는 source-time freshness 승인으로 보지 않는다.
- 현 SQLite poller는 received_at 기반 입력 freshness를 확인하며 Raw DB source_time/source_time_quality를 직접 선택하지 않는 검토 결과가 있다.
- Cursor는 명시적 non-negative sequence이며 store_sequence 오름차순으로 진행한다. durable checkpoint는 아니며 재시작 시 자동으로 이어지는 것으로 간주하지 않는다.
- 300초는 최대 허용 freshness다. 240초 cadence나 다른 request budget은 승인되지 않았다. Cadence/호출량 정책을 임의로 바꾸지 않는다.

새 Capture가 성공해도 그것만으로 Fresh Input Gate가 통과하지 않는다. 독립적인 provider/source timestamp와 cursor lineage 검증이 필요하다.

## 6. 관련 PR 기준 상태 — 2026-10-30

모든 아래 PR은 Draft / Open / Unmerged 상태이며 main에 포함되지 않았다.

| PR | 목적 / 정확한 기준 | 검증 상태 |
|---|---|---|
| [#61](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/61) | Freshness candidate; HEAD 448a83c698b6a4da117aee67a7e5f867aaf7c2ee, PR #57 기반 | exact HEAD에서 79 passed / 5 warnings 기록. 운영 복구 증거 아님 |
| [#62](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/62) | BWU-17 fail-fast fresh-input capture harness; HEAD 12518117cc8cace8dd8a2676a504ffdc946c5a81 | harness synthetic offline self-test 통과. Production capture는 실행되지 않음 |
| [#63](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/63) | PR #62 manifest return_code type strictness; HEAD 83c9c7f97f02aebcf8805272fe3d0b09189aebe0 | fresh isolated clone, exact pin/scope, diff check, OfflineSelfTest PASS, exit 0. string "0"와 Boolean true reject 확인. Production capture/freshness 입증 아님 |
| [#64](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/64) | Snapshot REST/WS freshness delivery; HEAD 8f28edbe50c90967b96509d30870c8da91bb0a00, base #61 HEAD 448a83c698b6a4da117aee67a7e5f867aaf7c2ee | 정확히 2개 파일 변경. 로컬 묶음 검증 대기; PASS 주장 없음 |

PR #64의 변경:
1. queued market Snapshot WebSocket 전송 직전에 현재 Runtime snapshot을 다시 조회하고 source_time이 stale이면 전송을 버린다.
2. 초기/queued market WS 메시지에 freshness status/reason/age/decision_eligible를 추가한다. non-market WS 계약은 유지한다.
3. REST market Snapshot의 기존 HTTP status와 JSON body를 유지하면서 freshness/decision eligibility/reason headers를 추가한다.
4. stale source_time + recent received_at, current snapshot 재조회, non-market 호환, UNVERIFIED 표시 전용, REST/WS metadata regression을 추가한다.

PR #64 검증 시 실행해야 할 테스트 파일(새 격리 clone의 exact HEAD에서 한 번):
- test_issue22_freshness_delivery.py
- test_market_freshness.py
- test_market_runtime.py
- test_market_rest_bridge.py
- test_market_snapshot_batch2.py

PR #61/#62/#63의 exact-head 검증 결과를 새 후보나 다른 SHA의 통과 증거로 재사용하지 않는다. PR #64 실행 실패 시 동일 폴더에서 반복 수리/재시도하지 않고 로그를 보존한 뒤 원인을 검토한다.

## 7. 단계별 현재 진행상태와 다음 작업

| 단계 | 작업 | 상태 / 다음 조치 |
|---|---|---|
| 1 | GitHub source 진단 및 단계 계획 | COMPLETE |
| 2 | Local runtime identity/config inventory | COMPLETE — read-only |
| 3 | 승인된 bounded loopback GET 5건 | 미실행/별도 승인 대기 |
| 4A | API/Runtime/Readiness source review | COMPLETE |
| 4B | Poller/source-time/cursor/cadence audit | COMPLETE |
| 4C | Freshness candidate review | PARTIAL — 설계 결함을 찾아 수정 후보로 연결 |
| 4D | REST/WS serving-time freshness contract | PARTIAL — PR #64 작성 완료, exact-head 로컬 테스트 대기 |
| 4E | start_gateway.ps1 / restart_consumer.ps1 optional Capture argument parity | NOT STARTED — PR #64와 분리해서 최소 검토 |
| 5 / BWU-17 | KOSPI/KOSDAQ × ka90005/ka20001/ka10051 fresh one-shot capture | BLOCKED / NOT EXECUTED |
| 6 / BWU-18 | 신규 run evidence의 source-time <=300초 / cursor lineage audit | Stage 5 이후 |
| 7 / BWU-19 | isolated Consumer candidate acceptance | Stage 6 이후 및 별도 승인 |
| 8 / BWU-20 | 두 시장 E2E acceptance 및 Issue 종료 판정 | NOT READY |

### 다음 우선순위

1. **Stage 4D PR #64 격리 로컬 검증** — fresh isolated clone에서 exact HEAD/base/ancestry/2-file scope/diff check 후 지정된 5개 테스트를 한 번에 실행하고 로그·exit code를 보존한다. canonical checkout은 사용하지 않는다.
2. **Stage 4E는 별도 작은 변경으로 판단** — start/restart 인자 전달 차이를 소스에서 재확인하고, Capture 활성화 없이 필요한 parity만 검토한다. 4D와 섞지 않는다.
3. **BWU-17은 다음 유효 KRX 정규장 09:05–09:10 KST 창에서만 재검토** — 2026-10-30 09:14 KST preflight 당시 승인 창이 지났고 두 credential environment variable이 모두 없어서 실행하지 않았다. CAPTURE_EXECUTED=False. 사전조건과 유효 창이 충족되지 않으면 즉시 종료한다. 별도 무제한 재시도/부분 재실행은 금지한다.
4. 새 capture가 실제로 생성된 후에만 BWU-18을 수행한다. 신규 run-scoped DB/manifest만 대상으로 하며 역사적 stale/partial DB는 접근·재사용하지 않는다.
5. BWU-19는 별도 승인된 격리 Consumer 검증으로 진행한다. 현재 공유 Consumer/Adapter를 재시작하거나 설정을 바꾸지 않는다.
6. BWU-20은 KOSPI와 KOSDAQ 양쪽의 실제 snapshot 존재, source-time freshness <=300초, completeness/readiness, runtime identity, read-only/execution-disabled 증거가 모두 있을 때만 판단한다.

BWU-17의 harness는 정확히 6개 data capture(KOSPI/KOSDAQ × 3 endpoints), 최대 1회 OAuth token request, no-retry/fail-fast, 새 격리 clone, 새 run-scoped DB/output, credential values 비출력을 요구한다. 한 번의 실패 후 임의 재시도하거나 기존 partial DB를 검사하지 않는다. 2026-10-30의 승인 창 외 preflight 및 credential 부재 때문에 Production capture는 수행되지 않았다.

## 8. 로컬 작업 및 보존 규칙

Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway\\`

**사용자가 재확인한 프로젝트 지정 로컬작업 경로:** `D:\\chatgpr\\AI-Kiwoom-Gateway\\` (2026-10-30 재기록 요청).

이 경로는 canonical checkout(기준 저장소)이며 프로젝트의 지정 경로로 유지한다. 임의로 경로를 변경하거나 canonical checkout을 이동·삭제·초기화·정리하지 않는다. 단, 검증 실행은 canonical checkout 자체에서 하지 않고, 이 지정 경로를 기준으로 분리된 fresh isolated clone(격리 복제본)을 사용한다. 로컬 경로 하위에 clone/evidence 폴더를 둘 필요가 있을 때는 먼저 해당 디렉터리의 기존 여부 및 canonical 저장소의 Git 추적/ignore 영향을 read-only로 확인한다. 기존 파일·폴더를 덮어쓰거나 삭제하지 않는다. 하위 clone/evidence가 canonical 저장소에 untracked로 노출되거나 Git 작업을 오염시킬 가능성이 있으면 생성 전에 안전한 배치 방안을 정하고 canonical checkout의 .gitignore, .git/info/exclude 또는 기타 메타데이터를 승인 없이 수정하지 않는다.


### BWU-17 Stage 5 — 승인된 로컬 저장 구조 (2026-10-30)

사용자가 다음 저장 구조를 확정했다.

```
D:\\chatgpr\\AI-Kiwoom-Gateway\\
  runtime_data\\
    validation\\
      issue22_bwu17_20261102\\
        workspace\\
          AI-Kiwoom-Gateway\\   # fresh isolated clone
        evidence\\              # harness run-scoped DB / manifest / logs
```

- `.gitignore`에서 `runtime_data/`가 ignore 대상임을 GitHub 소스에서 확인했다.
- canonical checkout은 계속 보호한다. Clone은 반드시 `workspace` 아래의 별도 fresh checkout에서 수행하며, canonical checkout 자체를 수정하거나 검증에 사용하지 않는다.
- PR #63 exact HEAD `83c9c7f97f02aebcf8805272fe3d0b09189aebe0`의 harness는 실행 프로세스 환경변수 `TEMP` 아래에 고유 RunRoot를 만든다. Stage 5 실행 wrapper는 자식 PowerShell 프로세스 범위에서만 `TEMP`와 `TMP`를 `evidence` 디렉터리로 지정한다. 사용자/시스템 환경변수는 영구 변경하지 않는다.
- 실제 로컬 생성 전에 각 대상 경로가 이미 존재하는지 read-only로 확인한다. 충돌 시 기존 경로를 재사용·덮어쓰기·삭제하지 않고 중단한다.


### BWU-17 Stage 5 — 승인된 격리 Clone 기준 커밋 (2026-10-30)

사용자가 다음 기준으로 격리 Clone을 진행하도록 승인했다.

- PR #63: Draft / Open / Unmerged
- Branch: `fix/issue22-manifest-numeric-return-code-20261030`
- Exact pinned HEAD: `83c9c7f97f02aebcf8805272fe3d0b09189aebe0`
- PR base branch: `tooling/issue22-fresh-input-harness-20261029`
- PR base SHA: `12518117cc8cace8dd8a2676a504ffdc946c5a81`
- Harness required candidate baseline: `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`

Clone은 승인된 workspace 아래 새로 생성하고 exact SHA를 **detached HEAD**로 checkout한다. 움직이는 branch tip을 검증 식별자로 사용하지 않는다. Capture 전에는 HEAD exact match, required-baseline ancestry, 허용 변경 파일 범위, 전체 clean status(`--untracked-files=all`)를 확인한다. PR #63 exact HEAD의 OfflineSelfTest는 operator evidence에 PASS(exit 0)로 이미 기록되어 있으므로 이를 Production Capture 검증으로 오해하지 않는다.

2026-10-30 현재 연결된 Desktop Commander 장치가 Offline 상태여서 이 채팅에서 로컬 Clone 생성은 수행하지 못했다. GitHub의 기준 커밋 및 PR 상태 확인과 사용자 승인 기록만 완료했다. 실제 Clone/로컬 파일 변경은 미실행이다. 본 승인은 source pin/checkout 방식 승인에 한정되며 Provider/OAuth 또는 Production Capture 승인이 아니다.

### BWU-17 Stage 5 — 승인된 Python 격리 환경

사용자가 권장안대로 진행하도록 승인했다.

- PR #63 exact HEAD의 격리 Clone 내부에 전용 `.venv`를 생성한다: `workspace\AI-Kiwoom-Gateway\.venv\`.
- 실행 PC에 Python 3.13.15가 설치되어 있고 실행 가능한 경우 이를 사용한다. 시스템/사용자 전역 Python, PATH, 다른 프로젝트 환경은 변경하지 않는다.
- Clone 내부 가상환경에 프로젝트 및 테스트 의존성을 설치한다: `python -m pip install -e ".[test]"`.
- harness 실행 시 해당 Clone의 `.venv\Scripts\Activate.ps1`를 활성화해 `python.exe` 탐색이 전용 interpreter를 가리키도록 한다.
- 사전 점검으로 설치 버전을 확인한다. Python 3.13.15 미설치 또는 의존성 설치/검증 실패 시 전역 설치나 임의 업그레이드 없이 중단하고 기록한다.
- 설치 후 Python/pip 버전, `pip check`, harness import preflight를 확인한다.
- 의존성 설치에 한해 패키지 저장소 접속이 발생할 수 있다. Provider/OAuth 및 Production Capture 호출과는 분리한다.
- `pyproject.toml`은 Python `>=3.11` 및 런타임/테스트 의존성을 선언하고, `.gitignore`는 `.venv/`를 제외한다.
- Desktop Commander 장치가 Offline이므로 실제 Clone, `.venv` 생성 및 package install은 아직 실행하지 않았다.
- 이 승인은 격리 Python 환경 구성 승인에 한정된다. Provider/OAuth, Production Capture, DB 접근, 공유 Adapter/Consumer lifecycle 변경은 승인하지 않는다.

### BWU-17 Stage 5 — Production Capture 실행 사전승인 (2026-10-30)

사용자가 다음 조건부 실행을 명시적으로 승인했다.

- 실행 예정 창: **2026-11-02(월) 09:05–09:10 KST** 단 1회 검토
- OAuth token request 최대 1회
- Provider read-only capture 6건: KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`
- Harness: `-RunCapture -ConfirmRegularSession`, no retry
- 저장 루트: `D:\chatgpr\AI-Kiwoom-Gateway\runtime_data\validation\issue22_bwu17_20261102\` 아래 승인된 `workspace` / `evidence` 구조
- Checkout: PR #63 exact HEAD `83c9c7f97f02aebcf8805272fe3d0b09189aebe0`, detached HEAD
- Python: Clone 내부 `.venv`; Python 3.13.15가 설치 및 실행 가능하면 사용

실행 당일 KRX 공식 거래일/정규장, 실제 09:05–09:10 KST 실행 창, 인증 환경변수 2개의 존재(값 비출력), 새 경로의 비충돌, exact HEAD/ancestry/allowlist/clean status, Python/의존성/import preflight를 다시 확인한다. 하나라도 실패하면 실행하지 않고 중단한다. OAuth/Provider 오류, 불완전 manifest, 프로세스 실패 등 어떤 실패에도 재시도하지 않는다.

승인은 해당 날짜·시간·목적·요청 집합의 단일 Read-only capture에 한정된다. 주문/계좌/정정/취소/거래 실행, Auto-promotion, Consumer/Adapter lifecycle, 공유 서비스 설정 변경 및 기존/partial DB 접근·재사용은 포함하지 않는다. `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, auto-promotion disabled, max freshness 300 seconds를 유지한다.

Capture manifest PASS는 source-time freshness 또는 KOSPI/KOSDAQ Consumer end-to-end recovery를 입증하지 않는다. Stage 6에서 새 run-scoped evidence만으로 source-time/cursor lineage를 별도 판정한다.

**Status: AUTHORIZED FOR SPECIFIED FUTURE WINDOW — NOT EXECUTED.** 2026-10-30時点で、この記録は事前承認のみであり、Provider/OAuth request、Production Capture、ローカル Clone/.venv 作成は未実行。実行当日のすべての Gate を再確認する。Desktop Commander は現在 Offline のため、ローカル実行手段が利用できない場合は実行完了と報告しない。

- 본 결정은 저장 위치 승인이다. 실제 폴더/Clone 생성 및 Production Capture는 아직 실행하지 않았다. Capture는 2026-11-02 09:05–09:10 KST 조건과 당일 KRX/인증/격리 Clone/preflight를 다시 확인한 뒤 별도 판단한다.




Canonical local path: D:\chatgpr\AI-Kiwoom-Gateway

이 경로는 프로젝트의 지정 checkout이다. 이전 인벤토리에서 branch tooling/safe-offline-local-validation-20261014, HEAD 090c5c8ac04bc4c7ddb7325d1df31e26abc5338f, tracked modification 1개, untracked entries 3,162개가 기록되었다. 이후 2026-10-30 운영 기록은 canonical checkout을 수정하지 않았다고 보고한다. 현재 상태를 다시 확인할 때도 파일 정리/checkout/reset/clean 없이 read-only로만 확인한다.

로컬 검증 기본 흐름:
- D:\chatgpr 아래 별도 fresh clone 생성(기존 canonical checkout 경로를 복제 대상 또는 작업 디렉터리로 사용하지 않음).
- exact PR HEAD와 base SHA 고정, ancestry 확인.
- changed file allowlist 확인.
- git diff --check.
- 요청된 focused tests만 실행.
- stdout/stderr, 시작/종료 시각, exit code, commit SHA, 파일 해시 및 evidence path 보존.
- 테스트 결과를 GitHub PR/Issue에 정확한 SHA와 함께 기록.
- 검증 완료 여부와 운영 적용 여부를 분리해 보고한다.

## 9. 금지 및 필수 불변조건

- No GitHub Actions.
- No main modification, PR merge/retarget, Issue close.
- No unapproved Consumer/Adapter start/stop/restart/relogin or process/port/firewall changes.
- No unapproved loopback HTTP, Provider/OAuth, Production Capture, Production DB access, credential display.
- Official market-capture config remains disabled; no inferred DB path/cursor.
- READ_ONLY, execution_enabled=false, orders_authorized=false.
- Maximum freshness remains 300 seconds; receipt time alone is not source-time proof.
- No automatic promotion of RESEARCH.
- No reuse/inspection of historical partial/stale SQLite DB for BWU-17/18.
- Preserve canonical checkout, existing run directories, logs, DBs and worktrees.

## 10. 새 채팅 첫 작업 지시문

아래를 새 채팅에 붙여넣어 이어서 진행한다.

> AI-Kiwoom-Gateway 프로젝트를 2026-10-30 V8 인계문서 기준으로 이어서 진행해줘.
> 먼저 main의 PROJECT_OPERATING_GUIDE.md, README.md, GATEWAY_OPERATING_MODEL.md, SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md와 최신 Issue #22/PR 상태를 확인해.
> 다음 작업은 Stage 4D의 PR #64 exact HEAD 8f28edbe50c90967b96509d30870c8da91bb0a00 격리 로컬 검증이다. 새 isolated clone에서만 검증하고 canonical D:\chatgpr\AI-Kiwoom-Gateway는 수정·정리하지 마.
> PR #64의 5개 지정 테스트를 한 번에 실행하고 로그를 보존해. 통과하면 Stage 4D 결과를 기록하고 Stage 4E 남은 작업을 알려줘.
> GitHub Actions 금지, main 변경/PR 병합 금지, 운영 HTTP·Provider/OAuth·Production Capture·DB 접근·프로세스 Lifecycle 변경은 해당 단계의 승인과 조건을 확인하기 전 실행 금지. READ_ONLY, execution_enabled=false, orders_authorized=false, 300초 freshness 정책을 그대로 유지해.
> BWU-17 Production capture는 2026-10-30 시도에서 사전조건 미충족으로 실행되지 않았으므로 성공으로 처리하지 말고, 다음 유효 KRX 정규장 09:05–09:10 KST에 필요한 사전조건을 다시 검토해.

## 11. 현재 최종 판정

- 기반 Gateway architecture / frozen read-only contract: 기존 구현 및 문서화 상태 유지.
- Issue #22: OPEN.
- PR #61/#62/#63: Draft/Open/Unmerged.
- PR #64: Draft/Open/Unmerged; local offline validation pending.
- Stage 4D: PARTIAL.
- BWU-17 production fresh capture: NOT EXECUTED.
- Fresh source-time <=300-second proof: NOT ESTABLISHED.
- KOSPI/KOSDAQ end-to-end market snapshot recovery: NOT PROVEN.
- Trading/order execution: DISABLED / NOT AUTHORIZED.

이 문서는 새 채팅 인계를 위한 GitHub 문서 백업이다. 운영 설정 변경, Production capture, Consumer/Adapter 변경 또는 PR 병합을 수행했다는 의미가 아니다.


## 12. Stage A–D progress record — 2026-10-30

### Stage A — PR #66 source review: COMPLETE / PASS
- PR #66 exact HEAD: `e0f5802682e25ce080706d45b3a021317b31cbb1`; base `8f28edbe50c90967b96509d30870c8da91bb0a00`.
- GitHub compare: 6 commits ahead / 0 behind; exact five-file scope verified.
- Shared `Get-ConsumerLaunchArguments` is called by both `start_gateway.ps1` and `restart_consumer.ps1`; capture args remain opt-in and validated.
- Existing isolated SafeOffline record: 183 passed; PowerShell default-off/explicit-opt-in smoke PASS. Re-read only; not rerun in this review.
- Detailed review recorded in PR #66 comment #6515744060.
- No blocking defect in reviewed source scope. Edge-case validation (malformed/overflow/path normalization matrix) remains an optional hardening candidate.

### Stage B — BWU-18 verifier design: COMPLETE / DESIGN PASS
- Design document: `10_Ops/docs/ISSUE22_BWU18_SOURCE_TIME_CURSOR_VERIFIER_DESIGN_2026-10-30.md`.
- Commit: `94c0eb8d85b739867b9ab2897fa1e8d08b142782`; blob `65c630a134f495259369442a0dccb319462e627c`.
- Issue comment #6515822066.
- Current contracts: ka90005 = DERIVED_DATE using request date + raw cntr_tm; ka20001 / ka10051 = source_time MISSING.
- All-input Fresh Input Gate therefore remains NOT_PROVEN unless a separately reviewed source-time contract is added. Never replace source_time with received_at/normalized_at.
- Design only; no verifier implementation, database access, or local test.

### Stage C — BWU-19 isolated Consumer acceptance checklist: COMPLETE / DESIGN PASS
- Checklist: `10_Ops/docs/ISSUE22_BWU19_ISOLATED_CONSUMER_ACCEPTANCE_CHECKLIST_2026-10-30.md`.
- Commit: `031423592ebbc6d20123cf97be844bbb70314604`; blob `cf0198fc7f0387f5fc2c85a05a394fe8c82664ed`.
- Covers pinned isolated Consumer, new dedicated run DB, loopback-only bind, poller and event lineage, separate KOSPI/KOSDAQ Snapshot/completeness/readiness, freshness/decision eligibility, stability and stop conditions.
- Shared Runtime Policy v0.1 checked: Gateway owns shared Adapter/OpenAPI+ lifecycle; a healthy shared session must be reused. No Adapter restart/relogin for Consumer-only issue.
- Design only; no Consumer launch, HTTP endpoint, database or process action.

### Stage D — consolidated record: COMPLETE
- Summary: `10_Ops/docs/ISSUE22_STAGE_A_TO_C_REVIEW_SUMMARY_2026-10-30.md`.
- Commit: `e474e84bb0820079bd4bd079981b3abeff664550`; blob `1c06f7d1194816fb25a03c50b40fb0701eb49c56`.
- Stage A, B and C records and remaining gates were read back from GitHub.
- Issue #22 cross-reference comment is recorded separately.

### Common disposition after Stage A–D
- Issue #22 remains OPEN; Production Recovery NOT PROVEN.
- PR #61/#63/#64/#66 remain Draft/Open/Unmerged; no main modification, merge or retarget.
- No GitHub Actions.
- `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, auto-promotion disabled, 300-second maximum freshness unchanged.
- BWU-17 is only conditionally authorized for 2026-11-02 09:05–09:10 KST; it has NOT been executed. All day-of gates must be rechecked, and any failure blocks the single attempt.
- BWU-18 execution is blocked until a valid new BWU-17 run exists. BWU-19 execution additionally requires separate explicit Consumer/runtime authorization.
- Canonical local checkout and its existing contents remain protected. No local work was executed in Stages A–D.

### Next valid step
On 2026-11-02, re-evaluate the official KRX calendar/session, exact approved window, credential-variable presence without revealing values, path conflict, pinned isolated clone/ancestry/scope/clean status, and Python/venv/dependency/import preflight. If every gate passes, consider the already authorized one-shot capture exactly once with no retry. If any gate fails, stop and preserve evidence. Only after successful fresh capture may BWU-18 be executed against that new run-scoped evidence.
