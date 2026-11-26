# AI-Kiwoom-Gateway — Project Continuation Handoff V9

**기준 시각:** 2026-10-30 KST  
**저장소:** `cje2142/AI-Kiwoom-Gateway`  
**문서 브랜치:** `docs/handoff-continuation-20261030`  
**문서 상태:** 새 채팅의 최신 인계 기준  
**중요:** 이 문서는 기존 V8을 보존하면서 이후 Issue #22 기록으로 확인된 완료 상태와 다음 작업을 정정·통합한다. V8 본문 중 오래된 Stage 4D/4E 표는 아래 정정 상태를 우선한다. main 및 운영 코드는 변경하지 않는다.

---

## 1. 새 채팅 시작 시 적용할 핵심 규칙

1. 작업 시작 전 이 문서, `PROJECT_OPERATING_GUIDE.md`, `README.md`, `10_Ops/architecture/GATEWAY_OPERATING_MODEL.md`, `01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md`, Issue #22 및 관련 PR의 최신 기록을 확인한다.
2. 사용자의 목표가 분명하면 불필요한 승인·질문을 반복하지 않고 GitHub에서 가능한 조사·검토·문서 작업을 먼저 수행한다.
3. **큰 작업 단계를 하나씩 완료 → 근거 검토 → GitHub 기록 → 다음 단계 보고** 순서로 진행한다.
4. 로컬 검증은 GitHub만으로 증명할 수 없는 경우에 한정한다. 로컬 작업은 단계별로 모아 단일 PowerShell 실행 묶음으로 전달하고, 반드시 별도 격리 Clone에서 수행한다.
5. 실행하지 않은 테스트·명령·런타임 검증을 완료로 보고하지 않는다. 설계, 코드 리뷰, 로컬 테스트, Production 실행, 운영 복구를 구분한다.
6. GitHub Actions 사용 금지. main 직접 변경, PR 병합/retarget, 배포, 운영 설정 변경은 하지 않는다.
7. 공식 프로젝트 운영지침과 고정 계약이 이 문서보다 우선한다. 충돌 시 더 엄격한 프로젝트별 규칙을 적용한다.

## 2. 프로젝트 목적과 소유권

AI-Kiwoom-Gateway는 AI-Futures-Trading-Master 및 AI-Trading-Market-Master가 함께 사용하는 Kiwoom 연결 인프라다.

**Gateway 소유 범위**
- Kiwoom REST/OpenAPI+ 공유 세션 및 로그인 상태 관찰
- 공유 OpenAPI+ Adapter 프로세스와 Lifecycle(생명주기)
- localhost-only transport/API, 공통 이벤트 수신·버퍼·sequence
- 공통 정규화/계약, 인프라 상태·진단, 승인된 공유 런타임 복구

**하위 프로젝트 소유 범위**
- 프로젝트별 Consumer 측 데이터 선택·저장·캐시·분석
- 도메인별 Freshness/Quality/Readiness(최신성/품질/준비상태) 기준
- 전략·리스크·대시보드·일일 스케줄·프로젝트별 실행기

하위 프로젝트는 Gateway의 공유 Adapter/OpenAPI+를 임의로 시작·종료·재시작·재로그인하지 않는다. 공유 세션이 READY이면 재사용하고, 실패한 가장 낮은 계층부터 진단한다. Gateway의 정상 연결/health는 하위 프로젝트의 신선하고 완전한 시장 데이터나 매매 판단 준비를 의미하지 않는다.

## 3. 절대 유지할 안전·계약 불변조건

- `READ_ONLY=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Auto-promotion(자동 승격) 비활성
- Gateway transport는 localhost-only
- 수동 로그인 및 보안 프롬프트 우회 금지
- 무조건적 자동 재시작 금지
- Freshness 최대 허용치 **300초** 유지
- receipt/received_at 또는 normalized_at은 Provider source_time의 대체 증거가 아니다.
- Capture cadence, 요청량, 재시도 정책을 임의로 완화하지 않는다.
- 과거/partial/stale SQLite DB를 BWU-17/18 입력으로 열람·복사·재사용하지 않는다.
- credential 값은 요청·출력·문서·로그·커밋에 절대 기록하지 않는다.

공유 Adapter/OpenAPI+ Lifecycle은 Gateway만 소유한다. 하위 Consumer 단독 장애를 이유로 Adapter 재시작이나 재로그인을 수행하지 않는다. 보호된 downstream 체크포인트(10:00, 11:00, 13:00, 14:00, 15:00, 15:30 KST ±10분)와 겹치는 운영 변경을 피한다.

## 4. 고정된 로컬 경로와 보존 원칙

**사용자 지정 canonical checkout(정식 로컬 저장소):**

`D:\chatgpr\AI-Kiwoom-Gateway\`

- 이동·삭제·초기화·reset·clean·checkout 변경 및 대량 정리를 하지 않는다.
- canonical checkout을 BWU-17/18 실행 폴더로 사용하지 않는다.
- 과거 인벤토리에는 branch `tooling/safe-offline-local-validation-20261014`, HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`, tracked modification 1개 및 untracked 3,162개가 기록돼 있다. 이는 과거 관찰값이지 현재 상태를 재확인한 값이 아니다. 반드시 read-only로 상태를 확인하고 기존 변경·파일을 보존한다.
- 격리 Clone, 새 가상환경, 로그, 증거는 승인된 별도 경로에만 만든다. 이미 존재하는 경로는 재사용·덮어쓰기·삭제하지 말고 중단한다.

