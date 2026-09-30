param([string]$RunId = "")

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

if ($config.monitor.auto_recovery_enabled -ne $false -or
    $config.shadow.automatic_recovery_enabled -ne $false) {
    throw "Failure/Recovery test requires automatic recovery to remain disabled"
}

if ([string]::IsNullOrWhiteSpace($RunId)) {
    $RunId = (Get-Date -Format "yyyyMMdd_HHmmss") + "_failure_recovery"
}

$runRoot = Join-Path $paths.Root "failure_recovery_runs"
$runDir = Join-Path $runRoot $RunId
if (Test-Path $runDir) { throw "Failure/Recovery run already exists: $runDir" }
New-Item -ItemType Directory -Path $runDir -Force | Out-Null
$summaryPath = Join-Path $runDir "summary.json"
$startedAt = [DateTimeOffset]::UtcNow
$results = [System.Collections.Generic.List[object]]::new()
function Add-ScenarioResult {
    param([string]$Name, [bool]$Passed, [string]$Expected, [string]$Observed)
    $results.Add([pscustomobject]@{
        name = $Name
        passed = $Passed
        expected = $Expected
        observed = $Observed
    })
}

function Assert-CleanStoppedBaseline {
    $json = & (Join-Path $PSScriptRoot "status_gateway.ps1") -Json 2>$null
    $status = $json | ConvertFrom-Json
    if ($status.overall -ne "STOPPED") {
        throw "Failure/Recovery test requires STOPPED baseline; got $($status.overall)"
    }
    if ($status.safety.execution_enabled -ne $false -or
        $status.safety.orders_authorized -ne $false) {
        throw "Failure/Recovery safety baseline failed"
    }
    $key = [Environment]::GetEnvironmentVariable([string]$config.rest.app_key_env)
    $secret = [Environment]::GetEnvironmentVariable([string]$config.rest.app_secret_env)
    if (-not [string]::IsNullOrWhiteSpace($key) -or
        -not [string]::IsNullOrWhiteSpace($secret)) {
        throw "REST credentials must not be present for offline Failure/Recovery test"
    }
}
function Cleanup-TestArtifacts {
    foreach ($role in @("adapter", "consumer")) {
        $state = Get-ManagedProcessState $paths $role
        if ($state.State -eq "RUNNING" -and $state.Verified) {
            try { Stop-Process -Id $state.Pid -Force -ErrorAction Stop } catch { }
        }
        Remove-PidRecord $paths $role
    }
}

function Start-DummySleepProcess {
    $args = @("-NoProfile", "-Command", "Start-Sleep -Seconds 120")
    return Start-Process -FilePath "powershell.exe" -ArgumentList $args -PassThru -WindowStyle Hidden
}

function Start-DummyListener {
    param([int]$Port)
    $python = Get-PythonExecutable
    $listenerScript = Join-Path $runDir "dummy_listener.py"
    @(
        "import socket, sys"
        "port = int(sys.argv[1])"
        "s = socket.socket()"
        "s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)"
        "s.bind(('127.0.0.1', port))"
        "s.listen(8)"
        "while True:"
        "    c, _ = s.accept()"
        "    c.close()"
    ) | Set-Content -Path $listenerScript -Encoding UTF8
    return Start-Process -FilePath $python -ArgumentList @($listenerScript, [string]$Port) -PassThru -WindowStyle Hidden
}

