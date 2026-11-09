# Issue #22 — fail-fast fresh-input capture harness (2026-10-29, V1)

## State

**Offline PowerShell self-test PASS (2026-10-29 KST).** Verified against harness commit `a3e35aa594dc5e5f4c495dc715a43f4ac927b93f`; `OFFLINE_SELF_TEST=PASS`, `SELFTEST_EXIT=0`, and `SELFTEST_PROCESS_EXIT=0`. The test used a synthetic child/manifest only. No production capture, OAuth/token request, provider request, Consumer HTTP request, service/process lifecycle action, or SQLite read occurred.

- Branch: `tooling/issue22-fresh-input-harness-20261029`
- Parent/candidate baseline: `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`
- Harness: `09_Validation/tools/issue22_fresh_input_capture_harness.ps1`
- Scope: one PowerShell entry point for a later approved one-shot capture, with a strictly offline self-test mode.
- This branch is a child of the freshness candidate branch; do not merge it to `main`. Review as a draft child PR against `fix/issue22-market-freshness-20261029`.

## Why this change exists

The 2026-10-29 attempt used separate interactive command blocks. The time/credential preflight failed, but later blocks still ran; the real Python traceback was not retained; empty manifest variables were then checked as if they were evidence. A partially created SQLite file remained but did not prove a successful capture. Do not inspect or reuse that partial DB.

The harness replaces that flow with one saved script and explicit modes:

- `-OfflineSelfTest`: does not call the project capture script or make a network request. Tests separation of stdout/stderr, retention of a synthetic child's non-zero exit code, strict manifest allowlisting, rejection of an incomplete synthetic manifest, and the time/calendar/credential guards.
- `-RunCapture -ConfirmRegularSession`: opt-in only. Requires the operator to have verified the official KRX calendar and regular session, current time 09:30-11:00 KST, and both credential environment variables. Values are never printed. Requires a clean isolated checkout descended from the pinned baseline and refuses unexpected changes since that baseline. Runs once with no retry, writes a new run-specific directory under `%TEMP%`, separates process output/error logs, preserves the child's exit code, and checks for the exact six expected captures.

The manifest validator requires KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`, each `PERSISTED` with numeric `return_code=0`, and the read-only/execution-disabled/no-auto-promotion flags.

## Important interpretation

## Credential provisioning boundary (2026-11-03)

The harness does not load or create credentials. It checks only whether the configured process environment variables are already present and never prints their values. The current Core implementation uses `EnvironmentSecretProvider`, which reads `KIWOOM_APP_KEY` and `KIWOOM_APP_SECRET` through `os.getenv`; it contains no file, Credential Manager, DPAPI, or interactive secret-loader implementation. The `SECURE_INTERACTIVE_PROCESS_ONLY` config value is a policy label, not proof of a credential loader.

A read-only local audit found no confirmed existing source that populates these variables. The observed Process/User/Machine environment scopes were all absent; the bounded Credential Manager query found no Kiwoom/OpenAPI/Gateway-named target. These checks are not exhaustive proof that no credential exists elsewhere. Until the prior approved operator provisioning source is identified, credential provenance remains **UNRESOLVED**. Do not introduce a new storage mechanism, persist secrets, or run capture with guessed credentials.

A successful self-test proves only harness mechanics. It does not prove market data availability.

Even after a real capture manifest passes, the harness deliberately emits `FRESH_INPUT_GATE=NOT_PROVEN`: the current manifest check does not certify source timestamps. A separate evidence review must establish source-time freshness against the unchanged 300-second maximum. Receipt time alone is not source freshness. No consumer/Runtime recovery claim can be based on this harness alone.

## Recorded offline self-test command (already PASS)

The following command documents a reproducible test method. The expanded-window offline self-test must be run for this revised harness commit. The local canonical checkout `D:\chatgpr\AI-Kiwoom-Gateway` remains protected.

If this command is used for a future re-validation, use a fresh temporary clone and never reuse the failed-attempt checkout/run directory.

```powershell
$ErrorActionPreference = 'Stop'
$repoUrl = 'https://github.com/cje2142/AI-Kiwoom-Gateway.git'
$checkout = Join-Path $env:TEMP 'AI-Kiwoom-Gateway-Issue22-Harness-SelfTest-20261029'
if (Test-Path -LiteralPath $checkout) { throw "Refusing to reuse an existing path: $checkout" }