## 5. Issue #22 — 문제와 기술적 한계

**Issue:** [Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)

Issue #22의 목표는 KOSPI/KOSDAQ 시장 Snapshot이 Consumer에서 실제 수집·생성·전달되고, source-time(원천 시각) 및 cursor lineage(순서 계보)가 신뢰 가능함을 증명하는 것이다.

과거 로그에는 Consumer `/health` 200과 KOSPI/KOSDAQ Snapshot 404가 함께 관찰됐다. Health 200만으로 Snapshot 복구를 주장하지 않는다. 이전 `events_rejected=198` 원인은 원 이벤트 단위 증거가 부족해 아직 설명되지 않았다.

### Source-time 핵심 발견

현재 main 정규화 계약:
- `ka90005`: 요청 문맥의 날짜 + 응답 `cntr_tm`을 Asia/Seoul로 조합한 `source_time`, 품질 `DERIVED_DATE`. 원천 응답 시각을 독립 비교해야 하며, 이 파생 값만으로 wall-clock freshness를 입증하지 못한다.
- `ka20001`: `source_time=null`, 품질 `MISSING`.
- `ka10051`: `source_time=null`, 품질 `MISSING`.

따라서 manifest에 6건이 모두 저장되어도 전체 6개 입력 Fresh Input Gate는 현재 계약으로 **NOT_PROVEN**이다. `received_at`, `normalized_at`, 캡처 시각을 원천 시각 대신 사용하지 않는다. 300초 한도는 그대로 유지한다.

### Cursor/저장 계약

