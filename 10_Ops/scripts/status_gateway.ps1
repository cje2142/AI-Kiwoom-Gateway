param([switch]$Json)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

$adapterProcess = Get-ManagedProcessState $paths "adapter"
$consumerProcess = Get-ManagedProcessState $paths "consumer"
$adapterBase = "http://$($config.adapter.bind_host):$($config.adapter.port)"
$consumerBase = "http://$($config.consumer.bind_host):$($config.consumer.port)"
$notRunning = [pscustomobject]@{ Ok=$false; Body=$null; Error="PROCESS_NOT_RUNNING" }

if ($adapterProcess.State -eq "RUNNING") {
    $adapterHealth = Invoke-LocalJson ($adapterBase + "/health")
    $adapterStatus = Invoke-LocalJson ($adapterBase + "/status")
} else {
    $adapterHealth = $notRunning
    $adapterStatus = $notRunning
}
if ($consumerProcess.State -eq "RUNNING") {
    $consumerHealth = Invoke-LocalJson ($consumerBase + "/health")
} else {
    $consumerHealth = $notRunning
}
$keyPresent = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable([string]$config.rest.app_key_env))
$secretPresent = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable([string]$config.rest.app_secret_env))
$restCredentials = $keyPresent -and $secretPresent

$executionSafe = $true
if ($adapterStatus.Ok -and $adapterStatus.Body.ExecutionEnabled -ne $false) { $executionSafe = $false }
if ($consumerHealth.Ok -and $consumerHealth.Body.execution_enabled -ne $false) { $executionSafe = $false }
if ($consumerHealth.Ok -and $consumerHealth.Body.read_only -ne $true) { $executionSafe = $false }

$connected = $adapterStatus.Ok -and ($adapterStatus.Body.Connected -eq $true)
$production = $adapterStatus.Ok -and ([string]$adapterStatus.Body.ServerType -eq "PRODUCTION")
$realtime = $adapterStatus.Ok -and ($adapterStatus.Body.RealtimeRegistered -eq $true)
$consumerReady = $consumerHealth.Ok -and $consumerProcess.State -eq "RUNNING"

$reasonCodes = @()
if (-not $executionSafe) { $reasonCodes += "SAFETY_RUNTIME_INVARIANT" }
if ($adapterProcess.State -notin @("RUNNING", "NOT_STARTED")) {
    $reasonCodes += ("ADAPTER_PROCESS_" + [string]$adapterProcess.State)
}
if ($consumerProcess.State -notin @("RUNNING", "NOT_STARTED")) {
    $reasonCodes += ("CONSUMER_PROCESS_" + [string]$consumerProcess.State)
}
if ($adapterProcess.State -eq "RUNNING" -and -not $adapterHealth.Ok) {
    $reasonCodes += "ADAPTER_HEALTH_UNREACHABLE"
}
if ($adapterProcess.State -eq "RUNNING" -and -not $adapterStatus.Ok) {
    $reasonCodes += "ADAPTER_STATUS_UNREACHABLE"
}
if ($consumerProcess.State -eq "RUNNING" -and -not $consumerHealth.Ok) {
    $reasonCodes += "CONSUMER_HEALTH_UNREACHABLE"
}
if ($adapterStatus.Ok -and [string]$adapterStatus.Body.ServerType -eq "DEMO") {
    $reasonCodes += "SERVER_MISMATCH_DEMO"
}
if ($adapterProcess.State -eq "RUNNING" -and $adapterStatus.Ok -and -not $connected) {
    $reasonCodes += "OPENAPI_NOT_CONNECTED"
}
if ($connected -and -not $production) {
    $reasonCodes += "SERVER_TYPE_NOT_PRODUCTION"
}
if ($connected -and $production -and -not $realtime) {
    $reasonCodes += "REALTIME_NOT_REGISTERED"
}
if ($adapterProcess.State -eq "NOT_STARTED" -xor $consumerProcess.State -eq "NOT_STARTED") {
    $reasonCodes += "PARTIAL_PROCESS_SET"
}

