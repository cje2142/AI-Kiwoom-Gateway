# AI-Kiwoom-Gateway — Issue #22 단계별 진행 인계 V3

- 기준일: 2026-10-30 (KST)
- 저장소: `cje2142/AI-Kiwoom-Gateway`
- main 관찰 HEAD: `9e921fbba3a134a692769378b24232cb67d0ee25` (2026-10-29 README 운영지침 참조 커밋)
- 문서 추적 브랜치: `docs/issue22-stepwise-plan-20261026`
- 로컬 지정 경로: `D:\chatgpr\AI-Kiwoom-Gateway`
- Issue: [#22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
- 상태: **Issue OPEN / 운영 원인·현재 복구 NOT PROVEN**

## 1. 이번 단계의 목적과 완료 범위

사용자 지시에 따라 Claude의 읽기 전용 진단을 GitHub 현재 소스, Issue #22 과거 기록, 관련 PR 상태와 대조했다. 이 문서는 확인된 사실과 정황 추정, 다음 대형 작업, 승인 경계를 분리한다.

**Stage 1 — GitHub 진단·계획 재정렬: COMPLETE**
- Issue #22의 기존 기록과 현재 main 소스, 운영 설정, Consumer 런처, Bridge, Snapshot builder, 관련 PR을 대조했다.
- 과거 2026-10-20에 별도 DB를 연결한 Consumer 후보 환경에서 양 시장 Snapshot API가 HTTP 200으로 검증된 기록을 확인했다.
- Claude의 런처 인자 관련 설명을 현재 main 소스 기준으로 정정했다.
- PR #63의 실제 오프라인 검증 PASS를 PR 설명에도 반영했다.
- 운영 프로세스·설정은 변경하지 않았고, 실제 HTTP 진단·Production Capture·DB 열람도 하지 않았다.

## 2. Claude 진단 검토 — 사실과 추정의 구분

### 확인된 소스 사실

1. `GET /v1/markets/{market}/snapshot`은 `consumer.market_snapshot(market)`가 `None`일 때 404를 반환한다. 1~2개 구성요소의 누락 자체는 404 원인이 아니다.
2. `ConsumerRuntime`은 시장 Snapshot을 메모리에 보관한다. 시장 이벤트 중 하나라도 정상적으로 수용되면 PARTIAL Snapshot이 가능하고, 세 이벤트가 모두 있어야 COMPLETE가 된다.
3. `create_app()`는 Poller를 직접 만들지 않는다. 외부 런처가 연결한다.
4. **Claude 진단의 보정:** 현재 GitHub main의 `09_Validation/tools/run_consumer_api.py`에는 이미 다음 선택 인자가 있다.
   - `--market-capture-db`
   - `--market-capture-max-age-sec`
   - `--market-capture-start-after-sequence`
   - `--market-capture-poll-sec`
   DB 인자가 제공되면 런처가 `MarketCaptureConsumerIngestor`와 `SQLiteMarketCapturePoller`를 만들어 Startup task로 실행한다. 따라서 “런처에 Capture 인자가 없다”는 표현은 현재 main에 대해서는 틀리다.
5. 현재 main의 `10_Ops/config/ops_config_v0.1.json`은 `consumer.market_capture.enabled=false`, DB 경로 공란, max age와 cursor 미설정이다.
6. 현재 main의 `10_Ops/scripts/restart_consumer.ps1`은 `--bind`, `--port`만 전달하며 Capture DB 인자를 전달하지 않는다. 그러므로 기본 재시작 경로에서는 Capture Poller가 켜지지 않는다.
7. `SQLiteMarketCapturePoller`는 이미 저장된 Raw SQLite를 read-only로 읽는다. Provider REST 요청을 직접 수행하지 않는다. 명시적 시작 Cursor가 필요하고 영속 체크포인트는 없다.
8. Poller의 현재 신선도 게이트는 `received_at` 기반이다. 이는 Source Timestamp(원천 시각) 최신성의 증명이 아니다. `ka20001`과 `ka10051`의 평가에서는 source_time이 없는 응답을 receipt-time-only로 취급한다.

### 운영 원인에 대한 판단

- **강하게 지지되는 정적 원인 후보:** 기본 운영 설정에서 Capture가 비활성화되어 있고, 기록된 이전 Consumer 실행 인자에도 Capture DB·max-age·cursor가 없었다. 이 상태에서는 시장 이벤트 공급 경로가 실행되지 않아 Snapshot이 만들어지지 않을 수 있다.
- **확정되지 않은 부분:** 현재 시점의 실제 PID·실행 경로·로드된 모듈·유효 설정·포트 상태는 새 로컬 관찰 전까지 UNKNOWN이다.
- 과거 기록에는 2026-10-20에 새로 수집한 SQLite DB를 명시적으로 연결한 격리 Consumer에서 Poller 6행 확인, Ingestor 6이벤트 수용, KOSPI/KOSDAQ Snapshot·Bundle·Quality API 모두 HTTP 200이 나온 사례가 있다. 이는 경로가 특정 시험환경에서 동작했음을 증명하지만 현재 기본 운영 환경의 정상화나 지속 공급을 증명하지 않는다.
- `events_rejected=198`은 개별 이벤트별 보존 증거가 없으므로 원인 미확정으로 유지한다.

관련 증거:
- [2026-10-20 Consumer E2E 전달 PASS](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6272452714)
- [2026-10-20 main 통합 및 기본 런처 경계 기록](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6272501631)
- [2026-10-29 런타임 증거 조정 BWU-16](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6492673368)

## 3. 600초 주기와 300초 freshness 정책

- `rest_shadow.probe_interval_sec=600`은 Producer 측 REST Capture 간격 후보이다.
- `consumer.market_capture.poll_sec=1.0`은 이미 저장된 SQLite를 Consumer가 읽는 간격이다. 두 값은 서로 다른 기능이다.
- 600초 새 입력 간격은 최대 300초 freshness를 연속 보장하지 못한다.
- 300초 최대 freshness 정책은 유지한다.
- 240초는 이전 논의에서 등장한 계산상 후보일 뿐, **승인 또는 확정된 운영 주기가 아니다.** 현 단계에서는 600초도 240초도 운영 주기로 채택하지 않는다.
- 기존 6회 × 6요청 = 최대 36회/시간의 예산 경계를 바꾸려면 endpoint별 제한, OAuth/token budget, 처리시간·지연·여유, session calendar, stop rules를 함께 재검토해야 한다.
- cadence, 요청 예산, freshness 정책, P1–P10을 이번 문서에서 변경하지 않는다.

## 4. PR과 검증 상태 — 2026-10-30 기준 관찰

모든 관련 PR은 Draft/Open/Unmerged로 유지한다. 테스트 기록은 각 정확한 HEAD의 offline/synthetic 범위에만 유효하다.

| PR | 역할 / 관계 | 기록된 검증 |
|---|---|---|
| #51 | cadence/freshness 비우회 guard | exact HEAD `27e7d2c`: 126 passed |
| #52 | runtime market snapshot diagnostics; #51 후속 | exact HEAD `6f13694`: 129 passed |
| #53 | runtime ingest false-return reason counters; #52 후속 | exact HEAD `0bfae4f`: 135 passed |
| #54 | rejection-path test coverage; #53 후속 | exact HEAD `2ddd535`: 141 passed |
| #55 | 5-GET runtime observation 승인 문서; #54 기반 형제 문서 PR | 문서 중심. 이전 probe 도구 시도는 요청 전 HttpClient 초기화에서 중단 |
| #56 | #54 기반 diagnostics allowlist hardening | exact HEAD `ed7ea78`: 142 passed |
| #59 | freshness boundary test follow-on | exact HEAD `0628475`: 154 passed; evidence validation PASS |
| #60 | explicit cursor input test follow-on | exact HEAD `80902b9`: 159 passed; evidence finalization은 불완전 |
| #61 | freshness candidate, #57 기반 | exact HEAD `448a83c`: 79 passed, 5 warnings |
| #62 | one-shot fresh-input capture harness, #61 기반 | harness source self-test PASS; Production Capture 아님 |
| #63 | #62의 manifest numeric return-code hardening | exact HEAD `83c9c7f`: **2026-10-30 오프라인 검증 PASS** |

PR #63 검증은 새 isolated clone에서 exact HEAD·parent ancestry·2파일 scope·`git diff --check`·OfflineSelfTest를 확인했고 exit code 0이었다. Evidence는 PR #63 comment [#6512284776](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/63#issuecomment-6512284776)에 기록되어 있다. Synthetic child/manifest만 실행했으며 Provider/OAuth·Consumer·DB·서비스 수명주기 동작은 호출하지 않았다. PR 본문도 이 사실에 맞춰 수정했다.

PR #51→#52→#53→#54→#56은 진단 후보의 코드/테스트 계열이다. #55는 해당 단계의 관찰 승인 문서 계열이다. #59→#60은 테스트 후속 계열이다. #61→#62→#63은 freshness/fresh-input 후보 계열이다. **검증 PASS만으로 PR 병합 또는 운영 배포를 하지 않는다.**

## 5. 남은 대형 작업 — 고정 실행 순서

### Stage 2 — Local Runtime Identity & Config Inventory
**상태: NOT RUN — 다음 로컬 단계**

한 번의 read-only PowerShell 묶음으로 다음만 확인한다.
- 지정 checkout의 branch/HEAD와 tracked/untracked 개수(경로명은 출력하지 않음)
- 18766 listener 및 소유 PID, Python 실행 파일/시작 시각
- 실행 중인 `run_consumer_api.py`의 Capture DB/max-age/cursor 인자 유무(원문 전체 command line은 출력하지 않음)
- 관련 로컬 파일의 SHA-256과 runner 인자 존재 여부
- 운영 JSON의 capture enabled / DB path configured / max-age·cursor configured 여부
- 결과는 저장소 바깥의 고유 증거 폴더에 기록

금지: HTTP 요청, OAuth/provider call, SQLite 내용 열기, credentials/env 값 출력, Consumer/Adapter 시작·중지·재시작, config/source 변경, Git fetch/checkout/reset/clean, Actions. 포트가 닫혀 있으면 시작하지 않는다.

### Stage 3 — Bounded Runtime Observation
**상태: BLOCKED — 별도 명시 승인 필요**

Stage 2에서 기존 Consumer listener와 소유 프로세스가 확인된 경우에만, PR #55 승인 패킷의 5개 loopback GET을 별도 승인 후 1회 수행한다.
- `/health`
- `/v1/capabilities`
- `/v1/diagnostics/market-ingest`
- KOSPI Snapshot
- KOSDAQ Snapshot

Loopback 127.0.0.1:18766 only, each 5초 timeout, 전체 30초, redirect/retry 없음. 자격증명 없음. 프로세스가 없으면 중단한다. 이 GET은 provider Capture가 아니며 404만으로 upstream 원인을 단정하지 않는다.

### Stage 4 — Freshness/Cadence Source-to-Contract Review
**상태: PARTIAL — GitHub 설계 검토 가능, 운영 선택 미확정**

Source Timestamp 의미, endpoint별 timestamp 유무, 수신/정규화/ingest latency, 300초 gate, 600초 capture 간격, 36회 request budget, Cursor/재시작 semantics를 기존 소스와 문서에 매핑한다. 300초 기준이나 요청 예산을 임의로 변경하지 않는다. 누락 근거가 있으면 PENDING/UNVERIFIED로 남긴다.

### Stage 5 — BWU-17 One-shot Fresh Input
**상태: BLOCKED / NOT EXECUTED**

KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051` 총 6개 요청을 새 run-scoped DB에 한 번 수집한다.
- 확인된 KRX 정규 거래일과 09:05–09:10 KST 승인 창에서만
- 양 credential 환경변수 존재 확인(값 출력 금지)
- 새 clean isolated checkout, 새 DB, 명시적 Cursor, no retry
- PR #63 정확한 HEAD 기준 OfflineSelfTest PASS 활용
- 기존 partial/historical SQLite DB는 열거나 재사용하지 않음

2026-10-30 09:14:04 KST의 기존 사전 검사는 허용시간 경과 및 두 credential 미설정으로 차단되었다. `CAPTURE_EXECUTED=False`; Provider/OAuth 요청·DB 수집은 실행되지 않았다. 재시도는 미래 허용 창과 조건을 다시 확인한 후에만 수행한다.

### Stage 6 — BWU-18 Source Timestamp & Cursor Audit
**상태: BLOCKED — Stage 5 신규 결과 필요**

새 run DB와 Manifest만 대상으로 Source Timestamp lineage/quality, 300초 정책, 명시 Cursor, 순서·중복·누락·checkpoint semantics를 검토한다. received_at만으로 Source Freshness를 통과시키지 않는다.

### Stage 7 — BWU-19 Isolated Consumer Acceptance
**상태: BLOCKED — Stage 6 통과 및 별도 실행 승인 필요**

공유 운영 Consumer를 재시작하지 않고 격리된 Consumer 후보에 새 DB를 연결한다. Market event acceptance, PARTIAL/COMPLETE, freshness/readiness/diagnostics, 양 시장 API를 검증한다. 실패 시 운영 설정/프로세스를 변경하지 않는다.

### Stage 8 — BWU-20 E2E Acceptance & Issue Closure
**상태: NOT READY**

두 시장의 payload·timestamp·completeness·quality·readiness·freshness와 read-only safety를 증명한다. 필요 acceptance evidence가 모두 모였을 때 Issue #22 종료 여부를 제안한다. Issue 종료와 PR 병합은 사용자 별도 승인 전에는 수행하지 않는다.

## 6. 로컬 실행과 안전 경계

- Canonical path: `D:\chatgpr\AI-Kiwoom-Gateway` — 기존 tracked modification 및 untracked artifacts를 보존한다.
- Local work는 큰 단계마다 하나의 PowerShell 블록으로 묶는다. Stage 2 명령은 read-only identity/config inventory만 포함하고, 실행 결과를 받은 뒤 Stage 3/5를 별도로 진행한다.
- Isolated clone/worktree를 사용하며 canonical checkout에서 테스트·체크아웃·수정하지 않는다.
- GitHub Actions 금지.
- `main` 수정 금지, PR merge/retarget 금지, Issue close 금지.
- Official capture config disabled 유지.
- P1–P10과 300초 freshness 유지.
- `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false` 유지.
- 과거 로그·DB·임시 폴더를 지우거나 덮어쓰지 않는다.
- 별도 운영 승인 없는 Provider/OAuth, HTTP runtime observation, DB content access, Consumer/Adapter lifecycle action 금지.

## 7. 현재 최종 판정

| 대형 단계 | 상태 |
|---|---|
| Stage 1 — GitHub 진단/계획/기록 | **COMPLETE** |
| Stage 2 — Local Runtime Identity Inventory | NOT RUN — next |
| Stage 3 — Bounded 5-GET Runtime Observation | BLOCKED — separate explicit approval |
| Stage 4 — Source-time/Cadence/Policy Mapping | PARTIAL |
| Stage 5 — BWU-17 real 6-capture | BLOCKED / NOT EXECUTED |
| Stage 6 — BWU-18 Source-time/Cursor | BLOCKED |
| Stage 7 — BWU-19 Isolated Consumer | BLOCKED |
| Stage 8 — BWU-20 E2E/Closure | NOT READY |

**현재 상태:** 이번에 완료된 것은 GitHub 기반 조사·계획 기록과 PR #63 검증 메타데이터 정정이다. KOSPI/KOSDAQ 실제 운영 Snapshot 복구는 아직 증명되지 않았다. Issue #22는 OPEN으로 유지한다.
