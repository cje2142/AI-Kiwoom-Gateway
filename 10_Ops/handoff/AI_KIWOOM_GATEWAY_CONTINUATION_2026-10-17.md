# AI-Kiwoom-Gateway — Continuation Handoff
작성 기준: 2026-10-17 (KST)
저장소: https://github.com/cje2142/AI-Kiwoom-Gateway

## 이번 세션에서 확인된 사항

### 운영 경로 관찰 — 코드 수정 전 상태
- 소비자 앱 진입점 `09_Validation/tools/run_consumer_api.py`의 사용자 제공 로컬 소스 점검 내용에 따르면 `ConsumerRuntime` 하나를 만들고, 주식 `OpenApiStockConsumerBridge`와 선물 `OpenApiFuturesConsumerBridge`가 같은 runtime을 사용하도록 연결합니다.
- Consumer API의 기본 주소는 localhost `127.0.0.1:18766`, Adapter 기본 주소는 `127.0.0.1:18765`로 보고되었습니다.
- 해당 시점의 사용자 로컬 점검에서 관련 프로세스 및 18765/18766 LISTEN 소켓을 찾지 못했고, `/health`, `/v1/capabilities` 호출도 연결 실패했습니다. 이는 해당 시점에 서비스가 관측되지 않았다는 뜻이지, 소스 코드의 연결이 없거나 고장났다는 증명은 아닙니다.
- 이 점검은 소스/상태 확인이며 라이브 환경 검증이 아닙니다.

