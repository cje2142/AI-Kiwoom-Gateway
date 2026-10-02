param([switch]$Json)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")

$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

$sharedConfigPath = Join-Path $repo "10_Ops\config\shared_gateway_runtime_v0.1.json"
if (-not (Test-Path $sharedConfigPath)) { throw "Shared runtime config missing: $sharedConfigPath" }
$shared = Get-Content -Raw $sharedConfigPath | ConvertFrom-Json

$statusText = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "status_gateway.ps1") -Json
$statusExit = $LASTEXITCODE
if ($statusExit -notin @(0,1,2)) { throw "status_gateway failed: exit=$statusExit" }
$status = ($statusText | Out-String) | ConvertFrom-Json

$tz = [TimeZoneInfo]::FindSystemTimeZoneById([string]$shared.timezone_windows)
$nowUtc = [DateTimeOffset]::UtcNow
$nowKst = [TimeZoneInfo]::ConvertTime($nowUtc, $tz)
$windowMin = [int]$shared.protected_window_minutes

$activeCheckpoint = $null
$nearestDelta = $null
foreach ($value in @($shared.protected_checkpoints_kst)) {
    $parts = ([string]$value).Split(":")
    $candidate = [DateTimeOffset]::new(
        $nowKst.Year, $nowKst.Month, $nowKst.Day,
        [int]$parts[0], [int]$parts[1], 0,
        $nowKst.Offset
    )
    $delta = [Math]::Abs(($nowKst - $candidate).TotalMinutes)
    if ($delta -le $windowMin -and ($null -eq $nearestDelta -or $delta -lt $nearestDelta)) {
        $nearestDelta = $delta
        $activeCheckpoint = [string]$value
    }
}

$adapterHealthy = (
    [string]$status.adapter.process_state -eq "RUNNING" -and
    $status.adapter.health_reachable -eq $true -and
    $status.adapter.connected -eq $true -and
    [string]$status.adapter.server_type -eq "PRODUCTION" -and
    $status.adapter.realtime_registered -eq $true -and
    $status.adapter.execution_enabled -eq $false
)
$consumerHealthy = (
    [string]$status.consumer.process_state -eq "RUNNING" -and
    $status.consumer.health_reachable -eq $true -and
    [string]$status.consumer.health_status -eq "READY" -and
    $status.consumer.execution_enabled -eq $false
)
$gatewayReusable = $adapterHealthy

$lowestFailedLayer = "NONE"
$recommendedAction = "REUSE_SESSION"

if ([string]$status.adapter.process_state -ne "RUNNING" -or -not $status.adapter.health_reachable) {
    $lowestFailedLayer = "ADAPTER"
    $recommendedAction = "ADAPTER_RECOVERY"
} elseif (-not $status.adapter.connected) {
    $lowestFailedLayer = "OPENAPI_LOGIN"
    $recommendedAction = "OPENAPI_RELOGIN"
} elseif ([string]$status.adapter.server_type -ne "PRODUCTION" -or -not $status.adapter.realtime_registered) {
    $lowestFailedLayer = "ADAPTER"
    $recommendedAction = "ADAPTER_RECOVERY"
} elseif (-not $consumerHealthy) {
    $lowestFailedLayer = "CONSUMER"
    $recommendedAction = "CONSUMER_RECONNECT"
}

$result = [ordered]@{
    schema_version = [string]$shared.schema_version
    generated_at_utc = $nowUtc.ToString("o")
    generated_at_kst = $nowKst.ToString("o")
    lifecycle_owner = [string]$shared.lifecycle_owner
    known_consumers = @($shared.known_consumers)
    gateway = [ordered]@{
        overall = [string]$status.overall
        reusable_session = $gatewayReusable
        lowest_failed_layer = $lowestFailedLayer
        recommended_action = $recommendedAction
    }
    adapter = [ordered]@{
        process_state = [string]$status.adapter.process_state
        pid = $status.adapter.pid
        connected = [bool]$status.adapter.connected
        server_type = $status.adapter.server_type
        front_future_code = $status.adapter.front_future_code
        realtime_registered = [bool]$status.adapter.realtime_registered
        last_realtime_at = $status.adapter.last_realtime_at
        execution_enabled = [bool]$status.adapter.execution_enabled
    }
    consumer = [ordered]@{
        process_state = [string]$status.consumer.process_state
        pid = $status.consumer.pid
        health_reachable = [bool]$status.consumer.health_reachable
        health_status = $status.consumer.health_status
        healthy_for_shared_use = $consumerHealthy
    }
    protected_checkpoint = [ordered]@{
        active = ($null -ne $activeCheckpoint)
        checkpoint_kst = $activeCheckpoint
        window_minutes = $windowMin
    }
    safety = [ordered]@{
        read_only = $true
        execution_enabled = $false
        orders_authorized = $false
        runtime_execution_safe = [bool]$status.safety.runtime_execution_safe
    }
}

$stateDir = Join-Path $paths.Root "state"
if (-not (Test-Path $stateDir)) { New-Item -ItemType Directory -Path $stateDir -Force | Out-Null }
$statePath = Join-Path $stateDir "shared_gateway_state.json"
$result | ConvertTo-Json -Depth 10 | Set-Content -Encoding UTF8 $statePath
Write-OpsLog $paths ("SHARED_STATE reusable=" + $gatewayReusable +
    " lowest_failed_layer=" + $lowestFailedLayer +
    " protected=" + ($null -ne $activeCheckpoint))

if ($Json) {
    $result | ConvertTo-Json -Depth 10
} else {
    Write-Host "AI-Kiwoom-Gateway Shared Runtime State"
    Write-Host ("Gateway reusable    : " + $gatewayReusable)
    Write-Host ("Lowest failed layer : " + $lowestFailedLayer)
    Write-Host ("Recommended action  : " + $recommendedAction)
    Write-Host ("Protected window    : " + $(if ($null -ne $activeCheckpoint) { $activeCheckpoint } else { "none" }))
    Write-Host ("State file          : " + $statePath)
}