$git = (Get-Command git.exe -CommandType Application -ErrorAction Stop).Source
& $git clone --no-checkout $repoUrl $checkout 2>&1 | ForEach-Object { Write-Output $_ }
if ($LASTEXITCODE -ne 0) { throw "git clone failed: $LASTEXITCODE" }

& $git -C $checkout fetch origin tooling/issue22-fresh-input-harness-20261029 2>&1 | ForEach-Object { Write-Output $_ }
if ($LASTEXITCODE -ne 0) { throw "git fetch failed: $LASTEXITCODE" }

& $git -C $checkout checkout --detach origin/tooling/issue22-fresh-input-harness-20261029 2>&1 | ForEach-Object { Write-Output $_ }
if ($LASTEXITCODE -ne 0) { throw "git checkout failed: $LASTEXITCODE" }

$scriptPath = Join-Path $checkout '09_Validation\tools\issue22_fresh_input_capture_harness.ps1'
if (-not (Test-Path -LiteralPath $scriptPath -PathType Leaf)) { throw "Harness missing: $scriptPath" }
$ps = (Get-Command powershell.exe -CommandType Application -ErrorAction Stop).Source
& $ps -NoProfile -ExecutionPolicy Bypass -File $scriptPath -OfflineSelfTest
$testExit = $LASTEXITCODE
if ($testExit -ne 0) { throw "Offline self-test failed: $testExit" }

Write-Output 'LOCAL_HARNESS_SELF_TEST=PASS'
Write-Output "Checkout=$checkout"
Write-Output 'Capture was not invoked. Preserve the checkout and test evidence; do not run -RunCapture in this stage.'
```

This self-test uses Python's standard library only and does not install project dependencies. Recorded evidence directory: `%TEMP%\AI-KG-Issue22-Harness-SelfTest-20261029T084516Z-eaef73b1`; stdout/stderr retest logs were retained separately under `%TEMP%`. The exact test output reported exit code 0.

**Remaining local operation is separate and not yet completed:** one read-only production capture during a confirmed KRX regular trading session at 09:30–11:00 KST, only when both credential environment variables are present. The capture run must be treated as a new run in a fresh isolated checkout and a fresh DB. A manifest PASS is not source-freshness proof; source-time freshness and Consumer end-to-end delivery remain separate acceptance gates.

## Guard rails

- No GitHub Actions.
- No changes to `main`, PR #56, or PR #57. Do not merge this branch or any related PR. Preserve existing PR branches and keep Issue #22 open.
- Keep PR #61 Draft/Open/Unmerged and Issue #22 open.
- Official capture remains disabled; `execution_enabled=false`, `orders_authorized=false`, and max age remains 300 seconds.
- Never print credential values, read/query the partial SQLite file, infer a starting cursor, reuse failed-run artifacts, or infer freshness from receipt time.


## Follow-up hardening — numeric return-code contract (2026-10-30)

A review of the manifest validator found that casting `summary.return_code` to `[double]` could accept a JSON string `"0"` as if it were numeric zero. The follow-up branch `fix/issue22-manifest-numeric-return-code-20261030` now accepts only explicit numeric scalar types and rejects strings and Booleans.

The offline self-test has corresponding negative cases for string `"0"` and Boolean `true`, in addition to the existing non-zero and missing-return-code cases. The numeric return-code hardening is included in the pinned harness source. The approved window adjustment is recorded below; the new commit requires a new offline self-test before acceptance. No production capture is authorized by this change.

## Approved window adjustment — 2026-11-02

- Harness preflight window: **09:30–11:00 KST inclusive**, on a confirmed KRX regular trading session.
- Offline tests cover 09:29:59 (blocked), 09:30:00 (allowed), 11:00:00 (allowed), and 11:00:01 (blocked).
- This changes only the harness time guard. It does not authorize a Production Capture on any date. The earlier 10:00–10:10 execution approval is not extended by this code change; obtain a fresh date-specific capture authorization and repeat every run-day gate.
- One-shot only, no retries, exact six read-only endpoints, isolated clone, new evidence paths, credential secrecy, `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, auto-promotion disabled, and 300-second freshness policy remain unchanged.
- Offline self-test does not call OAuth/provider APIs, access existing DBs, or prove source-time freshness / Consumer recovery.