### 확인된 Futures 이벤트 초기화 요청의 계약 불일치
사용자가 실행한 read-only PowerShell 출력(격리 worktree `D:\\chatgpr\\AI-Kiwoom-Gateway-pr10-validation-20261015`, HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`)에서 확인:
- `05_Adapters/kiwoom_openapi_windows/LocalStatusServer.cs`의 futures/stock realtime events 조회는 `after_sequence`를 읽으며, `limit`은 1~1000 범위를 검증한 뒤 `QueryAfter(after, limit)`를 호출합니다.
- `04_Core/src/ai_kiwoom_gateway/consumer/openapi_futures_bridge.py`의 `poll_once()`는 이미 `after_sequence`를 사용합니다.
- 그러나 `initialize_cursor()`는 `/futures/realtime/events?after=0&limit=1`을 요청합니다. 이는 Adapter가 실제 읽는 쿼리 매개변수 이름과 일치하지 않습니다.
- `08_Tests/unit/consumer/test_openapi_futures_bridge.py`의 현재 ingest 테스트는 `fetch(url, timeout)`를 mock하지만 초기화 URL을 assert하지 않아 이 계약 불일치를 검출하지 못합니다.
- 직전에 사용자가 실행한 futures/stock/stock continuity bridge 테스트 결과는 `20 passed in 0.55s`였습니다. 이 테스트 통과는 URL 계약이 검증됐다는 의미가 아닙니다.
- 현재 대화 범위 내에서 이 문제로 인한 실제 데이터 유실/운영 장애는 입증되지 않았습니다. 확인된 것은 초기화 URL 불일치와 테스트 공백입니다.

## 수정 / Git 상태

- 마지막으로 확인된 격리 worktree는 `D:\\chatgpr\\AI-Kiwoom-Gateway-pr10-validation-20261015`.
- 브랜치: `validation/pr10-safeoffline-20261015`.
- HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`.
- 사용자가 실행한 `git status --short` 출력은 비어 있었고, 두 대상 파일의 `git diff`도 비어 있었습니다. 따라서 해당 확인 시점에 그 worktree는 clean 상태였습니다.
- 아직 해당 futures query parameter 수정이나 회귀 테스트 보강이 실행되었다는 증거가 없습니다. 수정 완료/테스트 완료/커밋 완료로 표시하지 마십시오.

## 다음 작업 — 작은 범위로 진행

1. 작업 시작 직전에 위 worktree의 branch/HEAD/status를 다시 확인합니다. 예상한 경로/HEAD 또는 clean 상태가 다르면 멈추고 사용자와 확인합니다.
2. `initialize_cursor()`의 URL을 `after_sequence=0&limit=1`로 맞춥니다.
3. `test_openapi_futures_bridge.py`에 초기화 요청 URL/쿼리 매개변수 계약을 확인하는 회귀 assertion을 추가합니다.
4. 수정 diff를 두 대상 파일로 한정해 검토하고, offline focused tests를 실행합니다. 범위는:
   - `08_Tests/unit/consumer/test_openapi_futures_bridge.py`
   - `08_Tests/unit/consumer/test_openapi_stock_bridge.py`
   - `08_Tests/unit/consumer/test_openapi_stock_bridge_continuity.py`
5. 테스트 결과, 종료 코드, 최종 `git diff --check`, `git status --short`를 기록합니다. 로컬 테스트는 사용자가 실행하거나 승인된 로컬 실행 환경에서 실제 실행된 경우에만 PASS로 기록합니다.
6. 명시적 승인 전까지 commit/push/PR 생성 또는 PR metadata 변경을 하지 않습니다. PR #10/#12/#13/#14는 Draft/Open/Unmerged 상태를 유지합니다.

## 현재 PR 스택 — 2026-10-17 조회 기준

- PR #10: Draft / Open / Unmerged; head `tooling/safe-offline-local-validation-20261014` @ `9bd311596e4d800324d5bd8af09fac1bd394f98c`; base `test/stock-ingestion-runtime-20261013` @ `0e5547dee22364f24a589f7e2a7f127bb2679b49`.
- PR #12: Draft / Open / Unmerged; head `fix/safeoffline-pythonpath-restore-20261015` @ `ff6957dc3da2c366b7ffeb6cfe8f4c880cbe809a`; base PR #10 head `9bd311596e4d800324d5bd8af09fac1bd394f98c`.
- PR #13: Draft / Open / Unmerged; head `fix/safeoffline-clean-checkout-foundation-test-20261015` @ `db3fead209b6e55ede53a30611b8265661eac3ce`; base PR #12 head `ff6957dc3da2c366b7ffeb6cfe8f4c880cbe809a`.
- PR #14: Draft / Open / Unmerged; head `docs/safeoffline-handoff-20261016` @ `6a5ed92d136e002ec50fb53af647551c304cb435`; base PR #13 at `db3fead209b6e55ede53a30611b8265661eac3ce`. The handoff content here is appended as a new dated file on the PR #14 branch; verify the PR head and changed files before any further write. Do not mark ready or merge without separate approval.
- PR refs may have advanced since this snapshot; re-query before any write.

## Local worktree map / preservation

Last user-reported `git worktree list`:
- `D:\\chatgpr\\AI-Kiwoom-Gateway` — `090c5c8`, branch `tooling/safe-offline-local-validation-20261014`. It is dirty: tracked local edit `10_Ops/SAFE_OFFLINE_LOCAL_VALIDATION.md` plus numerous untracked logs/artifacts/backups/scripts. DO NOT edit, reset, clean, stash, or overwrite.
- `D:\\chatgpr\\AI-Kiwoom-Gateway-foundation-test-20261015` — `db3fead`, branch `repair/pr13-restacked-20261016`.
- `D:\\chatgpr\\AI-Kiwoom-Gateway-pr10-validation-20261015` — `090c5c8`, branch `validation/pr10-safeoffline-20261015`; clean at last check.
- `D:\\chatgpr\\AI-Kiwoom-Gateway-PR6-Validation` — `4c48146`, detached, marked prunable.
- `D:\\chatgpr\\AI-Kiwoom-Gateway-PR6-Validation-HEAD-20261012` — `a05e3c6`, detached, marked prunable.
- `D:\\chatgpr\\AI-Kiwoom-Gateway-pythonpath-fix-test-20261015` — `ff6957d`, branch `repair/pr12-restacked-20261016`.
- Do not prune/remove/move/overwrite any worktree, including those marked prunable. Do not edit PR #12/#13 branches merely because their worktrees exist.

## SafeOffline evidence and boundaries

User-reported Windows SafeOffline run on combined PR #13 tree `db3fead209b6e55ede53a30611b8265661eac3ce`:
- OVERALL PASS, exit code 0; full Python suite 409 passed; stock launcher tests 23 passed; focused regression tests 5 passed.
- Isolated win-x86 Adapter publish passed; structural self-test `OPENAPI_ADAPTER_SELF_TEST_PASS`.
- Reported safety: `execution_enabled=false`, `localhost_only=true`, `ocx_instantiated=false`.
- Summary: `D:\\chatgpr\\AI-Kiwoom-Gateway-foundation-test-20261015\\runtime_data\\validation\\local-runner\\20261016_142343_981_32a8410f66b2461495e6380a204d8138\\summary.md`; adjacent `results.json`.
- This is user-reported local evidence for the combined PR #13 tree only, not GitHub Actions, not independent exact-head validation for PR #10/#12/#14, and not current proof that a live Gateway is running.
- The user has exhausted GitHub Actions usage; do not start/re-run Actions.

## Operating rules for the next chat

- Work in large work packages, step-by-step, and maintain a dated handoff record.
- Begin with read-only verification of live GitHub refs and local branch/HEAD/status before changes.
- Keep changes minimal, isolated, and reversible; show planned scope before edits; inspect final diff/status and report evidence precisely.
- Clearly separate source inspection, user-reported local tests, actual assistant-executed tests, and live operational evidence.
- No unsupported claims of local command execution; ask user to run provided PowerShell commands if direct local access is unavailable.
- Never touch main checkout's local-only edit/artifacts; never reset/clean/stash/delete/move/overwrite backups or worktrees; never prune worktrees.
- Do not run GitHub Actions; avoid altering PR body, title, base, labels, draft/ready state, or merge state without explicit approval.
- Keep `mode=READ_ONLY`, `auto_start=false`, `execution_enabled=false`, `orders_authorized=false`, localhost-only.
- Never start/restart Gateway, Adapter, Consumer, sign in to Kiwoom, initialize OCX, subscribe to realtime feed, use live REST capture, deploy, or place orders.
- Do not terminate Adapter PID 21664.
- Do not run Task Scheduler changes from Gateway. The `AI-Kiwoom-Daily-Automation` scheduler/runner ownership belongs to `AI-Futures-Trading-Master`, not Gateway. Report `0xC000013A` as an observed result if relevant; do not change it in this task.

## New chat starter

“AI-Kiwoom-Gateway continuation from 2026-10-17 handoff. First re-query GitHub PR #10/#12/#13/#14 and verify local worktree branch/HEAD/status read-only. Continue only the minimal Futures Bridge initialization query fix and regression test in the clean `validation/pr10-safeoffline-20261015` worktree. Do not touch main checkout or other worktrees, do not commit/push/create PR or change PR metadata without authorization, do not run GitHub Actions, and do not start any live Gateway/Adapter/Consumer/Kiwoom components.”

## Final stacked HEAD SafeOffline verification — 2026-10-18 (latest checkpoint)

User supplied the complete run log for a fresh SafeOffline pass on the final official PR #15 HEAD `290f1dbe292c430eb816b8d618d327d53e51247a` using the isolated worktree `D:\chatgpr\AI-Kiwoom-Gateway-final-head-verify-20261018`.

- Outcome: **OVERALL PASS / exit 0**.
- Focused runner test: 27 passed; focused stock regression: 5 passed; full Python suite: 413 passed.
- Isolated Adapter x86 publish and structural self-test passed.
- Summary file: `runtime_data/validation/local-runner/20261018_090136_073_29b1a2920f574d44aafcf3c0017074d9/summary.md`.
- Reported safety values: `execution_enabled=false`, `localhost_only=true`, `ocx_instantiated=false`; no GitHub Actions, live component start, Kiwoom login/OCX subscription, deployment, or orders.
- One non-blocking Starlette/httpx deprecation warning remains.
- An interactive-console `else` parser error occurred after the runner had printed its PASS report because the `else` clause was pasted as a separate command. The runner summary and its recorded exit code remain PASS/0. The original repository root-check section also printed an error in the transcript, but execution later verified the expected fetched commit SHA, created the isolated worktree at that exact HEAD, checked clean status, and completed the SafeOffline runner.
- Treat this as user-run local verification, not GitHub Actions/CI status or live market validation.

## PowerShell transcript note for the final verification — 2026-10-18

The user-provided terminal transcript showed two console-level issues around the successful SafeOffline run:
- The initial `git rev-parse --show-toplevel` check printed an error, although later commands in the same transcript fetched the expected remote SHA, verified `FETCH_HEAD`, created the isolated worktree at the exact final HEAD, checked its clean state, and the validation runner itself completed with `OVERALL: PASS` and exit code `0`.
- The trailing `else` clauses were pasted as separate interactive commands and generated PowerShell parser errors after the runner report had already completed. These were not reported as validation-runner failures.

The result remains user-run SafeOffline evidence, not CI and not live Gateway/OCX validation. For the next local invocation, run the entire script as one block or a saved `.ps1`, keep `if/else` in the same parsed block, and check each Git command immediately before running another command that can overwrite `$LASTEXITCODE`. Do not delete the existing isolated worktree or its run artifacts.
