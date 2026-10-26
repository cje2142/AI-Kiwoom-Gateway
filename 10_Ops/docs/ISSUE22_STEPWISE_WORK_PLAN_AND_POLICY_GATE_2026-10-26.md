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


## 3단계 — 기준 소스와 기존 PR의 오프라인 설계-코드-테스트 매핑 (GitHub 검토 완료, 런타임/실행 검증 미완료)

### 검토 범위와 기준
- Pinned source: `cc4d749c024caf7a659a876cbb8f28470c81b33b`.
- PR #46–#57의 정확한 head/base SHA 및 변경 파일을 GitHub read-only 조회로 확인했다. 신규 PR/코드 변경은 만들지 않았다.
- PR #46–#54 및 #56/#57은 각 지정 base에 대해 commit ancestry가 앞서 있으나, 이는 자동 승인이나 테스트 성공의 증거가 아니다.
- PR #55는 current PR #54 head 대비 base/head가 diverged (2 commits ahead / 2 behind)인 것으로 확인됐다. Retarget/merge 금지; 별도 diff review 필요.
- PR #45는 `main` 기반 문서 검토 초안이며, PR #46–#57 사이 dependency chain은 Draft/open/unmerged 상태다.

### 설계-코드-테스트 매핑
| Concern | Existing candidate evidence | Verified by GitHub source review | Remaining gap / decision |
|---|---|---|---|
| Raw provider source timestamp | Pinned `raw_builder.py`; PR #46 bridge and PR #52 tests | Raw event mapping preserves missing source time as `None` and quality `MISSING`; test asserts `RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP`. | Source-time semantics remain unverified in six real capture rows. Never treat received-age as source freshness or backfill timestamps. |
| 300-second freshness gate | PR #46 `market_rest_bridge.py`; PR #48–#51 supervisor/guard | Candidate poller caps `max_age_seconds` at 300; supervisor uses six passes at 600-second offsets and keeps 300-second maximum; mismatch is not waived. | 600s cadence cannot guarantee age <=300s continuously. Source timestamp/freshness policy and actual cadence/budget must be decided before operation. |
| Database isolation and durable cursor | PR #46 `market_feed_state.py` + unit tests; PR #47 poller lifecycle tests | Sidecar state DB/checkpoint, source identity checks, monotonic cursor, atomic request-attempt ledger and producer lease exist as candidate code. | Restart semantics are at-least-once, not exactly-once; source DB identity/checkpoint pairing and crash-after-ingest semantics require acceptance and Windows validation. |
| Bounded run / request budget / stop | PR #48 supervisor + PR #49–#51 guard hardening/tests | Synthetic run model plans 6 passes × 6 targets = 36 attempts in 3600 seconds; terminal conditions include 429/auth/storage lock/deadline; no retry transition. | OAuth budget, market calendar/session, monitoring owner, stale-window policy and production writer/scheduler are still unapproved or absent. Do not infer live readiness from zero blockers in a synthetic model. |
| Runtime ingest rejection diagnostics | PR #52–#54 | Read-only diagnostics and process-local sanitized counters identify ingest rejection stages; test coverage is extended for false-return reasons. | Counters reset on process restart and cannot retrospectively explain historical `events_rejected=198`. Preserve this as unexplained without per-event evidence. |
| Diagnostic response allowlist | PR #56 | Nested component summaries use a separate allowlist; candidate tests cover sanitization. | Diagnostics only describe the runtime actually executing them; code on a Draft branch does not prove deployment. |
| API-only observation tool | PR #57 | Runner explicitly supports no-capture-DB API-only mode; tests cover the opt-in runner flag/routes. | No live observation is authorized now. Existing historical run only proved its own runtime returned health/capabilities/diagnostics 200, zero events, and snapshot 404; it did not prove upstream root cause or recovery. |
| Test/validation bundle | PR #46–#57 test-bundle docs | Bundle history separates focused synthetic checks from runtime probes and lists bounded requirements. | Previous wrapper defects show need for one actual Windows PowerShell end-to-end run in an isolated, pinned worktree if/when approved; do not use the dirty canonical checkout. |