- `store_sequence`는 명시적 non-negative 순서 값이며 오름차순 계보를 검증한다.
- Cursor가 durable checkpoint(영속 체크포인트)라고 가정하지 않는다. 재시작 후 자동 이어받기를 가정하지 않는다.
- 6개 허용 조합은 KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`이다.
- manifest PASS와 source-time freshness PASS, Consumer end-to-end recovery PASS는 서로 다른 판정이다.

## 6. Issue #22 단계 상태 — 번호 체계를 분리해서 해석

다음 두 체계는 서로 다른 단계 이름이다. 혼동하지 않는다.

### 6.1 Operational Stage 4D / 4E (Issue #22 구현·검증 흐름)

| 단계 | 범위 | 실제 기록 결과 | 현재 판정 |
|---|---|---|---|
| 4D | PR #64 REST/WS serving-time freshness contract | exact HEAD `8f28edbe50c90967b96509d30870c8da91bb0a00`; 격리 Windows clone, 지정 Consumer 5개 테스트 **84 passed, 5 warnings, exit 0** | **PASS** |
| 4E | PR #66 start/reconnect Capture launch-argument parity | exact HEAD `e0f5802682e25ce080706d45b3a021317b31cbb1`; Ops unit **183 passed in 11.46s**, PowerShell builder smoke PASS (default-off 및 명시적 opt-in) | **PASS** |

4D evidence:
- Clone: `D:\chatgpr\AI-Kiwoom-Gateway-stage4d-20261030-130220`
- Evidence: `D:\chatgpr\AI-Kiwoom-Gateway-stage4d-evidence-20261030-130220`
- 5개 지정 Consumer test 파일 묶음. 성공 결과는 Issue #22 comment #6514739792에 기록.

4E evidence:
- Evidence: `D:\chatgpr\AI-Kiwoom-Gateway-stage4e-pr66-evidence-retry1-20261030`
- Ops unit suite 183 passed, PowerShell argument-builder default-off/opt-in smoke PASS. 성공 결과는 PR #66 comment #6515062106 및 Issue #22 기록에 재확인됨.

두 단계 모두 **격리 로컬 테스트 PASS**일 뿐 Production Capture, live Consumer 전달, 전체 KOSPI/KOSDAQ 복구를 증명하지 않는다.

### 6.2 Documentation/review Stage A–D (2026-10-30 continuation sequence)

| 단계 | 범위 | 결과 |
|---|---|---|
| A | PR #66 exact source 검토 | PASS — shared builder, opt-in/default-off, fail-closed 검토 완료 |
| B | BWU-18 Source-Time/Cursor verifier 설계 | DESIGN PASS — 구현·실행은 안 함 |
| C | BWU-19 isolated Consumer acceptance checklist 설계 | DESIGN PASS — Consumer/API/DB 작업은 안 함 |
| D | 통합 요약 및 V8 인계 기록 | COMPLETE — Issue comment #6515847344에서 완료 기록 |

Stage A는 4E에서 실행한 테스트를 다시 실행한 단계가 아니다. 기존 operator-recorded 183-test 결과와 PowerShell smoke를 재확인하고 source review를 완료한 것이다.

관련 산출물:
- BWU-18 설계: `10_Ops/docs/ISSUE22_BWU18_SOURCE_TIME_CURSOR_VERIFIER_DESIGN_2026-10-30.md`, commit `94c0eb8d85b739867b9ab2897fa1e8d08b142782`
- BWU-19 체크리스트: `10_Ops/docs/ISSUE22_BWU19_ISOLATED_CONSUMER_ACCEPTANCE_CHECKLIST_2026-10-30.md`, commit `031423592ebbc6d20123cf97be844bbb70314604`
- Stage A–D 통합 요약: `10_Ops/docs/ISSUE22_STAGE_A_TO_C_REVIEW_SUMMARY_2026-10-30.md`, commit `e474e84bb0820079bd4bd079981b3abeff664550`
- V8 기존 인계: `01_Docs/KIWOOM_GATEWAY_CONTINUATION_HANDOFF_2026-10-30_V8.md`; 기존 내용은 기록 보존용으로 유지한다.

**정정:** 위 Stage A–D 통합 요약의 이전 버전에는 Stage D가 IN PROGRESS로 남아 있었으나, 이후 Stage D 완료 및 V8 read-back이 Issue #22 comment #6515847344로 기록됐다. 그 완료 기록을 반영해 본 V9와 해당 요약 문서를 정정한다. V8의 오래된 Operational Stage 4D/4E 표보다 이 절의 검증 결과를 우선한다.

## 7. 관련 PR 상태 — 2026-10-30 확인

| PR | 역할 | Exact HEAD | GitHub 상태 | 의미 |
|---|---|---|---|---|
| #61 | Freshness gate 후보 | `448a83c698b6a4da117aee67a7e5f867aaf7c2ee` | Draft/Open/Unmerged | 선행 후보 |
| #62 | BWU-17 fail-fast capture harness | `12518117cc8cace8dd8a2676a504ffdc946c5a81` | Draft/Open/Unmerged | offline harness 검증은 Production 증거가 아님 |
| #63 | manifest numeric return-code strictness | `83c9c7f97f02aebcf8805272fe3d0b09189aebe0` | Draft/Open/Unmerged | 승인된 Stage 5 격리 Clone pin |
| #64 | REST/WS serving-time freshness | `8f28edbe50c90967b96509d30870c8da91bb0a00` | Draft/Open/Unmerged | Stage 4D 84-test PASS |
| #65 | V8 handoff documentation PR | branch `docs/handoff-continuation-20261030` | Draft/Open/Unmerged | 이 V9 문서도 동일 문서 브랜치에 보관 |
| #66 | Consumer start/reconnect Capture 인자 일치 | `e0f5802682e25ce080706d45b3a021317b31cbb1` | Draft/Open/Unmerged | Stage 4E 183-test + PowerShell smoke PASS |

PR #64/#66의 검증은 각 PR의 제안된 exact HEAD에서 수행됐다. PR은 현재 모두 병합되지 않았으며 main의 현재 런타임에 해당 변경이 적용됐다고 주장하지 않는다. Issue #22도 OPEN이다.

## 8. 다음 작업 순서 — 남은 Operational Stage 5~8

### Stage 5 / BWU-17 — 승인된 단일 Read-only Production Capture

사용자는 아래 조건부 범위를 사전 승인했다. **승인은 정확한 미래 시간창에만 한정되며 지금 실행할 권한이 아니다.**

- 예정 시간: **2026-11-02(월) 09:05–09:10 KST**
- 목적: fresh-input read-only capture
- OAuth token request: 최대 1회
- Provider 요청: 정확히 6건 — KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`
- harness 실행 형태: `-RunCapture -ConfirmRegularSession`
- 재시도: 없음. 실패·불완전 manifest·오류 시 즉시 종료하고 로그/증거 보존.
- Source pin: PR #63 exact HEAD `83c9c7f97f02aebcf8805272fe3d0b09189aebe0`, detached HEAD.
- required baseline ancestor: `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`.

