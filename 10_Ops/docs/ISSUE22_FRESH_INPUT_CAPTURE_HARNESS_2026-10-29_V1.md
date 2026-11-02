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
- `-RunCapture -ConfirmRegularSession`: opt-in only. Requires the operator to have verified the official KRX calendar and regular session, current time 09:30–11:00 KST, and both credential environment variables. Values are never printed. Requires a clean isolated checkout descended from the pinned baseline and refuses unexpected changes since that baseline. Runs once with no retry, writes a new run-specific directory under `%TEMP%`, separates process output/error logs, preserves the child's exit code, and checks for the exact six expected captures.

The manifest validator requires KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`, each `PERSISTED` with numeric `return_code=0`, and the read-only/execution-disabled/no-auto-promotion flags.

## Important interpretation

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
