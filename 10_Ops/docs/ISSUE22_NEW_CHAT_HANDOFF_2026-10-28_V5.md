# AI-Kiwoom-Gateway — 새 채팅 인계/백업 V5 (2026-10-28 KST)

Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Issue #22: **OPEN**  
Project status: **BWU-06 설계 완료(문서 작업 한정); E1 BLOCKED / UNKNOWN; 실제 복구 NOT PROVEN**  
Execution policy: GitHub-first, 한 번에 큰 작업 하나, 결과를 기록하고 fetch-back 검증. GitHub Actions 사용 금지.

## 1. 새 채팅에서 바로 이어갈 현재 결론

가장 최근 완료 단계는 **BWU-06 — Minimum Evidence / Recovery Design V1**의 GitHub-only 설계 및 기록이다. 다음은 **BWU-06B — 기존 보존된 시작/배포 신원 증거를 읽기 전용으로 목록화하는 방안 준비**다.

BWU-06B의 로컬 실행은 아직 **승인되지 않았다**. 새 채팅에서 일반적인 “계속 진행”을 런타임 작업 승인으로 해석하지 않는다. 먼저 단일 묶음 PowerShell 명령을 설계하고, 명령 범위와 영향을 설명한 뒤 별도 명시 승인을 받는다. 승인 전에는 명령 실행을 요청하거나 증거 수집을 반복하지 않는다.

핵심 판정:
- BWU-05G-R 기존 JSON 보고서 검토: 완료. 수집 상태는 `PARTIAL_WITH_RECORDED_ERRORS`.
- BWU-05H 증거 재판정: 완료. **E1 SOURCE IDENTITY = BLOCKED / UNKNOWN**.
- BWU-06 설계: GitHub-only 문서 설계 완료. **근본 원인 및 복구 성공은 입증되지 않음**.
- BWU-07 E1–E12 통합 판정: 차단 상태.
- BWU-08 최종 인수 및 Issue 처분: 준비되지 않음.
- Issue #22는 계속 OPEN.

## 2. 중요 증거와 BWU-05G-R 세부 결과

기존 보고서 경로:
`%TEMP%\\AI-Kiwoom-Gateway-BWU05GR-20261028-195218\\evidence.json`

보고서 SHA-256:
`AB63746B9F8405703923E3E8424D77B76D4E0FED53AFC811648F3DCB5AEC7E24`

보고서 재열람 결과 해시가 이전 콘솔 값과 일치했다.
- `collection_status=PARTIAL_WITH_RECORDED_ERRORS`
- `recorded_issue_count=4`
- 인벤토리 9개 항목
- Git metadata `PASS`
- bounded identity-marker 결과 0개

행별 관찰:
- `PID_RECORD`: metadata/hash/JSON parse PASS; SHA-256 `3D34DC4F6A0184447F4564284AB8CF658CF7851E9F4042C8771FF88E662449DC`.
- `STARTUP_STDOUT`, `STARTUP_STDERR`: metadata PASS, bounded log scan PASS, 해시 모두 `WriteErrorException`으로 FAILED; 두 로그의 SHA-256은 기록되지 않음.
- `OPS_CONFIG`: hash/JSON parse PASS; SHA-256 `DF16C5EB5E1610346194F2AE9DB2D07100A4BE7BB39F04AE426B6D529F63642F`.
- `CONSUMER_RUNNER`: SHA-256 `9A8F4FC42206913A301E4BFAF4B0217FE10E6282FF50B3A7D4C127C92005184B`.
- `CONSUMER_APP`: SHA-256 `88555C52D01A691D79F43B48EA692D6EA9A5DDA2559EDFC212D96064AB51D56A`.
- `MARKET_REST_BRIDGE`: `NOT_FOUND_OR_NOT_VISIBLE`, hash not attempted.
- `OPS_START_SCRIPT`: SHA-256 `5759E92C2BC68E4791FCE2BD15F1871B27ED4723CF036A1C0B0281662CAA0E47`.
- `OPS_CONTROLLED_ACTION`: SHA-256 `D25A2A9EC14F837CAF6C447A7CEE250F6AF99E195E5B4B7BB5D3E207F83E22D4`.