## Stage H — newly approved BWU-17 one-shot window (2026-11-03 KST approval)

### Operator approval — date/time scoped

- User explicitly approved **2026-11-04 (Wednesday), 10:15:00–10:25:00 KST** for exactly one BWU-17 capture invocation.
- This is a new approval; it does not reuse, extend, or reactivate either 2026-11-03 window.
- Scope: KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051` — exactly six requests total.
- One invocation only; no retries. A request failure stops the run. Preserve all partial evidence and logs.
- This approval is limited to BWU-17. BWU-18 may be run only afterward against the exact newly-created RunRoot under its offline/read-only verifier rules. BWU-19, Consumer HTTP probes, DB inspection outside the harness evidence path, Adapter/Consumer lifecycle, and unrelated provider/OAuth calls remain unauthorized.
- READ_ONLY=true, execution_enabled=false, orders_authorized=false, auto-promotion disabled, and the 300-second freshness ceiling remain unchanged. Capture success does not establish full source-time freshness or Production Recovery.

### Matching Runbook and day-of gates

The 2026-11-04 window is recorded here as the approved operator window. This document update alone does not establish that day-of prerequisites have passed. Before invoking `-RunCapture -ConfirmRegularSession`, all of the following must independently pass:

1. Confirm 2026-11-04 is a KRX regular trading session and that the actual run time remains within 10:15:00–10:25:00 KST.
2. Reconfirm there is no protected checkpoint or other operational exclusion overlapping the window, including any required buffer. If checkpoint ownership/timing is unknown or ambiguous, stop.
3. Use a fresh, isolated, clean clone; verify the approved candidate code pin `970672f78e880e51c73372f63deeb5e422b6446f`, harness blob `2178373df59f64495529099964049241697a352e`, baseline ancestry, and the exact two-file allowlist. Do not use or modify the canonical checkout.
4. Run the offline self-test and required Python/import checks in that isolated clone before the approved window. Preserve logs and exit codes. Any failure blocks capture; do not repair/retry during the approved window.
5. Verify both required process environment credential variables are present without printing or persisting values. The harness does not provision credentials. If credentials cannot be supplied through the already-approved process-only method, stop; do not guess, create a new credential store, or run OAuth separately.
6. Verify a fresh, unique evidence destination/RunRoot and dedicated capture storage. Never reuse any historical RunRoot, database, or partial failed-run artifact.
7. Invoke the capture harness at most once, strictly within the approved window. No retries or extra TRs. If the invocation cannot start or any gate fails, leave the approval unused and record the exact blocker.

### Current execution state (recorded 2026-11-03)

- Approval: **RECORDED** for 2026-11-04 10:15–10:25 KST.
- Matching Runbook window: **RECORDED** in this PR candidate.
- Day-of KRX session, checkpoint exclusion, clone verification, offline self-test/imports, credential presence, and fresh evidence destination: **NOT YET VERIFIED**.
- Production capture: **NOT EXECUTED**. No OAuth/provider request, DB operation, Consumer/Adapter operation, endpoint probe, or lifecycle action was performed by this documentation update.
- Therefore the one-shot approval is not a preflight PASS and does not imply execution readiness. At the approved time, proceed only if every gate above passes; otherwise stop without capture and preserve evidence.


## Stage H — approved BWU-17 recapture preparation (2026-11-02 KST)

### Operator approval history — no active window

- Initial window: **2026-11-03 (Tuesday), 10:00:00–10:10:00 KST**. BLOCKED because it overlapped the protected 09:50–10:10 checkpoint; do not execute.
- Replacement approval: **2026-11-03 (Tuesday), 10:15:00–10:25:00 KST**, separately approved on 2026-11-02. EXPIRED UNUSED; no `-RunCapture` was invoked.
- **No active operator capture window remains.** Any future capture requires a new explicit date/time-scoped approval and a matching Runbook update.
- Scope is BWU-17 only: KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051` (exactly six read-only capture requests).
- One attempt; no retry. Require confirmed KRX regular session, clean isolated checkout, pinned candidate, credential presence without printing values, and all harness preflight gates.
- New unique RunRoot and dedicated DB/log/manifest only. Never reuse the 2026-11-02 historical RunRoot.
- The capture approval does not authorize BWU-18 data inspection ahead of the capture, BWU-19 Consumer execution, HTTP endpoint probes, shared Adapter/Consumer lifecycle, unrelated Provider/OAuth, or any account/order operation.

