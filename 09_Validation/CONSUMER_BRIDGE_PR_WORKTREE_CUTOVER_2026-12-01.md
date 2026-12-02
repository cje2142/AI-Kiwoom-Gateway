# Consumer Bridge PR Worktree Cutover — 2026-12-01

Status: PROCEDURE PREPARED / NOT EXECUTED

Target:
- PR: #163
- Branch: `feat/consumer-bridge-runtime-diagnostics-20261201`
- Exact source HEAD: `567846e99c5b0ea5e0c2104cd1f0b2a82350b906`
- Existing Consumer: PID 4308, `127.0.0.1:18766`
- Existing Adapter: PID 16480, `127.0.0.1:18765`

## 1. Purpose and boundary

Run the PR branch's Consumer Runner and Core source from an isolated worktree without changing `main`, the canonical checkout, the Adapter, production DB files, or the canonical Ops PID records.

This is a controlled Consumer-only cutover. The existing Consumer will have a brief service interruption when its PID 4308 process is stopped. Adapter PID 16480 and its OpenAPI+ session must remain untouched.

No PR merge, branch promotion, GitHub Actions, REST/TR/OAuth, order execution, production DB/SQLite/WAL/SHM access, or Adapter lifecycle operation is part of this procedure.

## 2. Verified preconditions

Operator supplied Windows evidence confirms:
- Canonical Ops config is `10_Ops/config/ops_config_v0.1.json`.
- `mode=READ_ONLY`, Consumer enabled, bind `127.0.0.1:18766`.
- Runner path is `09_Validation/tools/run_consumer_api.py`.
- `execution_enabled=false`, `orders_authorized=false`.
- `consumer.market_capture.enabled=false`; no Market Capture DB arguments are configured.
- Current `consumer.json` PID record and live process both identify PID 4308; marker is `run_consumer_api.py`.
- Historical mismatch backup PID 11412 belongs to 2026-11-16 and is not the current Consumer.
- Adapter live PID observed as 16480.

Exact-HEAD static validation:
- `py_compile`: PASS.
- Focused pytest: 17 passed, 1 warning.
- Worktree clean at exact HEAD.

## 3. Why the canonical restart script is not used

The repository's `10_Ops/scripts/restart_consumer.ps1` resolves its Runner from the canonical repository root and writes the canonical `runtime_data/ops/pids/consumer.json`. It does not accept a source worktree or custom PID/log directory. Running it as-is would start the canonical checkout, not this PR source.

The PR worktree cutover therefore uses a separate PID record and separate stdout/stderr logs under the PR worktree. It must not overwrite the canonical Ops PID record.

## 4. Preflight (read-only)

Run from PowerShell:

```powershell
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$Repo = 'D:\chatgpr\AI-Kiwoom-Gateway'
$Worktree = 'D:\chatgpr\AI-Kiwoom-Gateway-Bridge-RUNTIME-DIAG-VERIFY-2'
$Expected = '567846e99c5b0ea5e0c2104cd1f0b2a82350b906'
$AdapterPid = 16480
$ConsumerPid = 4308

$Head = (git -C $Worktree rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0) { throw 'WORKTREE_HEAD_READ_FAILED' }
if ($Head -ne $Expected) { throw "WRONG_PR_HEAD: $Head" }

$P = Get-CimInstance Win32_Process -Filter "ProcessId = $ConsumerPid"
if (-not $P) { throw 'CURRENT_CONSUMER_NOT_FOUND' }
if ($P.CommandLine -notmatch 'run_consumer_api\.py') { throw 'CURRENT_CONSUMER_MARKER_MISMATCH' }

$A = Get-CimInstance Win32_Process -Filter "ProcessId = $AdapterPid"
if (-not $A) { throw 'ADAPTER_NOT_FOUND' }
if ($A.Name -notlike 'AI.Kiwoom.OpenApi.WindowsAdapter*') { throw 'ADAPTER_IDENTITY_MISMATCH' }

$PidRecord = Get-Content (Join-Path $Repo 'runtime_data\ops\pids\consumer.json') -Raw | ConvertFrom-Json
if ([int]$PidRecord.pid -ne $ConsumerPid) { throw 'CANONICAL_PID_RECORD_CHANGED' }

$Config = Get-Content (Join-Path $Repo '10_Ops\config\ops_config_v0.1.json') -Raw | ConvertFrom-Json
if ($Config.mode -ne 'READ_ONLY' -or $Config.safety.execution_enabled -ne $false -or $Config.safety.orders_authorized -ne $false) {
    throw 'SAFETY_CONFIG_MISMATCH'
}
if ($Config.consumer.market_capture.enabled -ne $false) { throw 'UNEXPECTED_MARKET_CAPTURE_SETTING' }
if ($Config.consumer.bind_host -ne '127.0.0.1' -or [int]$Config.consumer.port -ne 18766) { throw 'UNEXPECTED_CONSUMER_BIND' }

Get-NetTCPConnection -LocalPort 18766 -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
Get-NetTCPConnection -LocalPort 18765 -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess

'CUTOVER_PREFLIGHT_PASS'
```