Assert-CleanStoppedBaseline
Write-OpsLog $paths "FAILURE_RECOVERY_TEST start run_id=$RunId auto_recovery=false"
try {
    # 1. Stale PID detection and safe cleanup.
    $fakePid = 2147483000
    [ordered]@{
        role = "adapter"
        pid = $fakePid
        marker = "AI.Kiwoom.OpenApi.WindowsAdapter.exe"
        started_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    } | ConvertTo-Json | Set-Content -Path (Get-PidFile $paths "adapter") -Encoding UTF8

    $before = Get-ManagedProcessState $paths "adapter"
    $stopOutput = (& (Join-Path $PSScriptRoot "stop_gateway.ps1") 2>&1 | Out-String)
    $after = Get-ManagedProcessState $paths "adapter"
    $pass = ($before.State -eq "STALE_PID" -and $after.State -eq "NOT_STARTED")
    Add-ScenarioResult "STALE_PID_CLEANUP" $pass "STALE_PID detected; stop removes record without terminating another process" ("before=" + $before.State + " after=" + $after.State + " output=" + $stopOutput.Trim())

    # 2. PID mismatch refuses termination.
    $dummy = Start-DummySleepProcess
    Start-Sleep -Milliseconds 500
    [ordered]@{
        role = "consumer"
        pid = $dummy.Id
        marker = "run_consumer_api.py"
        started_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    } | ConvertTo-Json | Set-Content -Path (Get-PidFile $paths "consumer") -Encoding UTF8

    $mismatch = Get-ManagedProcessState $paths "consumer"
    $refused = $false
    $refusalText = ""
    try {
        & (Join-Path $PSScriptRoot "stop_gateway.ps1") 2>&1 | Out-Null
    } catch {
        $refused = $true
        $refusalText = $_.Exception.Message
    }
    $dummyAlive = $null -ne (Get-Process -Id $dummy.Id -ErrorAction SilentlyContinue)
    $pass = ($mismatch.State -eq "PID_MISMATCH" -and $refused -and $dummyAlive)
    Add-ScenarioResult "PID_MISMATCH_REFUSAL" $pass "Mismatched PID is not terminated and stop fails closed" ("state=" + $mismatch.State + " refused=" + $refused + " dummy_alive=" + $dummyAlive + " error=" + $refusalText)
    Remove-PidRecord $paths "consumer"
    if ($dummyAlive) { Stop-Process -Id $dummy.Id -Force -ErrorAction SilentlyContinue }

    # 3. Unmanaged adapter port conflict blocks startup.
    $listener = Start-DummyListener ([int]$config.adapter.port)
    Start-Sleep -Milliseconds 700
    $portOpen = Test-TcpPortOpen ([string]$config.adapter.bind_host) ([int]$config.adapter.port)
    $startFailed = $false
    $startText = ""
    try {
        & (Join-Path $PSScriptRoot "start_gateway.ps1") -NoLoginRequest 2>&1 | Out-Null
    } catch {
        $startFailed = $true
        $startText = $_.Exception.Message
    }
    $adapterState = Get-ManagedProcessState $paths "adapter"
    $consumerState = Get-ManagedProcessState $paths "consumer"
    $pass = ($portOpen -and $startFailed -and
        $startText -like "*already in use by an unmanaged process*" -and
        $adapterState.State -eq "NOT_STARTED" -and
        $consumerState.State -eq "NOT_STARTED")
    Add-ScenarioResult "UNMANAGED_PORT_CONFLICT" $pass "Startup refuses unmanaged process on adapter localhost port" ("port_open=" + $portOpen + " start_failed=" + $startFailed + " adapter=" + $adapterState.State + " consumer=" + $consumerState.State + " error=" + $startText)
    Stop-Process -Id $listener.Id -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 500

    # 4. Consumer crash and manual restart.
    & (Join-Path $PSScriptRoot "start_gateway.ps1") -NoLoginRequest | Out-Null
    $adapterBeforeConsumerCrash = Get-ManagedProcessState $paths "adapter"
    $consumerBefore = Get-ManagedProcessState $paths "consumer"
    Stop-Process -Id $consumerBefore.Pid -Force -ErrorAction Stop
    Start-Sleep -Milliseconds 800
    $consumerCrashed = Get-ManagedProcessState $paths "consumer"
    & (Join-Path $PSScriptRoot "start_gateway.ps1") -NoLoginRequest | Out-Null
    $consumerAfter = Get-ManagedProcessState $paths "consumer"
    $adapterAfterConsumerRestart = Get-ManagedProcessState $paths "adapter"
    $pass = ($consumerBefore.State -eq "RUNNING" -and
        $consumerCrashed.State -eq "STALE_PID" -and
        $consumerAfter.State -eq "RUNNING" -and
        $consumerAfter.Pid -ne $consumerBefore.Pid -and
        $adapterBeforeConsumerCrash.Pid -eq $adapterAfterConsumerRestart.Pid)
    Add-ScenarioResult "CONSUMER_CRASH_MANUAL_RESTART" $pass "Consumer crash becomes STALE_PID; manual start restarts only consumer" ("before_pid=" + $consumerBefore.Pid + " crashed=" + $consumerCrashed.State + " after_pid=" + $consumerAfter.Pid + " adapter_pid_unchanged=" + ($adapterBeforeConsumerCrash.Pid -eq $adapterAfterConsumerRestart.Pid))

    # 5. Adapter crash and manual restart.
    $adapterBefore = Get-ManagedProcessState $paths "adapter"
    $consumerBeforeAdapterCrash = Get-ManagedProcessState $paths "consumer"
    Stop-Process -Id $adapterBefore.Pid -Force -ErrorAction Stop
    Start-Sleep -Milliseconds 1000
    $adapterCrashed = Get-ManagedProcessState $paths "adapter"
    & (Join-Path $PSScriptRoot "start_gateway.ps1") -NoLoginRequest | Out-Null
    $adapterAfter = Get-ManagedProcessState $paths "adapter"
    $consumerAfterAdapterRestart = Get-ManagedProcessState $paths "consumer"
    $pass = ($adapterBefore.State -eq "RUNNING" -and
        $adapterCrashed.State -eq "STALE_PID" -and
        $adapterAfter.State -eq "RUNNING" -and
        $adapterAfter.Pid -ne $adapterBefore.Pid -and
        $consumerBeforeAdapterCrash.Pid -eq $consumerAfterAdapterRestart.Pid)
    Add-ScenarioResult "ADAPTER_CRASH_MANUAL_RESTART" $pass "Adapter crash becomes STALE_PID; manual start restarts only adapter without login automation" ("before_pid=" + $adapterBefore.Pid + " crashed=" + $adapterCrashed.State + " after_pid=" + $adapterAfter.Pid + " consumer_pid_unchanged=" + ($consumerBeforeAdapterCrash.Pid -eq $consumerAfterAdapterRestart.Pid))
} finally {
    try { & (Join-Path $PSScriptRoot "stop_gateway.ps1") 2>&1 | Out-Null } catch { }
    Cleanup-TestArtifacts
}
$finalJson = & (Join-Path $PSScriptRoot "status_gateway.ps1") -Json 2>$null
$finalStatus = $finalJson | ConvertFrom-Json
$passedCount = @($results | Where-Object { $_.passed }).Count
$failedCount = @($results | Where-Object { -not $_.passed }).Count