주의:
- 보고서가 표시한 오류 4개의 정확한 항목별 매핑은 명시적으로 확인되지 않았다. 추정해 매핑하지 않는다.
- 로그 스캔 0개 마커는 제한된 검색 범위에서 발견되지 않았다는 뜻뿐이다.
- 현재 디스크 파일 해시, PID JSON, Git metadata는 PID 4116이 시작할 당시 실제 로드한 Python 모듈/릴리스와 활성 설정을 입증하지 못한다.
- `MARKET_REST_BRIDGE` 경로 미발견만으로 실행 프로세스에서 해당 모듈이 없었다고 단정하지 않는다.
- PID 4116의 기록된 시작 시각: `2026-10-28T08:37:30.5997923+00:00`.

## 3. 제한된 5회 GET 관찰 — 승인 소진, 재실행 금지

2026-10-28 19:06 KST 관찰에서 listener PID 4116과 launcher fingerprint preflight가 통과했고 정확히 5개 GET만 실행됐다. **이 1회성 권한은 소진되었으며 어떤 경로에도 다시 요청하지 않는다.**

1. `GET /health` → 200, `READY_NO_DATA`, `read_only=true`, `execution_enabled=false`.
2. `GET /v1/capabilities` → 200, snapshot 기능을 선언했으나 실제 데이터 존재/신선도 증거는 아님.
3. `GET /v1/diagnostics/market-ingest` → 404 `Not Found`.
4. `GET /v1/markets/KOSPI/snapshot` → 404 `market snapshot not found`.
5. `GET /v1/markets/KOSDAQ/snapshot` → 404 `market snapshot not found`.

리뷰된 tracking-branch source의 diagnostics route는 poller/ingestor 미구성 시 200 `DISABLED` 계약과 달라서 source/route mismatch 가설은 가능하지만 아직 입증되지 않았다. 두 snapshot 404는 당시 snapshot을 반환하지 않았음을 보여줄 뿐 원인은 확정하지 않는다.

## 4. E1–E12 현황

- E1 Runtime source/config identity: **BLOCKED / UNKNOWN**.
- E2 Safe execution posture: **PARTIAL** — health 응답은 read-only/execution disabled를 표시했지만 활성 config 및 주문 권한/캡처 상태는 독립적으로 입증되지 않음.
- E3 bounded runtime observation: **PASS only for the approved five-GET procedure**; 복구 증거는 아님.
- E4 diagnostics endpoint contract: **FAIL at observation** (404); root cause 미확정.
- E5 KOSPI snapshot: **BLOCKED** (404, completeness/timestamp 미입증).
- E6 KOSDAQ snapshot: **BLOCKED** (404, completeness/timestamp 미입증).
- E7 input DB provenance/path/cursor: **BLOCKED**.
- E8 freshness/cadence: **BLOCKED**; 300초 freshness ceiling 유지. 기록된 600초 cadence는 호환되지 않음. 240초는 미승인 제안.
- E9 persistence/manifest/sequence: **NOT RUN / NOT PROVEN**.
- E10 rejection accounting: **PARTIAL**; 과거 `events_rejected=198`는 원본 이벤트별 증거 없이는 원인 미확정.
- E11 operational budgets/stop controls/monitoring: **BLOCKED**.
- E12 canonical checkout before/after integrity packet: **PARTIAL**.

복구 PASS는 추론으로 선언하지 않는다. BWU-07에 진입하기 전에 해당 수용 기준에 필요한 E1–E12 증거를 각각 확보해야 한다.

## 5. BWU-06 설계 결정 및 다음 단계 BWU-06B

설계 기록:
[ISSUE22_BWU06_MINIMUM_EVIDENCE_RECOVERY_DESIGN_2026-10-28_V1.md](ISSUE22_BWU06_MINIMUM_EVIDENCE_RECOVERY_DESIGN_2026-10-28_V1.md)