### Exact implementation pin reviewed

- Branch: `tooling/issue22-bwu17-window-0930-1100-20261102`
- Candidate HEAD: `970672f78e880e51c73372f63deeb5e422b6446f`
- Harness path: `09_Validation/tools/issue22_fresh_input_capture_harness.ps1`
- Harness blob: `2178373df59f64495529099964049241697a352e`
- Harness Runbook blob: `0eea0b1ac6d5de05bbc13f63bab47c0dc842d7b7`
- The pinned commit changes only the two allowed files relative to its parent baseline: the PowerShell harness and its Runbook. No operator capture window is currently active; the 09:30–11:00 KST harness guard is a code guard only and does not grant or extend authorization.

### Reviewed safe pre-capture checks

- `-OfflineSelfTest` is explicitly synthetic/offline: child-process exit/stdout/stderr handling, six-item manifest allowlist, numeric return-code checks, calendar/time boundaries, and credential-presence guards. It does not invoke the capture script or provider.
- `-RunCapture -ConfirmRegularSession` is the separate one-shot operation. It refuses the canonical checkout `D:\chatgpr\AI-Kiwoom-Gateway`, requires a clean isolated checkout descended from baseline `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`, checks only the two allowed changed paths, requires a new temporary RunRoot, verifies Python imports before OAuth/provider calls, and does not retry.
- The harness manifest gate requires exact six market/endpoint pairs, PERSISTED status, numeric `return_code=0`, `read_only=true`, `execution_enabled=false`, and auto-promotion false.
- A manifest PASS explicitly remains `FRESH_INPUT_GATE=NOT_PROVEN`; BWU-18 must independently examine the new evidence, and missing Source Time in `ka20001`/`ka10051` remains unverified.
- The capture harness prints only credential-presence booleans, not secret values.

### Local preparation status

- GitHub source/runbook review: **COMPLETE**.
- Local isolated clone creation, dependency/import check, offline self-test on the Windows machine: **NOT EXECUTED / NOT VERIFIED in this session** because no authorized local-PC execution channel was available.
- No local files, Python environment, DB, process, OAuth/provider, capture, Consumer, Adapter, endpoint, or service were touched in this stage.
- No GitHub Actions, main update, PR merge/retarget, or Issue closure.

### Day-of run protocol

