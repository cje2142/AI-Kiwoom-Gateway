# Issue #22 — fail-fast fresh-input capture harness (2026-10-29, V1)

## State

**Implemented on an isolated branch; local PowerShell self-test pending.** No production capture, OAuth/token request, provider request, Consumer HTTP request, service/process lifecycle action, or SQLite read was performed to create this harness.

- Branch: `tooling/issue22-fresh-input-harness-20261029`
- Parent/candidate baseline: `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`
- Harness: `09_Validation/tools/issue22_fresh_input_capture_harness.ps1`
- Scope: one PowerShell entry point for a later approved one-shot capture, with a strictly offline self-test mode.
- This branch is a child of the freshness candidate branch; do not merge it to `main`. Review as a draft child PR against `fix/issue22-market-freshness-20261029`.

## Why this change exists

The 2026-10-29 attempt used separate interactive command blocks. The time/credential preflight failed, but later blocks still ran; the real Python traceback was not retained; empty manifest variables were then checked as if they were evidence. A partially created SQLite file remained but did not prove a successful capture. Do not inspect or reuse that partial DB.

The harness replaces that flow with one saved script and explicit modes:

- `-OfflineSelfTest`: does not call the project capture script or make a network request. Tests separation of stdout/stderr, retention of a synthetic child's non-zero exit code, strict manifest allowlisting, rejection of an incomplete synthetic manifest, and the time/calendar/credential guards.
- `-RunCapture -ConfirmRegularSession`: opt-in only. Requires the operator to have verified the official KRX calendar and regular session, current time 09:05–09:10 KST, and both credential environment variables. Values are never printed. Requires a clean isolated checkout descended from the pinned baseline and refuses unexpected changes since that baseline. Runs once with no retry, writes a new run-specific directory under `%TEMP%`, separates process output/error logs, preserves the child's exit code, and checks for the exact six expected captures.

The manifest validator requires KOSPI/KOSDAQ × `ka90005`, `ka20001`, `ka10051`, each `PERSISTED` with numeric `return_code=0`, and the read-only/execution-disabled/no-auto-promotion flags.

## Important interpretation

A successful self-test proves only harness mechanics. It does not prove market data availability.

Even after a real capture manifest passes, the harness deliberately emits `FRESH_INPUT_GATE=NOT_PROVEN`: the current manifest check does not certify source timestamps. A separate evidence review must establish source-time freshness against the unchanged 300-second maximum. Receipt time alone is not source freshness. No consumer/Runtime recovery claim can be based on this harness alone.

## Next local action — one grouped PowerShell run

Run only the offline self-test first. Use a brand-new temporary clone; do not reuse the failed-attempt checkout/run directory and do not touch `D:\chatgpr\AI-Kiwoom-Gateway`.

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

This stage does not install project dependencies and does not require editable install: self-test uses Python's standard library only. The later capture stage must prepare and verify dependencies within the isolated checkout before any capture is allowed.\n\nIf this local test fails, preserve the complete output and the created self-test evidence directory. Do not run production capture as a debugging step. If it passes, report the full output back for read-back and GitHub recording; only then plan a separate capture window.

## Guard rails

- No GitHub Actions.
- No changes to `main`, PR #56, or PR #57. Do not merge this branch or PR #61.
- Keep PR #61 Draft/Open/Unmerged and Issue #22 open.
- Official capture remains disabled; `execution_enabled=false`, `orders_authorized=false`, and max age remains 300 seconds.
- Never print credential values, read/query the partial SQLite file, infer a starting cursor, reuse failed-run artifacts, or infer freshness from receipt time.