BWU-06B의 목표는 **이미 보존된 동시점 startup/deployment identity artifact**가 있는지, 승인된 위치에서 읽기 전용으로 한 번 목록화하는 것이다. 허용 후보는 프로세스 PID/시작 시각, 불변 source/release SHA, app/runner/bridge identity, effective config hash 및 안전 플래그를 같은 프로세스 시작에 연결하는 manifest/attestation이다.

향후 단일 그룹 로컬 실행은 승인 후 아래 경로를 기준으로 준비한다.
`D:\\chatgpr\\AI-Kiwoom-Gateway`

범위는 미리 승인된 프로젝트/증거 위치의 후보 파일명, 존재 여부, 크기, 수정 시각, 해시 및 안전한 allowlist 신원 필드로 제한한다. 로그·설정 전체 출력이나 secret 출력은 금지한다. DB 내용, HTTP, 프로세스 메모리/핸들, debugger, 설정·프로세스 변경, lock bypass, 서비스 시작/재시작은 포함하지 않는다. 기존 BWU-05G-R을 반복하지 않는다.

유효한 동시점 manifest가 없으면 그 결과를 기록하고 중단한다. 그 경우 E1은 계속 BLOCKED로 두고, 새 startup attestation 또는 controlled restart를 제안할지 별도의 설계·승인 결정을 요청한다. 현 설계는 코드 변경이나 재시작을 승인하지 않는다.

## 6. 변하지 않는 운영/저장소 가드레일

- GitHub 우선, 한 번에 큰 작업 하나 완료 → 증거 기록 → GitHub fetch-back → 상태/다음 단계 보고.
- 추적 문서는 `docs/issue22-stepwise-plan-20261026`에서만 수정한다. `main` 변경 금지.
- GitHub Actions 금지.
- PR merge, retarget, 상태 변경 또는 branch cleanup 금지.
- Issue #22를 복구 PASS 전까지 OPEN으로 유지한다.
- 5개 GET 권한은 소진: HTTP 재요청 금지.
- DB 내용 열람/복사/dump 금지, provider/OAuth 호출 금지, capture 활성화 금지, 거래 금지.
- 프로세스 메모리/핸들/디버거 검사, 서비스 start/stop/restart, 설정 변경, lock bypass 금지.
- 로컬 파일·로그·run directory·untracked files를 지우거나 reset하지 않는다.
- P1–P10 공식 규칙 그대로 유지. `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false` 유지, capture는 비활성 상태를 유지한다. 300초 freshness ceiling을 변경하지 않는다.
- 로컬 실행은 각 신규 범위에 대해 별도 명시 승인을 받은 뒤, 큰 작업별로 한 번의 그룹 실행으로 최소화한다.

## 7. 참조 링크 및 GitHub 기록

- Issue #22: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22
- Issue comment — BWU-05G-R report read-back: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6467167073
- Issue comment — BWU-06 design status: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6467265090
- Work ledger: [ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md](ISSUE22_BIG_WORK_UNIT_LEDGER_2026-10-27_V1.md)
- Previous handoff: [ISSUE22_NEW_CHAT_HANDOFF_2026-10-28_V4.md](ISSUE22_NEW_CHAT_HANDOFF_2026-10-28_V4.md)
- BWU-05G-R packet: [ISSUE22_BWU05GR_READONLY_LOCAL_EVIDENCE_PACKET_2026-10-28_V1.md](ISSUE22_BWU05GR_READONLY_LOCAL_EVIDENCE_PACKET_2026-10-28_V1.md)

## 8. 다음 채팅의 최초 행동

1. 이 V5 handoff, latest work ledger, BWU-06 design document, Issue #22 latest comments를 GitHub에서 읽어 현재 head를 재확인한다.
2. **BWU-06B 로컬 명령은 아직 실행하지 않는다.** 우선 범위·후보 경로·출력 allowlist·중단 조건을 확정한 명령 초안을 제시하고, 별도의 명시 승인을 기다린다.
3. 승인된 경우에만 지정 경로에서 단일 그룹 로컬 실행을 수행하고, 결과를 증거 기반으로 판정해 ledger/handoff/Issue에 기록한다.
4. E1이 입증되지 않으면 E1 BLOCKED, recovery NOT PROVEN 및 Issue #22 OPEN을 유지한다.