**사용자 승인 로컬 저장 구조:**

```
D:\chatgpr\AI-Kiwoom-Gateway\
  runtime_data\
    validation\
      issue22_bwu17_20261102\
        workspace\
          AI-Kiwoom-Gateway\   # fresh isolated clone
        evidence\              # 새 run-scoped RunRoot / DB / manifest / logs
```

- canonical checkout 자체는 Clone·실행·검증에 사용하지 않는다.
- 모든 target path가 존재하지 않는지 먼저 read-only로 확인한다. 기존 경로가 하나라도 있으면 중단한다.
- Clone은 승인된 workspace에 새로 만들고 PR #63 exact SHA로 detached HEAD checkout한다.
- Clone 내부 `.venv`만 사용한다. 실행 PC에서 Python 3.13.15가 실제 사용 가능할 때만 사용한다.
- 가상환경에만 `python -m pip install -e ".[test]"`를 설치한다. 전역 Python/PATH/다른 프로젝트는 변경하지 않는다.
- `python --version`, pip version, `pip check`, harness import preflight까지 확인한다.
- TEMP/TMP는 해당 실행용 자식 PowerShell 프로세스 안에서만 승인된 evidence 폴더로 설정한다. 사용자/시스템 환경변수를 영구 변경하지 않는다.

**실행 시 모든 Gate 필수 — 하나라도 실패하면 Capture 금지:**
1. 실행 당일 KRX 공식 거래일 및 정규장 여부와 실제 KST 시각 09:05–09:10 확인.
2. `KIWOOM_APP_KEY`, `KIWOOM_APP_SECRET`의 존재 여부만 확인. 값은 화면·콘솔·로그에 절대 출력하지 않는다.
3. 승인 저장 경로 및 모든 하위 대상이 비어 있고 새로 생성 가능함을 확인.
4. Clone HEAD exact match, baseline ancestry, 허용 파일 scope, `git status --porcelain --untracked-files=all` clean을 확인.
5. Python/venv/dependencies/import preflight 성공.
6. harness fail-fast preflight 통과 시에만 단 한 번 실행. 실패 시 재시도 금지.

현재 기록상 실제 Clone·.venv·의존성 설치·Production Capture는 아직 수행되지 않았다. 2026-10-30 당시 Desktop Commander가 Offline이었다. 따라서 위 내용은 사전승인 및 설계 기록이며 실행 완료 증거가 아니다.

### Stage 6 / BWU-18 — 새 증거의 Source-Time / Cursor 검증

- Stage 5의 승인된 **새 run-scoped evidence만** 사용한다.
- SQLite URI read-only 및 `query_only` 사용. DB schema/init/write/repair/network/Provider/OAuth/Consumer/Adapter 작업 금지.
- manifest 6개 조합, capture_id, store_sequence, collector_sequence, payload hash/size, 시장·endpoint 매핑, KST timezone timestamp 및 ordering을 점검한다.
- `ka90005`는 raw `cntr_tm` + request date와 normalized source_time의 일치 및 0~300초 범위를 확인한다.
- `ka20001`/`ka10051`은 현재 계약상 MISSING/UNVERIFIED로 유지한다. 전체 6-input gate를 PASS로 둔갑시키지 않는다.
- Stage B 문서는 설계 PASS일 뿐 verifier 구현과 실행은 아직 없다. 실행 가능한 코드는 별도 작업 범위에서 구현·검토해야 하며, 새로운 승인 없는 데이터 접근이나 운영 동작은 금지한다.

### Stage 7 / BWU-19 — 격리 Consumer acceptance

BWU-17 새 증거와 BWU-18 판정 이후에만 검토한다. **별도 명시적 Consumer/runtime 승인 필요.**
- exact reviewed candidate SHA의 새 isolated clone
- loopback 전용의 별도 미사용 포트
- 새 전용 run-scoped DB만 사용
- shared Adapter/OpenAPI+ restart/relogin 금지
- DB hash before/after, process identity, config hash, cursor lineage, REST Snapshot completeness/freshness를 기록
- 승인된 시간·endpoint·duration만 수행. 자동 재시작/재시도 금지.