Do not continue unless all assertions pass and the two listeners map to the expected PIDs.

## 5. Separate process identity and output locations

Use these isolated paths:
- PID metadata: `<worktree>\runtime_data\ops\consumer-pr163.json`
- stdout: `<worktree>\runtime_data\ops\logs\consumer-pr163-stdout.log`
- stderr: `<worktree>\runtime_data\ops\logs\consumer-pr163-stderr.log`

Do not write to `<canonical repo>\runtime_data\ops\pids\consumer.json`.

## 6. Controlled Consumer cutover (operator-run; causes brief interruption)

This block is deliberately not run by this documentation change. Execute only after an explicit operator-approved maintenance window and successful preflight. It stops only PID 4308 after verifying its command line, then launches the exact PR worktree Runner with PR Core on `PYTHONPATH`. It does not invoke the canonical `restart_consumer.ps1`.

```powershell
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$Repo = 'D:\chatgpr\AI-Kiwoom-Gateway'
$Worktree = 'D:\chatgpr\AI-Kiwoom-Gateway-Bridge-RUNTIME-DIAG-VERIFY-2'
$Expected = '567846e99c5b0ea5e0c2104cd1f0b2a82350b906'
$ConsumerPid = 4308
$AdapterPid = 16480
$Python = 'C:\Users\CJE\AppData\Local\Programs\Python\Python312\python.exe'
$Runner = Join-Path $Worktree '09_Validation\tools\run_consumer_api.py'
$Core = Join-Path $Worktree '04_Core\src'
$OpsRoot = Join-Path $Worktree 'runtime_data\ops'
$LogRoot = Join-Path $OpsRoot 'logs'
$PidRecord = Join-Path $OpsRoot 'consumer-pr163.json'
$Stdout = Join-Path $LogRoot 'consumer-pr163-stdout.log'
$Stderr = Join-Path $LogRoot 'consumer-pr163-stderr.log'

$Head = (git -C $Worktree rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $Head -ne $Expected) { throw 'PR_HEAD_ASSERTION_FAILED' }

$Old = Get-CimInstance Win32_Process -Filter "ProcessId = $ConsumerPid"
if (-not $Old -or $Old.CommandLine -notmatch 'run_consumer_api\.py') { throw 'OLD_CONSUMER_IDENTITY_FAILED' }

$Adapter = Get-CimInstance Win32_Process -Filter "ProcessId = $AdapterPid"
if (-not $Adapter -or $Adapter.Name -notlike 'AI.Kiwoom.OpenApi.WindowsAdapter*') { throw 'ADAPTER_IDENTITY_FAILED' }

$CanonicalPid = Get-Content (Join-Path $Repo 'runtime_data\ops\pids\consumer.json') -Raw | ConvertFrom-Json
if ([int]$CanonicalPid.pid -ne $ConsumerPid) { throw 'CANONICAL_PID_RECORD_CHANGED' }

$Config = Get-Content (Join-Path $Repo '10_Ops\config\ops_config_v0.1.json') -Raw | ConvertFrom-Json
if ($Config.mode -ne 'READ_ONLY' -or $Config.safety.execution_enabled -ne $false -or $Config.safety.orders_authorized -ne $false) { throw 'SAFETY_CONFIG_MISMATCH' }
if ($Config.consumer.market_capture.enabled -ne $false) { throw 'MARKET_CAPTURE_CONFIG_CHANGED' }
if (-not (Test-Path $Python) -or -not (Test-Path $Runner) -or -not (Test-Path $Core)) { throw 'PR_RUNTIME_FILES_MISSING' }

New-Item -ItemType Directory -Force -Path $LogRoot | Out-Null

# Confirm adapter remains the same process; never stop or restart it.
$Old | Out-Null
Stop-Process -Id $ConsumerPid -Force -ErrorAction Stop
Start-Sleep -Milliseconds 700

if (Get-Process -Id $ConsumerPid -ErrorAction SilentlyContinue) { throw 'OLD_CONSUMER_STILL_RUNNING' }
$Listener = Get-NetTCPConnection -LocalPort 18766 -State Listen -ErrorAction SilentlyContinue
if ($Listener) { throw 'CONSUMER_PORT_STILL_OCCUPIED' }

$PreviousPythonPath = $env:PYTHONPATH
$env:PYTHONPATH = $Core
try {
    $New = Start-Process -FilePath $Python -ArgumentList @($Runner, '--bind', '127.0.0.1', '--port', '18766') -WorkingDirectory $Worktree -WindowStyle Hidden -RedirectStandardOutput $Stdout -RedirectStandardError $Stderr -PassThru
} finally {
    if ($null -eq $PreviousPythonPath) {
        Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
    } else {
        $env:PYTHONPATH = $PreviousPythonPath
    }
}

Start-Sleep -Seconds 2
$New.Refresh()
if ($New.HasExited) { throw "NEW_CONSUMER_EXITED: $($New.ExitCode)" }

$Now = Get-CimInstance Win32_Process -Filter "ProcessId = $($New.Id)"
if (-not $Now -or $Now.CommandLine -notmatch 'run_consumer_api\.py') { throw 'NEW_CONSUMER_IDENTITY_FAILED' }

$AdapterAfter = Get-CimInstance Win32_Process -Filter "ProcessId = $AdapterPid"
if (-not $AdapterAfter) { throw 'ADAPTER_NOT_PRESERVED' }

@{
    role = 'consumer-pr163'
    pid = $New.Id
    source_head = $Expected
    runner = $Runner
    core = $Core
    started_at_utc = [DateTimeOffset]::UtcNow.ToString('o')
} | ConvertTo-Json -Depth 4 | Set-Content -Path $PidRecord -Encoding UTF8

[pscustomobject]@{
    old_consumer_pid = $ConsumerPid
    new_consumer_pid = $New.Id
    adapter_pid = $AdapterPid
    source_head = $Expected
    worktree = $Worktree
    pid_record = $PidRecord
    stdout = $Stdout
    stderr = $Stderr
    note = 'Health/API observation not yet performed'
} | Format-List
```

