# AI-Kiwoom-Gateway — Project Continuation Handoff V9

- 기준일: 2026-11-03 (KST)
- 저장소: cje2142/AI-Kiwoom-Gateway
- 기준 브랜치: `main` (이 문서는 별도 문서 브랜치에서 작성; main 변경 없음)
- 지정 로컬 경로: `D:\\chatgpr\\AI-Kiwoom-Gateway`
- 핵심 미해결 이슈: [Issue #22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
- 상태: **PARTIAL — BWU-17 capture/persistence PASS, BWU-18 PASS_LIMITED, all-six-input freshness NOT PROVEN, Consumer recovery NOT PROVEN**
- 이전 인계: [V8 (2026-10-30)](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/handoff-continuation-20261030/01_Docs/KIWOOM_GATEWAY_CONTINUATION_HANDOFF_2026-10-30_V8.md)

## 1. 새 채팅에서 가장 먼저 확인할 기준 문서

작업 시작 시 최신 `main` 기준으로 다음을 다시 읽는다.

1. [PROJECT_OPERATING_GUIDE.md](../PROJECT_OPERATING_GUIDE.md) — 프로젝트 공통 실행·보고 지침
2. [README.md](../README.md) — 프로젝트 목적과 기준 상태
3. [GATEWAY_OPERATING_MODEL.md](../10_Ops/architecture/GATEWAY_OPERATING_MODEL.md) — 프로젝트 소유권과 경계
4. [SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md](SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md) — 공유 Adapter/Consumer runtime 및 lifecycle 규칙
5. 본 문서, [Issue #22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22), 관련 PR #66–#68의 최신 상태와 댓글

공통 운영 지침: 총괄책임자로서 일반 분석·설계·문서·격리 브랜치 작업은 스스로 판단해 진행한다. 사용자에게 이미 확정된 내용을 재질문하거나 같은 작업을 반복하지 않는다. 로컬 작업은 GitHub에서 해결할 수 없을 때만 최소화하여 PowerShell로 묶는다. 검증하지 않은 작업을 완료로 보고하지 않는다.

## 2. 절대 유지할 운영·보안 경계

- GitHub Actions는 추가하거나 실행하지 않는다.
- 사용자 별도 승인 없이 `main` 수정, PR 병합/retarget, Issue 종료, 배포, 운영 설정 활성화, 비가역적 삭제/덮어쓰기를 하지 않는다.
- `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, auto-promotion disabled를 유지한다.
- 공식 market-capture 설정은 default-off 유지. 승인된 one-shot capture와 일반 운영 활성화는 서로 다르다.
- credential 값, token, secret은 GitHub·로그·채팅·문서에 기록하지 않는다. 존재 여부만 비노출 방식으로 확인한다.
- Adapter/OpenAPI+ 공유 세션의 lifecycle 소유자는 Gateway다. 건강한 READY/PRODUCTION/RealtimeRegistered 세션을 재사용한다. Consumer 404만으로 Adapter 재시작/재로그인하지 않는다.
- 장애 복구는 downstream → Consumer → Adapter → OpenAPI+ 순으로 가장 낮은 실패 계층부터 진단한다. lifecycle 변경은 해당 단계의 별도 승인/사전조건을 확인한다.
- localhost-only, 수동 OpenAPI+ 로그인, 중복 실행 방지, 보호 checkpoint(10:00, 11:00, 13:00, 14:00, 15:00, 15:30 KST ±10분)를 유지한다.
- canonical checkout 및 기존 변경 파일·untracked 자료·DB·로그·worktree·run directory를 reset/clean/delete 하지 않는다. 검증은 새 isolated clone에서 exact SHA를 고정한다.

## 3. 프로젝트 소유권

Gateway 소유: 공유 Kiwoom REST/OpenAPI+ 연결·인증 상태 관찰, shared Adapter lifecycle, localhost transport/API, 공통 이벤트 수신/버퍼/정규화 계약, 인프라 진단 및 통제된 복구.

소비 프로젝트 소유:
- AI-Futures-Trading-Master: Futures 전략/리스크/리서치/검증, daily automation/Task Scheduler/runner/산출물.
- AI-Trading-Market-Master: 국내 주식시장 분석, 시장·섹터·종목 feature, readiness/신뢰도 규칙, 저장 및 dashboard.
- 각 Consumer: 자체 symbol/event 선택, persistence, domain freshness/quality/readiness.

Gateway READY, raw callback 수신, parsed event, Consumer ingest, fresh/complete snapshot, decision readiness는 서로 다른 상태다. 어느 하나를 다른 단계의 증거로 확대 해석하지 않는다.

## 4. Issue #22 최신 목적과 현황

목표는 KOSPI/KOSDAQ market snapshot 404 문제를 실제 capture → normalization → quality → Consumer ingest → snapshot 전달로 검증하고 source-time freshness 및 decision eligibility를 입증하는 것이다.

### 4.1 BWU-17 — COMPLETE / PASS (2026-11-02)

PR #67 최종 기록 기준:
- 승인된 capture 창: 2026-11-02 10:00–10:10 KST의 별도 one-shot authorization.
- 정확히 6/6: KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`.
- 모든 요청: HTTP 200, numeric `return_code=0`, raw payload bytes persisted.
- RunRoot: `runtime_data/validation/issue22_bwu17_20261102/evidence/AI-KG-Issue22-FreshInput-Harness-20261102T010153Z-39b11464`.
- Harness self-test: `OFFLINE_SELF_TEST=PASS`; child exit propagation, stdout/stderr 분리, manifest, KRX calendar, 09:30–11:00 경계 및 credential guard 검증.
- No retry.
- 판정 범위는 capture 및 persistence 성공이다. 여섯 입력의 source-time freshness나 Consumer 복구를 증명하지 않는다.

PR #67의 capture window 수정은 09:30:00–11:00:00 KST inclusive를 사용한다. 경계 밖은 차단한다. 기존 09:05–09:10 지침은 폐기되었다. capture 실행은 매번 별도 명시 승인 및 당일 사전조건을 요구하며 PR 자체가 재사용 가능한 운영 승인을 주지 않는다.

### 4.2 BWU-18 — COMPLETE / PASS_LIMITED (2026-11-02)

PR #68 exact tested HEAD:
`1a65acbd910d0d5e8a4dff2b8b3b3313ef42adbc`

구현 및 검증:
- 정확한 여섯 manifest/market/endpoint 조합, strict numeric return code, capture ID/store sequence/session/request context 확인.
- SQLite read-only URI + query_only, payload SHA-256/byte length, aggregate row mapping, offline normalizer replay.
- ka90005는 request date + raw cntr_tm 기반 source-time 산출 및 300초 age gate.
- ka20001/ka10051의 source time MISSING은 UNVERIFIED로 유지.
- synthetic verifier tests 및 실제 승인 BWU-17 RunRoot에 대한 offline verifier 실행 exit 0.
- KOSPI/KOSDAQ ka90005 source age: 각각 116.466초 — PASS.
- cursor lineage / manifest gate PASS.
- DB hash before/after 동일, `database_unchanged=true`.
- 결과: `BWU18_EVIDENCE_AUDIT_PASS_LIMITED`.

**중요한 한계:** ka20001 및 ka10051 source-time gate는 UNVERIFIED. 따라서 `ALL_MARKETS_FRESH_INPUT_GATE=NOT_PROVEN`. received_at, capture_completed_at, normalized_at을 source_time 대신 사용하지 않는다. 300초 최대 freshness 정책을 바꾸지 않는다.

## 5. PR 및 문서 상태 — 2026-11-03 확인

| PR | 목적 | 현재 기록된 상태 |
|---|---|---|
| [#66](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/66) | Consumer start/reconnect의 market-capture 인자 구성 일치 | Draft / Open / Unmerged. exact HEAD `e0f5802682e25ce080706d45b3a021317b31cbb1`; isolated SafeOffline 183 passed, PowerShell argument-builder smoke PASS. capture default-off 유지. |
| [#67](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67) | BWU-17 capture window 09:30–11:00 KST | Draft / Open / Unmerged. exact tested HEAD `970672f78e880e51c73372f63deeb5e422b6446f`; offline self-test PASS. BWU-17 one-shot capture/persistence PASS. |
| [#68](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/68) | BWU-18 source-time/cursor evidence offline verifier | Draft / Open / Unmerged. exact tested HEAD `1a65acbd910d0d5e8a4dff2b8b3b3313ef42adbc`; 3 added files; offline verifier/tests PASS_LIMITED. |
| [#65](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/65) | V8 handoff documentation | Draft / Open / Unmerged; historical handoff. |

PR #66 evidence does not prove live Consumer market-capture delivery or Production Recovery. PR #67/68 evidence does not authorize lifecycle actions, new capture, or PR merge.

## 6. 2026-11-03 credential preflight note

사용자 제공 로컬 PowerShell 결과:
- process-only interactive secure input으로 `KIWOOM_APP_KEY`, `KIWOOM_APP_SECRET` 두 환경변수가 현재 프로세스에 존재함을 확인.
- `persisted=False`; 영구 환경변수/파일 저장 아님.
- 실제 credential 값은 출력·저장하지 않았다.
- OAuth issuance 및 capture는 이 확인 과정에서 실행하지 않았다.
- 저장소 인증 구현 위치로 `kiwoom_issuer.py`, `token_manager.py`, `KiwoomTokenIssuer.issue_token()`, `TokenManager`가 확인됨.

이 결과는 해당 PowerShell 프로세스에서의 credential 전달 준비만 증명한다. OAuth 성공, provider 호출, source freshness, Consumer recovery 증거가 아니다. 새 PowerShell 세션에서는 다시 주입이 필요할 수 있다. credential 값을 채팅/저장소에 요청하거나 기록하지 않는다.

## 7. 남은 작업 — 확정된 순서

1. **BWU-19 BLOCKED / NOT RUN:** BWU-18 결과를 전제로 Consumer 수용 검증의 승인·격리·증거 조건을 검토한다. 실제 Consumer 실행, HTTP, DB, process lifecycle 변경은 별도 승인과 정확한 범위 없이 수행하지 않는다.
2. **BWU-20 NOT READY:** KOSPI와 KOSDAQ 양쪽의 source-time freshness, completeness, decision eligibility, Consumer 전달 및 runtime identity가 모두 증명된 경우에만 E2E acceptance를 판단한다.
3. **Issue #22 유지:** Fresh Input Gate가 NOT_PROVEN인 동안 Issue를 닫지 않는다.
4. 필요한 경우에만 PR #67/#68의 문서/테스트/증거를 재확인한다. 동일 exact SHA에서 이미 통과한 테스트를 이유 없이 재실행하지 않는다.
5. 현재 PR의 merge/retarget/main 반영은 사용자의 별도 승인이 있기 전까지 하지 않는다.

### 다음 실행 판단

가장 먼저 GitHub에서 Issue #22와 PR #66–#68의 최신 상태/댓글을 읽고, main의 프로젝트 운영지침 및 공유 runtime policy가 여전히 동일한지 확인한다. 이후 BWU-19가 문서·소스 검토로 가능한 부분은 GitHub-only로 완료한다. 로컬 검증이 꼭 필요해지면 exact SHA를 pin한 fresh isolated clone과 한 번의 묶음 PowerShell 명령만 사용한다. Production capture/OAuth/HTTP/DB/lifecycle은 기존 결과로부터 권한을 추론하지 않는다.

## 8. 최신 상태에서 유지할 미해결 구분

- BWU-17 capture + persistence: **PASS**
- BWU-18 offline evidence audit: **PASS_LIMITED**
- KOSPI/KOSDAQ ka90005 source-time: **PASS (116.466 sec each at capture observation)**
- ka20001 / ka10051 source-time: **UNVERIFIED**
- All-markets Fresh Input Gate: **NOT PROVEN**
- BWU-19 Consumer acceptance: **BLOCKED / NOT RUN**
- BWU-20 E2E recovery: **NOT READY / NOT PROVEN**
- Issue #22: **OPEN**
- Trading/order execution: **DISABLED / NOT AUTHORIZED**

## 9. 새 채팅 시작용 지시문

아래를 새 채팅 첫 메시지로 사용한다.

> AI-Kiwoom-Gateway 프로젝트를 2026-11-03 V9 인계문서 기준으로 이어서 진행해줘. 먼저 최신 main의 PROJECT_OPERATING_GUIDE.md, README.md, GATEWAY_OPERATING_MODEL.md, SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md와 Issue #22, PR #66–#68 상태/댓글을 확인해. BWU-17은 2026-11-02 capture/persistence PASS, BWU-18은 PASS_LIMITED지만 ka20001/ka10051 source-time이 UNVERIFIED이므로 ALL_MARKETS_FRESH_INPUT_GATE는 NOT_PROVEN이다. BWU-19는 BLOCKED, BWU-20은 NOT READY, Issue #22는 OPEN 상태로 이어가. 이미 exact SHA에서 통과한 검증을 반복하지 말고 GitHub-only로 가능한 문서·소스 검토부터 진행해. 로컬 검증은 불가피할 때만 새 isolated clone에서 exact SHA를 고정해 한 번의 PowerShell 블록으로 수행하고, canonical D:\\chatgpr\\AI-Kiwoom-Gateway와 기존 자료는 절대 정리/reset/삭제하지 마. GitHub Actions 금지, main 수정/PR merge 금지, 별도 승인 없는 OAuth/Provider/Production capture/HTTP/DB/lifecycle 작업 금지. READ_ONLY, execution_enabled=false, orders_authorized=false, auto-promotion disabled, localhost-only, manual login 및 300초 freshness 계약을 유지해. 진행상황은 실제 근거와 완료/부분완료/차단을 구분해 보고해. 사용자에게 이미 확정된 사항을 되묻지 말고 프로젝트 총괄책임자로서 안전한 범위의 작업을 스스로 끝까지 진행해.
>
 
## 10. 인계 판정

이 V9 문서는 프로젝트 상태 백업 및 새 채팅 인계용이다. 문서 작성은 runtime 변경, capture 재실행, OAuth 호출, Consumer/Adapter lifecycle, DB 접근, 배포, main 수정, PR merge 또는 Issue 종료를 수행했다는 의미가 아니다. 완료 상태는 위에 명시한 개별 증거 범위로 제한한다.