Stage C 체크리스트는 설계 완료이나 실제 Consumer 실행이나 endpoint 요청은 수행하지 않았다.

### Stage 8 / BWU-20 — KOSPI/KOSDAQ end-to-end acceptance

두 시장 각각에 대해 실제 snapshot 존재, 올바른 시장/endpoint lineage, completeness/readiness, source-time freshness, runtime identity, read-only 및 execution-off를 증명해야 한다. 모든 필수 gate 근거가 확보되기 전에는 Issue #22를 닫거나 Production Recovery를 완료로 선언하지 않는다.

## 9. 다음 새 채팅의 첫 작업

새 채팅은 아래 순서로 시작한다.

1. main 운영지침 4개와 이 V9, Issue #22 및 PR #61~#66 최신 refs/comments를 재조회한다. 문서에 적힌 SHA가 현재도 같은지 확인한다.
2. Issue #22 Stage 4D/4E 및 Stage A–D 완료 기록은 이미 끝난 작업이므로 다시 수행하지 않는다.
3. Stage 5가 예정된 2026-11-02 09:05–09:10 KST 실행을 위해, 로컬 경로·기존 경로 충돌·Python 3.13.15·인증 변수 존재 여부 확인을 포함한 **한 번의 grouped PowerShell preflight/실행 묶음**만 준비한다.
4. 실행 당일의 거래일·시각·credential-presence·exact pin·scope·cleanliness·dependency/import gate 중 하나라도 실패하면 실행하지 않고 결과만 기록한다.
5. 성공/실패 모두 새 증거와 종료 코드를 보존한다. 실패 시 재시도하지 않는다.

## 10. 새 채팅에 복사할 작업 지시문

> AI-Kiwoom-Gateway V9 인계 기준으로 이어서 진행해. 먼저 main의 PROJECT_OPERATING_GUIDE.md, README.md, GATEWAY_OPERATING_MODEL.md, SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md와 Issue #22, PR #61~#66 최신 상태를 확인해.
>
> Operational Stage 4D와 4E, 별도의 Documentation/review Stage A~D는 모두 기록상 완료되어 있으므로 반복하지 마. Issue #22는 아직 OPEN이고 Production Recovery는 NOT PROVEN이다.
>
> 다음은 승인된 Stage 5 / BWU-17이다. 2026-11-02(월) 09:05–09:10 KST, 최대 OAuth 1회, 정확히 6개 read-only Provider 요청, no retry 범위만 사전승인되어 있다. 실행 당일 모든 Gate를 다시 검사해 하나라도 실패하면 실행하지 마.
>
> canonical `D:\chatgpr\AI-Kiwoom-Gateway\`는 절대 수정·정리·검증에 사용하지 말고 승인된 `runtime_data\validation\issue22_bwu17_20261102\` 아래 새 isolated clone과 전용 .venv만 사용해. PR #63 exact HEAD `83c9c7f97f02aebcf8805272fe3d0b09189aebe0`를 detached HEAD로 pin해. Python 3.13.15가 사용 가능할 때만 전용 venv에 의존성을 설치해.
>
> GitHub Actions 금지, main 변경 및 PR 병합/retarget 금지, 공유 Adapter/Consumer lifecycle 및 운영 설정 변경 금지. `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, 300초 Freshness와 수동 로그인 정책을 유지해. Capture manifest PASS를 source-time freshness 또는 end-to-end recovery PASS라고 주장하지 마. 완료·미완료와 증거를 GitHub에 기록하고 다음 큰 작업 단계를 보고해.

## 11. 최종 현재 판정

- Operational Stage 4D: **PASS — 84 tests**
- Operational Stage 4E: **PASS — 183 tests + PowerShell smoke**
- Documentation/review Stage A–D: **COMPLETE**
- Stage 5 / BWU-17: **AUTHORIZED FOR SPECIFIED FUTURE WINDOW — NOT EXECUTED**
- Stage 6 / BWU-18: **DESIGN PASS ONLY — implementation/run pending**
- Stage 7 / BWU-19: **CHECKLIST DESIGN PASS ONLY — separate runtime authorization required**
- Stage 8 / BWU-20: **NOT READY**
- Issue #22: **OPEN**
- Production Recovery: **NOT PROVEN**
- PR #61/#62/#63/#64/#65/#66: **OPEN / DRAFT / UNMERGED**
- main: no new changes by this handoff.
