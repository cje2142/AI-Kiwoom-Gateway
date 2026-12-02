# Consumer PR #163 Cutover — Corrected HTTP.sys Preflight (2026-12-01)

Status: READ-ONLY PREFLIGHT COMMAND ONLY / CUTOVER NOT AUTHORIZED BY THIS FILE

Target:
- PR #163 branch: feat/consumer-bridge-runtime-diagnostics-20261201
- Runtime source HEAD: 567846e99c5b0ea5e0c2104cd1f0b2a82350b906
- PR worktree: D:\\chatgpr\\AI-Kiwoom-Gateway-Bridge-RUNTIME-DIAG-VERIFY-2
- Current Consumer PID (expected): 4308
- Adapter PID (expected): 16480
- Consumer bind: 127.0.0.1:18766
- Adapter HTTP.sys URL: http://127.0.0.1:18765/

## Why this correction exists

Adapter port 18765 is served through HTTP.sys. The TCP LISTEN socket is owned by PID 4 (System), not by the Adapter process. The HTTP.sys request queue evidence must be used to bind the listener to Adapter PID 16480 and the exact URL group.

Do not assert TCP listener OwningProcess == 16480 for port 18765.

## Read-only preflight command

Run in PowerShell. It does not stop/start processes, write PID files, call HTTP endpoints, or access the DB.