1. Use `D:\chatgpr\AI-Kiwoom-Gateway` only as the source reference; do not run in or mutate it.
2. Create a fresh isolated clone at a new, non-existing path under `D:\chatgpr\AI-Kiwoom-Gateway\runtime_data\validation\issue22_bwu17_20261103\workspace\`. Preserve any existing path; if it exists, stop rather than overwrite.
3. Fetch and detach exactly at `970672f78e880e51c73372f63deeb5e422b6446f`; verify the pinned script blob and parent/baseline ancestry, two-file allowed scope, and clean status.
4. In that clone, run `-OfflineSelfTest` first and retain its stdout/stderr and exit code. A failure blocks capture; do not repair/retry inside the approved window.
5. Confirm Python/dependencies/imports, official KRX regular session, a newly issued date/time-scoped one-shot operator approval, the exact same window recorded in this Runbook, both credential variables present without displaying their values, and no protected-checkpoint conflict. The 2026-11-03 10:00–10:10 window was blocked by the protected 09:50–10:10 checkpoint. The separate 2026-11-03 10:15–10:25 approval expired unused. Neither window is reusable; do not run capture until a new approval and matching Runbook window are recorded.
6. Run `-RunCapture -ConfirmRegularSession` at most once. Stop on any failure; preserve the new RunRoot and logs. Do not retry.
7. Afterward, run BWU-18 only against that exact new RunRoot under the verifier's offline/read-only constraints and record the result separately.

**Stage H disposition:** The offline self-test passed on exact harness code HEAD `970672f78e880e51c73372f63deeb5e422b6446f` (harness blob `2178373df59f64495529099964049241697a352e`). The 2026-11-03 10:15–10:25 one-shot approval expired unused; Production Capture was NOT EXECUTED. The 09:30–11:00 harness guard is a code guard only, not operator authorization. A new date/time-scoped approval and fresh day-of preflight are required. Production Recovery remains **NOT PROVEN**.

## Stage I — BWU-17 one-shot operator approval (2026-11-06 KST)

### Explicit operator approval

- The user explicitly approved **2026-11-06 (Friday), 10:20:00–10:30:00 KST** for exactly one BWU-17 capture invocation.
- Scope: KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051` — exactly six read-only requests.
- One invocation only; no retries. Any failed request or failed preflight stops the operation. Preserve partial artifacts and logs.
- This approval authorizes BWU-17 only. BWU-18 may run afterward, offline/read-only, against only the exact newly-created RunRoot. BWU-19, Consumer HTTP probes, DB inspection outside the capture evidence path, Adapter/Consumer lifecycle, and unrelated Provider/OAuth calls remain unauthorized.
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, auto-promotion disabled, and the 300-second freshness ceiling unchanged.

### Code and window checks

- Harness branch: `tooling/issue22-bwu17-window-0930-1100-20261102`.
- Harness code pin: commit `970672f78e880e51c73372f63deeb5e422b6446f`; harness blob `2178373df59f64495529099964049241697a352e`.
- The branch head at approval recording is `debdadcd8479c446708f5cfa587edae12700a980`, descended from required baseline `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`. Its history adds only the harness and this Runbook relative to that baseline.
- The approved 10:20–10:30 window is inside the harness's inclusive 09:30–11:00 KST guard.
- KRX calendar lookup on 2026-11-06 reports a regular Friday session. The operator must still verify the official KRX calendar and the actual local session immediately before capture.
- Repository checkpoint documents reviewed for this window did not identify a time-specific overlap. The local runtime/protected-checkpoint state is **NOT YET VERIFIED** and remains a hard preflight gate.

### Day-of execution state at approval recording (09:56:38 KST)

- Operator approval: **RECORDED** for 2026-11-06 10:20–10:30 KST.
- Matching code/harness source: **VERIFIED** at the pins above.
- Isolated local checkout, clean status, offline self-test, Python imports/dependencies, process-only credential presence, local checkpoint exclusion, and new RunRoot: **NOT YET VERIFIED**.
- Production capture: **NOT EXECUTED**. Approval is not a preflight PASS.
- If any preflight fails or cannot be proven before 10:20, do not invoke capture. Do not shift the time, retry, reuse historical RunRoots, or perform BWU-19.
- A passing capture manifest remains `FRESH_INPUT_GATE=NOT_PROVEN`; BWU-18 source-time review is still required and cannot infer source freshness from `received_at`.


## Stage J — BWU-17 one-shot approval (2026-11-09 KST)

### Operator approval — date/time scoped