$summary = [ordered]@{
    schema_version = "0.1"
    run_id = $RunId
    started_at_utc = $startedAt.ToString("o")
    stopped_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    scope = "OFFLINE_SAFE_PROCESS_AND_PORT_FAILURE_RECOVERY"
    automatic_recovery_enabled = $false
    execution_enabled = $false
    orders_authorized = $false
    rest_credentials_required = $false
    scenario_count = $results.Count
    passed_scenario_count = $passedCount
    failed_scenario_count = $failedCount
    scenarios = $results
    final_overall = $finalStatus.overall
    verdict = $(if ($failedCount -eq 0 -and $finalStatus.overall -eq "STOPPED") { "PASS" } else { "REVIEW_REQUIRED" })
}
$summary | ConvertTo-Json -Depth 10 | Set-Content -Path $summaryPath -Encoding UTF8
Write-OpsLog $paths ("FAILURE_RECOVERY_TEST complete run_id=" + $RunId + " verdict=" + $summary.verdict + " passed=" + $passedCount + " failed=" + $failedCount)

Write-Host "Failure / Recovery Test"
Write-Host ("Run ID              : " + $RunId)
Write-Host ("Scenarios           : " + $results.Count)
Write-Host ("Passed              : " + $passedCount)
Write-Host ("Failed              : " + $failedCount)
Write-Host "Automatic recovery  : DISABLED"
Write-Host "ExecutionEnabled    : false"
Write-Host ("Final gateway state : " + $finalStatus.overall)
Write-Host ("Verdict             : " + $summary.verdict)
Write-Host ("Summary             : " + $summaryPath)

if ($summary.verdict -ne "PASS") { exit 1 }
exit 0
