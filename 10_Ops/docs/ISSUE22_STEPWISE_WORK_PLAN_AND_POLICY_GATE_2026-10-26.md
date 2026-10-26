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
- 로컬 지정 경로/branch/HEAD/dirty 상태는 1단계 확인에서 기록했다. 지정 checkout은 검토 기준 소스 및 main과 다르고 tracked/untracked 변경이 있으므로 그대로 보존한다.
- 기존 DB/log/output, canonical checkout, main 및 PR은 변경하지 않는다.
- 완료 증거: Issue comments #6406441619, #6406464328, #6406483939, #6411702729, #6411757180, #6411843325.

### 1단계 — 로컬 경로 및 증거 위치 확인 (완료, 2026-10-26)
수정 없는 PowerShell 상태 확인을 실행해 지정 경로와 기존 증거를 확인했다.
- Repo: `D:\chatgpr\AI-Kiwoom-Gateway`
- Local branch: `tooling/safe-offline-local-validation-20261014`
- Local HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f` (`test: add stock symbol launcher regression coverage`, 2026-10-15)
- Working state summary: tracked dirty lines = 1; untracked file count = 3,162. Untracked path names were not enumerated and must be preserved.
- Required-file check: `raw_builder.py`, `schema_v0.1.sql`, and `run_consumer_api.py` exist in the local checkout; `04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py` is absent at this checkout.
- GitHub source verification: `market_rest_bridge.py` exists at reviewed source commit `cc4d749c024caf7a659a876cbb8f28470c81b33b` (blob `4114662d8a9710a722aff8b6dbc66c7225c17495`) and on `main`; it is absent from the `consumer` directory at local HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`. Comparison of `main` against that local HEAD reports divergent history (157 commits ahead / 14 behind for the local commit relative to main); do not reconcile by checkout/reset.
- Evidence folders and all seven named core files in the capture, post-capture review, and grouped audit directories exist. Latest grouped audit remains `OFFLINE_POLICY_AUDIT_FAIL`, `FAIL_OR_UNAVAILABLE`, freshness gate 300 seconds, recovery `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`.
- Prohibited actions not taken: fetch/checkout/reset/clean, file changes/deletion, process lifecycle, provider/API calls, or GitHub Actions.
- Completion criterion met: local path, branch/HEAD, dirty/untracked counts, required-source presence, evidence presence, and gate statuses recorded. The checkout is not a trusted current implementation baseline; preserve it as-is.

### 2단계 — 정책 권고안 작성 및 승인 게이트 (권고안 작성 완료, 운영자 승인 대기)
권고 방향은 fail-closed 유지, 기존 300초 기준 유지, 근거 없는 timestamp 대체 금지, cadence/limits 검토 전 운영 전환 금지다.
1. source_time 누락/비정상 시 BLOCKED/UNVERIFIED 유지. 요청/수신/캡처 완료/감사 시각으로 대체하지 않는다.
2. 300초 freshness gate를 유지하고, 검증된 provider source_time을 실제 의사결정 시점에서 평가한다. receive/capture age는 transport 진단 지표로 분리한다.
3. 기존 600초 cadence는 300초 최대 경과 보장과 양립하지 않으므로 신선 상태로 간주하지 않는다. 새 cadence는 endpoint 제한, 총 요청·OAuth 예산, 처리 지연 및 여유 시간을 근거로 제안하되, 명시 승인 전에는 값을 변경하지 않는다.
4. session/holiday state, clock/timezone/future-time tolerance, DB identity/path, durable cursor/checkpoint와 replay, retry/stop rules의 계약을 증거 기반으로 정의한다.
5. Recovery는 `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED` 유지. 새 Production/OAuth 검증은 별도 승인 전 금지.
- 관련 초안: `10_Ops/docs/ISSUE22_FRESHNESS_SOURCE_TIME_POLICY_DECISION_DRAFT_2026-10-26.md`.
- 모든 권고는 **미승인 제안**이며, 공식 설정이나 코드를 변경하지 않는다.
- 완료 기준: 정책 소유자가 각 항목을 accept/reject/defer로 기록하고 근거, 책임자, 검증 증거 및 승인 시각을 남긴다. 승인 전 구현/운영 전환 금지.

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
1. 정책 권고 초안 작성 완료. 상태는 OWNER REVIEW PENDING이며 승인된 정책이나 설정 변경은 없다.
2. 정책 소유자가 초안의 각 결정을 accept/reject/defer로 기록한 후, 승인된 항목만 기준 소스 커밋과 기존 PR 후보에 대해 GitHub-only 코드/테스트 매핑으로 연결한다.
3. 로컬 검증이 꼭 필요하다는 구체적 근거가 생기면, 모든 read-only preflight와 offline test를 단일 PowerShell 묶음으로 제공한다. canonical checkout과 3,162개 미추적 파일을 보존하며, 새 출력 경로를 사용한다.
4. Production API/OAuth 호출, Consumer/Poller lifecycle, gate 설정 변경, main 수정/초기화, PR 병합 및 GitHub Actions는 별도 승인 없이는 금지한다.