### PR dependency/status decision
- PR #46–#54 and #56–#57 remain Draft/open/unmerged. These form a dependent series; keep their current refs unchanged while the policy review is pending.
- PR #55 requires special review because it diverges from current PR #54 base/head. Do not retarget or merge automatically.
- Existing local status at `D:\\chatgpr\\AI-Kiwoom-Gateway` remains: branch `tooling/safe-offline-local-validation-20261014`, HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`, 1 tracked dirty line, 3,162 untracked files. Preserve them and do not run tests in this checkout.
- No GitHub Actions were invoked. No local command was run for this stage.

### 3단계 판정
**PARTIAL — GitHub source/ref and design mapping complete; Windows end-to-end validation and policy approval outstanding.**
The review narrows concrete gaps but does not prove Production readiness, live-feed recovery, or the root cause of Consumer snapshot 404.

### 다음 단계
1. Keep policy rows pending until explicitly accepted/rejected/deferred by the policy owner.
2. On GitHub only, inspect PR #55 divergence and related approval-packet content against current PR #54 and #56; record whether the packet is stale or requires a new review copy. Do not retarget PRs.
3. After policy and scope review, prepare one consolidated local validation command for a separate isolated worktree pinned to the selected exact SHA. Do not fetch/checkout/reset or test in the existing canonical checkout; do not include runtime GETs unless separately authorized.
4. Continue to prohibit Production calls, OAuth, Consumer/Poller lifecycle, config changes, main edits, merges, GitHub Actions, and any recovery declaration.



## 4단계 — 정책 결정표 준비 (기록 양식 완료, 운영자 승인 대기)

- 정책 초안에 P1–P10 결정표를 추가했다. 모든 행은 `PENDING` 상태이며, 이 문서는 정책 승인이나 실행 권한이 아니다.
- 각 행에는 `ACCEPT / REJECT / DEFER`, 근거/증거, 책임자, 수치와 단위(해당 시), 승인 시각을 기록해야 한다.
- `DEFER` 또는 미기재는 기존 fail-closed 동작을 유지한다. 권고안을 자동 승인으로 해석하지 않는다.
- 정책 기록이 완성되기 전에는 코드 구현, local tests, runtime re-validation으로 진행하지 않는다. GitHub에서 가능한 읽기 전용 ref/document 검토만 진행한다.


## 현재 다음 작업
1. GitHub-only 단계 계획, 정책 권고표 및 PR #55 기록의 검토를 완료했다. 정책 판단은 아직 미승인이다.
2. **다음 필수 게이트:** 정책 소유자가 P1–P10 각각에 대해 `ACCEPT / REJECT / DEFER`, 근거, 책임자, 승인 시각을 제공한다. 이 정보 없이는 설정·코드·운영 검증 단계로 진행하지 않는다.
3. 정책 결정이 제출되면 항목별 결정 기록을 GitHub 문서에 반영하고, 승인된 결정에 맞춰 오프라인 설계/테스트 매핑을 갱신한다.
4. 로컬 검증 필요성이 확정된 경우에만 별도 격리 위치에서 read-only preflight와 offline tests를 하나의 PowerShell 묶음으로 제공한다. `D:\\chatgpr\\AI-Kiwoom-Gateway`의 현재 branch/HEAD/dirty/untracked 상태는 그대로 보존한다.
5. Production API/OAuth calls, Consumer/Poller lifecycle, freshness/config changes, main edits/resets, PR merges, GitHub Actions, and recovery declaration remain prohibited without separate explicit approval.

## 5단계 — 후속 GitHub-only refs/승인 패킷 검토 (2026-10-26 KST)

### 수행 및 증거
- Re-read handoff, P1–P10 policy worksheet, this plan, and PR #55 approval-packet document.
- Read-only fetched current PR metadata and ran exact commit comparisons. No PR base/head refs were changed.
- PR #54 head: `2ddd5350c58adc72b7f4c9b637426890649746d6`, Draft/Open/Unmerged.
- PR #55 head: `4ea0d9a126784c4f10d795d527b4804dc726b229`, base `2ddd5350c58adc72b7f4c9b637426890649746d6`, Draft/Open/Unmerged. Compare returns `diverged`, 2 ahead / 2 behind; the only changed file is the historical runtime-observation approval packet. Do not retarget or treat it as current authorization.
- PR #56 head: `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`, base `2ddd5350c58adc72b7f4c9b637426890649746d6`, Draft/Open/Unmerged. Compare returns 4 ahead / 0 behind with the previously reviewed three-file scope. Retain existing exact-head operator result: 142 passed, 1 warning, exit 0; no rerun.
- Latest Issue #22 comments contain no policy-owner decision for P1–P10.

### Documentation update
- Updated `10_Ops/docs/ISSUE22_RUNTIME_APPROVAL_PACKET_DIVERGENCE_REVIEW_2026-10-26.md` with the post-review refs and the decision to keep PR #55 as historical proposal only.
- Review-note commit: `9d7c7be78f97dd7a10e664ca8d91f9e9b110d6d8`.
- Posted and re-fetched an Issue #22 comment recording the same findings and next gate: comment ID `6414595693`.
- This follow-up used GitHub-only reads and documentation writes on the documentation branch. No local command was run.

### Gate / next action
**Status: PARTIAL — ref comparison and recording complete; policy-owner decision still blocks implementation.**

Next required input is ACCEPT / REJECT / DEFER for each P1–P10, with rationale/evidence, owner, applicable numeric parameters/units, stop behavior, and approval timestamp. Until then, do not implement, change config, run local tests, or run runtime probes. Do not repeat the prior five loopback GETs merely to show progress; existing evidence says the prior bounded authorization was consumed and the source-time/freshness audit remains failed.

If Windows validation is later justified after policy decisions, prepare one complete PowerShell block using a separate isolated worktree pinned to the selected SHA; preserve `D:\\chatgpr\\AI-Kiwoom-Gateway`, its existing one tracked change, and 3,162 untracked files. No GitHub Actions, `main` edits, PR retarget/merge, Production/OAuth calls, Consumer/Poller lifecycle, configuration/DB changes, source-time backfill, or recovery declaration.

## 6단계 — 정책 인터뷰 P1–P10 완료 및 후속 게이트 (2026-10-27 KST)

### P10 결정과 최종 정책 상태
- 사용자가 “추천대로 작업 진행”하도록 지시하여, 마지막 인터뷰 P10에 추천안 A를 적용했다. 결정은 **운영 복구를 선언하지 않고 `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`를 유지하며, 별도 승인된 신선한 증거가 모든 게이트를 통과할 때만 복구를 재검토한다**는 정책이다.
- P10 기록 시각: `2026-10-27T08:36:59+09:00`.
- 정책 문서 commit: `8b0858dca9f08bd615cbd48759191f0a822bee7e`.
- 정책 문서 재조회에서 정식 P1–P10 모두 결정 기록이 있는 것을 확인했다. P1–P9는 사용자가 인터뷰에서 A를 선택했고, P10은 “추천대로”라는 명시 지시에 따라 권고안 A를 채택했다.
- 이 결정은 **정책 결정 완료**를 뜻할 뿐, 실제 운영 복구 선언, Production/OAuth 호출 허가, Consumer/Poller 시작 권한, 코드 또는 설정 변경 승인이 아니다.

### 종합 정책 의미
1. 원본 `source_time` 누락/미검증은 `UNVERIFIED/BLOCKED`로 유지하며 수신·캡처·요청·감사 시각으로 대체하지 않는다.
2. 시장 최신성은 검증된 provider source_time으로 판정하고 receive/capture age는 전송 진단으로 분리한다.
3. 기존 300초 최신성 게이트를 유지한다. 600초 cadence를 최신성 보장으로 간주하지 않는다.
4. 근거가 확보되기 전에는 수집 주기·요청 한도를 바꾸지 않는다. API별 제한, OAuth/token 예산 및 처리 지연을 문서화한 뒤 별도 결정한다.
5. 장 운영/휴장 상태를 데이터 품질과 분리하고 stale/unverified 데이터가 실행 가능 판정을 통과하지 못하게 한다.
6. timestamp mapping, timezone, clock source 및 skew tolerance가 증거로 확인되기 전까지 fail-closed를 유지한다. 숫자 허용 오차를 임의로 만들지 않는다.
7. 정확한 DB 절대 경로와 파일/인스턴스 identity를 입증한다. 불일치하면 중단하고 기존 DB를 교체/초기화/마이그레이션하지 않는다.
8. 체크포인트는 검증된 이벤트가 commit된 후에만 전진시킨다. 실패 시 마지막 정상 체크포인트를 유지하고 at-least-once replay/crash boundaries를 검증한다. exactly-once는 증명 없이는 주장하지 않는다.
9. endpoint allowlist, 요청/token 상한, deadline, retry policy, unique output path 및 stop conditions의 별도 승인 전까지 Production/provider/OAuth 호출은 금지한다. 이 정책 인터뷰 결과는 실행 승인이 아니다.
10. 복구는 별도 승인된 최신 증거가 source-time, freshness, session, persistence/checkpoint 및 stop-rule 게이트를 모두 통과해야 검토할 수 있다. 오프라인/synthetic PASS만으로 복구를 선언하지 않는다.

### 기록 및 검증
- 정책 워크시트의 최종 저장본을 다시 읽어 P10 canonical row와 primary recovery-declaration row가 ACCEPT이고, P1–P10 요약에 정책 인터뷰가 완료된 것으로 표시되는 것을 확인했다.
- 기존 condensed worksheet의 legacy 번호 중복은 canonical P5–P10의 별칭임을 명시했다. P9의 요청 예산/stop-rule 별도 행은 canonical P9에 대응한다. 이는 추가 승인이나 새로운 정책을 만들지 않는다.
- 이번 단계에서 로컬 명령이나 테스트는 실행하지 않았다.

### 다음 작업 권고 (GitHub-only 우선)
1. Accepted P1–P10 정책을 pinned source `cc4d749c024caf7a659a876cbb8f28470c81b33b` 및 관련 PR #46–#57 후보에 대조하는 **최종 오프라인 설계-코드-테스트 매핑**을 GitHub에서 먼저 작성한다. 각 규칙을 기존 구현/테스트/미해결 증거에 매핑하고 필요한 최소 격차만 제시한다. 새 기능 PR을 진행 상황 표시 목적으로 만들지 않는다.
2. 매핑 검토가 끝난 뒤에만 Windows PowerShell 오프라인 검증의 필요성과 정확한 대상 SHA를 확정한다. 필요 시 모든 preflight와 오프라인 테스트를 단 하나의 PowerShell 명령 묶음으로 제공하며, 별도 격리 worktree를 사용한다.
3. 정책 동의만으로는 runtime probe를 수행하지 않는다. Producer/Consumer lifecycle, Production/OAuth, DB/config write, GitHub Actions, main 변경, PR retarget/merge는 별도 권한 없이는 계속 금지한다.

**현재 판정: 정책 인터뷰 P1–P10 기록 완료 / 구현·Windows 통합 검증 미완료 / 운영 복구 미입증.** Issue #22는 OPEN을 유지한다. 기존 canonical local checkout `D:\\chatgpr\\AI-Kiwoom-Gateway`의 기록된 branch/HEAD, tracked change 1개와 untracked 3,162개를 보존하고 로컬에서 직접 테스트하지 않는다.

(이전 섹션의 “정책 소유자 결정 대기”는 2026-10-26 시점의 기록이며, 이 6단계가 2026-10-27 인터뷰 완료 상태를 덮어쓰지 않고 후속 상태로 정정한다.)

## 7단계 — 승인된 P1–P10 정책의 GitHub-only 설계-코드-테스트 매핑 (2026-10-27 KST)

### 검토 기준과 범위
- Pinned baseline: `cc4d749c024caf7a659a876cbb8f28470c81b33b`.
- Candidate refs read-only inspected: PR #46 HEAD `be356a3c885526e82c50d04d0002de339126bf99`; PR #47 HEAD `8f964c733f4a9ed53458006256ac8a58523c0113`; PR #51 HEAD `27e7d2cac11ffaeb123c62f031fff922c2ac9f2a`; PR #53 HEAD `0bfae4f62baaf96134619878a8978697e0a86ab0`; PR #56 HEAD `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`; PR #57 HEAD `4fedf5ae0f31824c2015cac4400dcec65c3c9df5`.
- Compared filenames and read source/test content at the stated refs. No code/test execution, PR ref changes, new feature PR, or production request was made.

### Policy-to-code/test crosswalk

| Canonical policy | Existing candidate implementation/tests reviewed | Status from source review | Remaining gap / acceptance boundary |
|---|---|---|---|
| P1 source_time missing | PR #56 `test_market_rest_bridge.py` test `test_capture_preserves_missing_source_time`: asserts `source_time is None`, quality `MISSING`, age basis `RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP`. PR #46 bridge preserves source-time verification as pending. | Partial; missing value is preserved, not fabricated. | The bridge still gates ingestion using `received_at` age. A fresh receive timestamp can pass while provider source_time remains missing. Must prevent market-decision eligibility from passing under P1/P2 until validated source-time mapping is implemented and tested. |
| P2 market freshness basis | PR #46 bridge reports `freshness_basis=RECEIVED_AT_AGE_ONLY` and `source_verification=PENDING_DIRECT_RUNTIME`; test file verifies the receive-only basis. | **Not compliant with accepted decision for executable freshness.** | Make the distinction explicit in implementation and test: receive age may be transport diagnostic only; missing/unverified source time must remain blocked for market freshness/executable decisions. |
| P3 300-second gate | PR #46 bridge enforces max age no greater than 300 seconds; PR #51 supervisor retains a 300-second ceiling and a non-waivable `CADENCE_EXCEEDS_FRESHNESS_LIMIT` blocker. | Static fail-closed shape present. | Must retain the block while cadence/source-time evidence is unresolved; no relaxed gate/config change. Current grouped audit still fails freshness. |
| P4 cadence vs freshness | PR #51 pure supervisor model defines 600s cadence, 300s maximum age, six passes, 36 market requests per 3600s run. Tests assert these constants and blockers; module explicitly has no scheduler/provider/token I/O. | Policy guard exists; it is a synthetic model only. | It correctly blocks the 600s/300s incompatibility. No new cadence can be selected until actual endpoint limits, OAuth/token budget, cycle cost, processing delay and margin are evidenced and approved. |
| P5 session/holiday and quality | PR #51 Production gate requires verified official market calendar, approved operating window, accepted stale-window behavior and confirmed monitoring owner. | Evidence checklist exists; no live calendar/owner evidence supplied. | Keep session state separate from quality. Actual approved calendar/window values and operational ownership remain unresolved; no stale/unverified executable pass. |
| P6 timestamp/timezone/clock | Reviewed bridge validates awareness of `received_at`; missing provider `source_time` remains marked missing. | Incomplete for accepted policy. | No proven provider source-time mapping, timezone contract, clock-source evidence or approved skew tolerance. Do not invent tolerance or treat received_at as source time. |
| P7 database identity/path | PR #46 bridge resolves the source DB path and opens it read-only; source identity includes resolved path plus filesystem device/inode. State store rejects using the same path for source and checkpoint. | Candidate safeguards present. | No evidence binds the real intended local/Production DB to a specific verified identity. Any isolated Windows validation must report exact resolved path/identity and stop on mismatch; never replace/reset DB. |
| P8 durable checkpoint/replay | PR #46 state store provides monotonic cursor and source identity checks; PR #47 synthetic tests cover WAL visibility, reconstruction/restart, and durable checkpoint. Bridge labels behavior at-least-once and stops if checkpoint persistence fails. | Core at-least-once candidate and synthetic tests exist. | Bridge advances cursor in a `finally` path after successful ingest **or explicit rejection**. Before relying on that behavior, map rejection/quarantine semantics to policy and test that a failed/uncertain write never skips a row. Do not claim exactly-once. |
| P9 request/OAuth budget and stop rules | PR #46 sidecar request-attempt ledger/producer lease; PR #51 pure guard covers unset/unapproved OAuth budget, calendar/window, cadence, and fatal outcomes (429/auth/storage lock/ledger/deadline); tests cover guard branches. | Fail-closed design shape exists; no approved numeric live budget. | Supervisor is not a live scheduler/token handler, and runtime-call authorization remains separate. No provider/Production/OAuth calls until a separate bounded authorization and exact limits are approved. |
| P10 recovery declaration | Prior audit and runtime records; this policy is now ACCEPTED as a rule to keep recovery undeclared until every gate passes. | Rule recorded; recovery itself remains **NOT DECLARED**. | Six captured rows still lack verified source_time; latest freshness audit failed; prior snapshots were absent/404 in that runtime. No recovery claim from synthetic test, normalization, SQLite quick-check, or API health alone. |

### API-only diagnostics candidate (PR #56/#57)
- PR #56 sanitizes nested diagnostic component status through allowlisted component names and bounded vocabularies; its exact-head offline result remains the previously recorded **142 passed, 1 warning, exit 0**. No rerun was performed.
- PR #57 runner supports a localhost-only API-only mode with no market capture DB, and its tests check that adapter bridge tasks are not scheduled in that mode. The mode is a diagnostics runner candidate, not evidence of which code a live Consumer is running, and does not itself restore missing snapshots.
- PR #55 remains a historical packet with a divergent base/head comparison; it is not current live-observation authorization.

### Mapping result / minimum verified blockers
**PARTIAL — mapping complete for reviewed refs; live/integrated validation not performed.**
1. **Primary technical blocker:** accepted P1/P2 require source-time validity for market freshness, while the candidate bridge uses `RECEIVED_AT_AGE_ONLY`. Missing `source_time` is preserved but does not yet prove that executable market freshness is blocked on that fact.
2. **Policy gates still block operation:** the 600s/300s cadence conflict, missing verified official session/calendar and operating-window evidence, unapproved OAuth/request budget, and no separate runtime authorization.
3. **Restart nuance to test:** cursor advances after explicit rejection as well as successful ingestion. Confirm accepted quarantine/drop semantics and prove checkpoint-write failures or uncertain writes cannot silently skip required data.
4. **Runtime root cause remains unproven:** PR branches are unmerged; API-only diagnostics describe only the actual process observed. Historical `events_rejected=198` remains unexplained without retained per-event evidence.

### Next step
Recommended next action is one **grouped Windows PowerShell offline validation** against a fresh isolated clone/worktree pinned to PR #57 HEAD `4fedf5ae0f31824c2015cac4400dcec65c3c9df5`, after confirming PR dependency ancestry and scope. The single bundle should run read-only preflight, source/test mapping checks, relevant focused tests, diff whitespace/scope checks, and preserve exit codes/logs in a unique folder under `D:\\chatgpr`. It must not use or alter the canonical checkout, run GitHub Actions, perform HTTP probes, issue provider/OAuth calls, access Production DB contents, change configuration, or start/stop services.

The operator will execute the bundle locally. Do not present it as already run; await the operator output before judging its result. Keep Issue #22 OPEN and recovery `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`.