```powershell
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

try {
    $Repo = 'D:\chatgpr\AI-Kiwoom-Gateway'
    $Worktree = 'D:\chatgpr\AI-Kiwoom-Gateway-Bridge-RUNTIME-DIAG-VERIFY-2'
    $Expected = '567846e99c5b0ea5e0c2104cd1f0b2a82350b906'
    $AdapterPid = 16480
    $ConsumerPid = 4308

    # Exact PR worktree source
    $Head = (git -C $Worktree rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'GIT_REV_PARSE_FAILED' }
    if ($Head -ne $Expected) { throw "PR_HEAD_MISMATCH: $Head" }

    $Runner = Join-Path $Worktree '09_Validation\tools\run_consumer_api.py'
    $Core = Join-Path $Worktree '04_Core\src'
    if (-not (Test-Path -LiteralPath $Runner)) { throw 'PR_RUNNER_MISSING' }
    if (-not (Test-Path -LiteralPath $Core)) { throw 'PR_CORE_MISSING' }

    # Current Consumer identity and canonical PID metadata
    $Consumer = Get-CimInstance Win32_Process -Filter "ProcessId = $ConsumerPid"
    if (-not $Consumer) { throw 'CURRENT_CONSUMER_NOT_FOUND' }
    if ($Consumer.CommandLine -notmatch 'run_consumer_api[.]py') { throw "CURRENT_CONSUMER_COMMAND_MISMATCH: $($Consumer.CommandLine)" }

    $PidPath = Join-Path $Repo 'runtime_data\ops\pids\consumer.json'
    $PidRecord = Get-Content -LiteralPath $PidPath -Raw | ConvertFrom-Json
    if ([int]$PidRecord.pid -ne $ConsumerPid) { throw 'CANONICAL_CONSUMER_PID_RECORD_MISMATCH' }
    if ($PidRecord.marker -and $PidRecord.marker -notmatch 'run_consumer_api[.]py') { throw "CANONICAL_CONSUMER_PID_MARKER_MISMATCH: $($PidRecord.marker)" }

    # Adapter process identity
    $Adapter = Get-CimInstance Win32_Process -Filter "ProcessId = $AdapterPid"
    if (-not $Adapter) { throw 'ADAPTER_PROCESS_NOT_FOUND' }
    if ($Adapter.Name -ne 'AI.Kiwoom.OpenApi.WindowsAdapter.exe') { throw 'ADAPTER_PROCESS_NAME_MISMATCH' }
    if ($Adapter.ExecutablePath -notlike '*AI-Kiwoom-Gateway*05_Adapters*AI.Kiwoom.OpenApi.WindowsAdapter.exe') { throw 'ADAPTER_IMAGE_PATH_MISMATCH' }

    # Safety/config assertions
    $Config = Get-Content (Join-Path $Repo '10_Ops\config\ops_config_v0.1.json') -Raw | ConvertFrom-Json
    if ($Config.mode -ne 'READ_ONLY') { throw 'MODE_NOT_READ_ONLY' }
    if ($Config.safety.execution_enabled -ne $false) { throw 'EXECUTION_NOT_DISABLED' }
    if ($Config.safety.orders_authorized -ne $false) { throw 'ORDERS_NOT_DISABLED' }
    if ($Config.consumer.enabled -ne $true) { throw 'CONSUMER_NOT_ENABLED' }
    if ($Config.consumer.bind_host -ne '127.0.0.1' -or [int]$Config.consumer.port -ne 18766) { throw 'CONSUMER_BIND_MISMATCH' }
    if ($Config.consumer.market_capture.enabled -ne $false) { throw 'MARKET_CAPTURE_MUST_REMAIN_DISABLED' }
    if ($Config.rest.mode -ne 'ON_DEMAND_READ_ONLY') { throw 'REST_MODE_MISMATCH' }

    # Consumer TCP listener must be PID 4308
    $ConsumerListeners = @(Get-NetTCPConnection -LocalPort 18766 -State Listen -ErrorAction Stop)
    if ($ConsumerListeners.Count -ne 1) { throw "CONSUMER_LISTENER_COUNT: $($ConsumerListeners.Count)" }
    if ($ConsumerListeners[0].LocalAddress -ne '127.0.0.1') { throw 'CONSUMER_LISTENER_ADDRESS_MISMATCH' }
    if ([int]$ConsumerListeners[0].OwningProcess -ne $ConsumerPid) { throw "CONSUMER_LISTENER_PID_MISMATCH: $($ConsumerListeners[0].OwningProcess)" }

    # Adapter TCP listener is HTTP.sys PID 4, bound to the Adapter request queue.
    $AdapterListeners = @(Get-NetTCPConnection -LocalPort 18765 -State Listen -ErrorAction Stop)
    if ($AdapterListeners.Count -ne 1) { throw "ADAPTER_LISTENER_COUNT: $($AdapterListeners.Count)" }
    if ($AdapterListeners[0].LocalAddress -ne '127.0.0.1') { throw 'ADAPTER_LISTENER_ADDRESS_MISMATCH' }
    if ([int]$AdapterListeners[0].OwningProcess -ne 4) { throw "ADAPTER_HTTP_SYS_LISTENER_EXPECTED_PID4: $($AdapterListeners[0].OwningProcess)" }

    $HttpState = (& netsh http show servicestate view=requestq verbose=yes 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw 'HTTP_SYS_SERVICESTATE_QUERY_FAILED' }
    if ($HttpState -notmatch '(?m)ID:\s*16480') { throw 'HTTP_SYS_ADAPTER_PID_NOT_FOUND' }
    if ($HttpState -notmatch '(?im)HTTP://127[.]0[.]0[.]1:18765') { throw 'HTTP_SYS_ADAPTER_URL_NOT_FOUND' }
    if ($HttpState -notmatch '(?im)AI[.]Kiwoom[.]OpenApi[.]WindowsAdapter[.]exe') { throw 'HTTP_SYS_ADAPTER_IMAGE_NOT_FOUND' }

    [pscustomobject]@{
        result = 'READ_ONLY_PREFLIGHT_PASS'
        pr_head = $Head
        consumer_pid = $ConsumerPid
        consumer_listener_pid = [int]$ConsumerListeners[0].OwningProcess
        adapter_pid = $AdapterPid
        adapter_tcp_listener_pid = [int]$AdapterListeners[0].OwningProcess
        adapter_http_sys_queue_pid = $AdapterPid
        adapter_http_sys_url = 'http://127.0.0.1:18765/'
        execution_enabled = $Config.safety.execution_enabled
        orders_authorized = $Config.safety.orders_authorized
        market_capture_enabled = $Config.consumer.market_capture.enabled
        canonical_pid_file = $PidPath
        pr_runner = $Runner
        pr_core = $Core
    } | Format-List

    Write-Host 'NO_LIFECYCLE_OR_HTTP_REQUEST_PERFORMED' -ForegroundColor Green
}
catch {
    Write-Error -ErrorRecord $_
    throw
}
```

## What a PASS means

It establishes only the read-only preconditions at the time the command was run. It does not authorize or execute Consumer termination or replacement. Preflight must be repeated immediately before any future controlled cutover because PIDs, listeners, config, and branch HEAD can change.

## Mandatory cutover boundary

The next step is a separately approved operation because it will:
- terminate Consumer PID 4308;
- cause a brief Consumer API outage;
- start a new Consumer which starts its Futures and Stock bridge background tasks;
- begin new bridge polling/stream consumption against the unchanged Adapter at 127.0.0.1:18765.

Do not run `restart_consumer.ps1`; it starts canonical source and overwrites the canonical PID record.

Do not run the cutover block unless the user explicitly approves the disruptive operation after seeing the successful preflight output. No diagnostic GET belongs in preflight. The one-shot diagnostic GET remains reserved for post-cutover.

PR remains Draft/Open/Unmerged. No main change, GitHub Actions, DB access, REST credential use, or order execution.