if (-not $executionSafe) {
    $overall = "SAFETY_BLOCK"
} elseif ($adapterProcess.State -eq "NOT_STARTED" -and $consumerProcess.State -eq "NOT_STARTED") {
    $overall = "STOPPED"
} elseif ($adapterProcess.State -ne "RUNNING" -or $consumerProcess.State -ne "RUNNING") {
    $overall = "DEGRADED"
} elseif (-not $adapterHealth.Ok -or -not $adapterStatus.Ok -or -not $consumerHealth.Ok) {
    $overall = "DEGRADED"
} elseif ($adapterStatus.Ok -and ([string]$adapterStatus.Body.ServerType -eq "DEMO")) {
    $overall = "SERVER_MISMATCH_DEMO"
} elseif ($connected -and $production -and $realtime -and $consumerReady) {
    $overall = "READY"
} elseif (-not $connected) {
    $overall = "WAITING_FOR_OPENAPI_LOGIN"
} else {
    $overall = "DEGRADED"
}
$report = [ordered]@{
    ops_version = [string]$config.version
    overall = $overall
    reason_codes = @($reasonCodes | Select-Object -Unique)
    safety = [ordered]@{
        read_only = $true
        execution_enabled = $false
        runtime_execution_safe = $executionSafe
        orders_authorized = $false
        localhost_only = $true
    }
    adapter = [ordered]@{
        process_state = $adapterProcess.State
        pid = $adapterProcess.Pid
        health_reachable = $adapterHealth.Ok
        health_error = $adapterHealth.Error
        state = if ($adapterStatus.Ok) { $adapterStatus.Body.State } else { $null }
        connected = if ($adapterStatus.Ok) { $adapterStatus.Body.Connected } else { $false }
        server_type = if ($adapterStatus.Ok) { $adapterStatus.Body.ServerType } else { $null }
        front_future_code = if ($adapterStatus.Ok) { $adapterStatus.Body.FrontFutureCode } else { $null }
        front_future_name = if ($adapterStatus.Ok) { $adapterStatus.Body.FrontFutureName } else { $null }
        realtime_registered = if ($adapterStatus.Ok) { $adapterStatus.Body.RealtimeRegistered } else { $false }
        last_realtime_at = if ($adapterStatus.Ok) { $adapterStatus.Body.LastRealtimeAt } else { $null }
        execution_enabled = if ($adapterStatus.Ok) { $adapterStatus.Body.ExecutionEnabled } else { $false }
    }
    consumer = [ordered]@{
        process_state = $consumerProcess.State
        pid = $consumerProcess.Pid
        health_reachable = $consumerHealth.Ok
        health_error = $consumerHealth.Error
        health_status = if ($consumerHealth.Ok) { $consumerHealth.Body.status } else { $null }
        read_only = if ($consumerHealth.Ok) { $consumerHealth.Body.read_only } else { $null }
        execution_enabled = if ($consumerHealth.Ok) { $consumerHealth.Body.execution_enabled } else { $null }
    }
    rest = [ordered]@{
        mode = [string]$config.rest.mode
        credential_env_present = $restCredentials
        secrets_logged = $false
    }
    retention = [ordered]@{
        days = [int]$config.runtime.retention_days
        apply_enabled = [bool]$config.runtime.retention_apply_enabled
    }
}
Write-OpsLog $paths "STATUS overall=$overall adapter=$($adapterProcess.State) consumer=$($consumerProcess.State) execution_safe=$executionSafe"

if ($Json) {
    $report | ConvertTo-Json -Depth 8
} else {
    Write-Host "AI-Kiwoom-Gateway Ops Foundation v0.1"
    Write-Host ("Overall            : " + $overall)
    Write-Host ("Reason codes       : " + $(if (@($reasonCodes).Count -eq 0) { "(none)" } else { ($reasonCodes -join ",") }))
    Write-Host "ExecutionEnabled   : false (enforced)"
    Write-Host ("Adapter process    : " + $adapterProcess.State)
    Write-Host ("OpenAPI Connected  : " + $connected)
    Write-Host ("ServerType         : " + $(if ($adapterStatus.Ok) { $adapterStatus.Body.ServerType } else { "(unreachable)" }))
    Write-Host ("Front Future       : " + $(if ($adapterStatus.Ok) { $adapterStatus.Body.FrontFutureCode } else { "(unknown)" }))
    Write-Host ("RealtimeRegistered : " + $realtime)
    Write-Host ("Consumer process   : " + $consumerProcess.State)
    Write-Host ("Consumer health    : " + $(if ($consumerHealth.Ok) { $consumerHealth.Body.status } else { "(unreachable)" }))
    Write-Host ("REST runtime       : " + $config.rest.mode)
    Write-Host ("REST credentials   : " + $(if ($restCredentials) { "PRESENT (values hidden)" } else { "NOT PRESENT" }))
    Write-Host ("Retention          : " + $config.runtime.retention_days + " days / apply=" + $config.runtime.retention_apply_enabled)
}

if ($overall -eq "SAFETY_BLOCK") { exit 2 }
if ($overall -in @("DEGRADED", "SERVER_MISMATCH_DEMO")) { exit 1 }
exit 0