- In the 2026-11-08 continuation, the operator explicitly approved **2026-11-09 (Monday), 10:15:00–10:25:00 KST** for at most one BWU-17 capture invocation.
- Scope: KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051` — exactly six read-only requests.
- One invocation only; no retries. Any failed preflight or request stops the operation. Preserve all partial evidence and logs.
- This approval is limited to BWU-17 and a subsequent exact-RunRoot offline/read-only BWU-18 review. It does **not** authorize BWU-19 Consumer runtime, Consumer HTTP probes, Adapter/Consumer lifecycle, unrelated Provider/OAuth calls, DB inspection outside the harness evidence path, account changes, or orders.
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, auto-promotion disabled, Market Capture default-off outside the approved harness path, and the 300-second freshness ceiling unchanged.

### Exact candidate identity

- PR: #67, branch `tooling/issue22-bwu17-window-0930-1100-20261102`.
- PR head reviewed on 2026-11-08: `fc631c10066906a4560784980fbd5b4b10983b8a`.
- Harness path: `09_Validation/tools/issue22_fresh_input_capture_harness.ps1`.
- Harness blob: `2178373df59f64495529099964049241697a352e` (unchanged from the previously offline-tested harness source).
- Runbook is updated in the same PR branch for this date-specific approval. The 09:30–11:00 KST time guard is only a code guard; it does not independently authorize capture.

### Mandatory day-of gates — all must pass before invocation

1. Verify 2026-11-09 is an official KRX regular trading session and confirm actual local time is within 10:15:00–10:25:00 KST.
2. Confirm the operator-reported absence of a local checkpoint conflict remains accurate; stop if any new protected checkpoint or operational exclusion appears.
3. Use a new, isolated, clean checkout. Do not run in or mutate `D:\chatgpr\AI-Kiwoom-Gateway` or reuse any existing worktree/run directory.
4. Verify the exact harness blob above, baseline ancestry `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`, exact two-file allowlist, and clean status.
5. Run the offline self-test and required Python/import checks in that isolated checkout before the approved window; preserve logs and exit codes. Do not rerun or repair inside the window after a failure.
6. Verify both existing process environment variables `KIWOOM_APP_KEY` and `KIWOOM_APP_SECRET` are present without printing or persisting their values. The harness does not provision credentials. **Credential provenance was still UNRESOLVED in the latest reviewed Runbook; no credential source may be invented, newly created, or guessed. If existing approved process-only provisioning cannot be established, stop and leave the approval unused.**
7. Verify a fresh unique RunRoot and dedicated capture storage; never reuse historical/partial artifacts.
8. Invoke `-RunCapture -ConfirmRegularSession` at most once. Exactly six allowlisted requests, no retries. Preserve manifest/stdout/stderr/logs and report the exact RunRoot and exit code.

### Approval and execution disposition

- Operator approval: **RECORDED** for 2026-11-09 10:15–10:25 KST.
- User-reported local checkpoint conflict: **NONE REPORTED**.
- Official KRX session, isolated checkout, exact source/ancestry, offline self-test/imports, credential presence/provenance, and new RunRoot: **NOT YET VERIFIED**.
- Production capture: **NOT EXECUTED** as of this Runbook update.
- If any mandatory gate is not proven before the window, do not invoke capture, do not shift the window, and do not retry.
- A passing capture manifest remains `FRESH_INPUT_GATE=NOT_PROVEN`; only an exact-run BWU-18 review may assess source-time evidence. `ka20001`/`ka10051` Source-Time limitations remain unchanged.
- BWU-19 remains **NOT RUN / BLOCKED** pending its separate Gate A–E resource and runtime authorization.


## Stage K — BWU-17 신규 1회성 승인 (2026-11-10 KST 기록)

### 운영자 승인 범위
- 운영자는 2026-11-10에 신규 BWU-17 1회성 캡처 승인을 진행하도록 요청했다. 이 승인은 과거 2026-11-04, 2026-11-06, 2026-11-09 실행 창을 재사용하거나 연장하지 않는다.
- 신규 승인 실행 창: **2026-11-11 (수), 10:20:00–10:30:00 KST**, 1회 invocation.
- KRX 거래일 일정의 외부 일정 조회에서는 2026-11-11 정규장 09:00–15:30 KST로 표시된다. 다만 이는 일정 사전 확인일 뿐이다. 실행 직전 운영자가 공식 KRX 당일 거래일/정규장 및 변경 공지를 다시 확인해야 한다.
- 범위: KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051` — 정확히 6개 read-only 요청.
- 단 한 번의 invocation만 허용한다. 요청 실패, 비정상 return code, 불완전 manifest, 사전조건 실패 또는 실행 창 이탈 시 즉시 중단하고 부분 증거를 보존한다. 같은 날 재시도하거나 시간대를 이동하지 않는다.
- 본 승인은 BWU-17만 대상으로 한다. 이후 exact-RunRoot BWU-18 offline/read-only 검토는 별도 단계로만 허용한다. BWU-19, Consumer HTTP probe/runtime, Adapter/Consumer lifecycle, 별도 OAuth/provider/API/TR, DB 조사(하네스의 신규 evidence 산출 이외), 계정 변경, 주문 및 배포는 허용하지 않는다.
- 안전 상태: `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, 자동 승격 비활성, 운영 기본 Market Capture OFF, Freshness ceiling 300초 고정.

### 고정 코드 및 실행 가드
- PR #67: Draft/Open/Unmerged 유지.
- Capture branch: `tooling/issue22-bwu17-window-0930-1100-20261102`.
- Approved harness commit: `970672f78e880e51c73372f63deeb5e422b6446f`.
- Harness script blob: `2178373df59f64495529099964049241697a352e`.
- Runbook update는 이 PR의 동일 branch에만 기록한다. Main 변경, PR merge/retarget/promotion은 하지 않는다.
- 하네스 코드 가드 09:30–11:00 KST 안의 날짜별 창이어야 하며, 이번 날짜별 창은 10:20–10:30 KST다.
- Harness는 새 isolated checkout, baseline ancestry `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`, harness pin, 두 파일 allowlist, clean status, Python/import preflight, process-only credential presence, 새 고유 RunRoot를 요구한다. canonical checkout `D:\\chatgpr\\AI-Kiwoom-Gateway`에서 실행하지 않는다.
- 하네스는 `KIWOOM_APP_KEY` / `KIWOOM_APP_SECRET` 값을 출력하거나 생성하지 않는다. 이미 승인된 process-only 공급 경로와 credential provenance를 확립할 수 없으면 중단한다. 새 Credential Manager/파일/환경 영속 저장소를 만들거나 비밀번호를 추측하지 않는다.
- RunRoot는 하네스가 새 고유 경로로 생성하게 한다. 기존 DB/RunRoot/partial artifact를 재사용하거나 덮어쓰지 않는다.
- 2026-11-11의 공식 KRX 거래일 확인, 운영 PC checkpoint/exclusion 부재, 새 isolated checkout 검증, offline self-test/import, credentials 존재·출처, 새 RunRoot 경로는 **실행 직전 확인 필요 / 현재 미검증**이다. protected checkpoint 표에 있는 10:00 및 11:00 체크포인트의 ±10분 배제 구간과 10:20–10:30 실행 창이 충돌하는지 로컬 운영 상태까지 확인하고, 충돌/버퍼 불명확 시 실행하지 않는다.
- 모든 사전조건이 10:20 이전에 입증되지 않으면 승인 창을 사용하지 않고 종료한다. 시간 이동, 재시도, 과거 RunRoot 사용은 금지한다.

### 승인·실행 판정
- 신규 날짜/시간 범위: **기록됨 — 2026-11-11 10:20–10:30 KST**.
- 코드 pin/harness source: **기록 기준 검증됨** (위 commit/blob).
- 공식 KRX 당일 세션 재확인, 로컬 checkpoint exclusion, isolated checkout/clean status, offline self-test/imports, credential provenance/presence, new RunRoot: **NOT YET VERIFIED**.
- Production capture: **NOT EXECUTED**. 이 승인 기록은 사전 점검 PASS 또는 캡처 성공을 의미하지 않는다.
- Capture manifest가 PASS해도 `FRESH_INPUT_GATE=NOT_PROVEN`은 유지된다. Source-Time 및 300초 기준은 exact-run BWU-18에서 별도 평가하며 `received_at`으로 source_time을 대체하지 않는다.
- BWU-19는 **NOT RUN / BLOCKED**이며 별도 승인 없이는 실행하지 않는다.