The launch command intentionally omits Market Capture options because the verified canonical config says `market_capture.enabled=false`. Do not invent DB arguments or enable the poller.

## 7. Post-start verification and one-shot diagnostic GET

Before the one-shot diagnostic GET:
1. Confirm Consumer PID equals the isolated `consumer-pr163.json` PID.
2. Confirm Adapter PID is still 16480.
3. Confirm Consumer runner command points to the PR worktree.
4. Confirm `PYTHONPATH` for the new process is the PR worktree Core source as applied at launch.
5. Confirm the new route is served by the new PID; do not issue test/retry GETs against the diagnostic route.

Operational note: the new process's environment is inherited at process creation; the parent shell's `PYTHONPATH` is restored after launch. A CIM process listing alone cannot prove imported module origin. The PR route response can establish that the new endpoint is loaded, but one GET is reserved for the requested counters.

After source/PID/adapter checks, make exactly one request to:
`http://127.0.0.1:18766/v1/diagnostics/stock-bridge`

Use one HTTP GET with a 5-second timeout, no retries, no redirects. Do not first call the route with Invoke-RestMethod for a "test". Save and inspect that single response. Do not call the route a second time.

The existing `restart_consumer.ps1` calls `/health` after restart. The isolated cutover block above intentionally does not call health, to preserve the single planned diagnostic GET. If operator requires a separate health check first, that would be an additional GET and would violate the one-GET requirement; do not do it.

## 8. Failure and rollback

If the new process exits before the diagnostic GET:
- Do not retry-start automatically.
- Inspect only the isolated stderr/stdout logs.
- Preserve the old canonical PID record and old historical backup.
- Do not start a second Consumer while port 18766 is occupied.
- A rollback to the canonical Consumer requires a separate operator-approved action and must use the existing canonical config and standard Ops wrapper only after proving the PR Consumer PID and listener are gone.
- Never touch Adapter PID 16480 or perform OpenAPI+ relogin.

If the new process is healthy but the one-shot diagnostic GET fails:
- Do not repeat the GET.
- Record the failure and retain logs.
- Decide on rollback separately.

## 9. Acceptance limits

A successful one-shot response can prove that the route was served and report current in-memory Bridge/Runtime counters at that moment. It does not prove:
- durable DB physical identity;
- protected revision-store correctness;
- production signing-key protection;
- authoritative provider Source-Time;
- uninterrupted event delivery outside the sampled in-memory interval;
- that a sequence number is a physical SQLite store identity.

## 10. Current execution status

- Procedure authored only.
- No Consumer or Adapter process has been stopped or started.
- No API endpoint has been called by this procedure.
- No PR merge or Main modification.
- No production DB access.
