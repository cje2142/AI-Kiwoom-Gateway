param([switch]$Json, [switch]$NoPersist)

. (Join-Path $PSScriptRoot "Monitor.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$opsPaths = Initialize-OpsRuntime $repo $config
$runtimeMetricsDir = Initialize-CoreRuntimeMetrics $opsPaths
Assert-OpsSafety $repo $config
if ($config.monitor.enabled -ne $true) { throw "Ops monitor is disabled" }
if ($config.monitor.auto_recovery_enabled -ne $false) {
    throw "Batch 2 monitor must remain observation-only"
}
$monitorPaths = Initialize-MonitorRuntime $repo $config
$now = [DateTimeOffset]::UtcNow

$statusText = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "status_gateway.ps1") -Json
$statusExitCode = $LASTEXITCODE
if ($statusExitCode -notin @(0, 1, 2)) {
    throw "status_gateway JSON collection failed with unexpected exit code $statusExitCode"
}
try {
    $status = ($statusText | Out-String) | ConvertFrom-Json
} catch {
    throw "status_gateway JSON parse failed: $($_.Exception.Message)"
}

$adapterBase = "http://$($config.adapter.bind_host):$($config.adapter.port)"
if ($status.adapter.process_state -eq "RUNNING") {
    $adapterRaw = Invoke-LocalJson ($adapterBase + "/status")
} else {
    $adapterRaw = [pscustomobject]@{ Ok=$false; Body=$null; Error="PROCESS_NOT_RUNNING" }
}
$previous = Read-MonitorState $monitorPaths.StateFile
$counters = New-EmptyCounters
if ($null -ne $previous -and $null -ne $previous.counters) {
    foreach ($name in @(
        "samples","process_down_events","endpoint_failure_events",
        "openapi_disconnect_events","openapi_reconnect_events","safety_block_events"
    )) {
        $counters[$name] = [long]$previous.counters.$name
    }
}
$counters.samples = [long]$counters.samples + 1

$adapterDown = $status.adapter.process_state -in @("STALE_PID","PID_MISMATCH")
$consumerDown = $status.consumer.process_state -in @("STALE_PID","PID_MISMATCH")
$processDown = $adapterDown -or $consumerDown
$endpointFailure = (
    ($status.adapter.process_state -eq "RUNNING" -and -not $status.adapter.health_reachable) -or
    ($status.consumer.process_state -eq "RUNNING" -and -not $status.consumer.health_reachable)
)
$disconnect = $status.adapter.process_state -eq "RUNNING" -and
    $status.adapter.state -eq "READY" -and -not $status.adapter.connected
$safetyBlock = $status.overall -eq "SAFETY_BLOCK"

if ($null -ne $previous) {
    if ($processDown -and -not [bool]$previous.signals.process_down_detected) {
        $counters.process_down_events++
    }
    if ($endpointFailure -and -not [bool]$previous.signals.endpoint_failure_detected) {
        $counters.endpoint_failure_events++
    }
    if ([bool]$previous.adapter.connected -and -not [bool]$status.adapter.connected -and
        $status.adapter.process_state -eq "RUNNING") {
        $counters.openapi_disconnect_events++
    }
    if (-not [bool]$previous.adapter.connected -and [bool]$status.adapter.connected -and
        [bool]$previous.ever_connected) {
        $counters.openapi_reconnect_events++
    }
    if ($safetyBlock -and -not [bool]$previous.signals.safety_block_detected) {
        $counters.safety_block_events++
    }
}

$adapterProcess = Get-ProcessMetric $status.adapter.pid
$consumerProcess = Get-ProcessMetric $status.consumer.pid
$elapsedSec = 0.0
if ($null -ne $previous) {
    try {
        $prevAt = [DateTimeOffset]::Parse([string]$previous.sampled_at_utc)
        $elapsedSec = ($now - $prevAt).TotalSeconds
    } catch { $elapsedSec = 0.0 }
}
$adapterCpu = $null
$consumerCpu = $null
if ($null -ne $previous -and $null -ne $previous.process_metrics) {
    $adapterCpu = Get-CpuPercent $adapterProcess $previous.process_metrics.adapter $elapsedSec
    $consumerCpu = Get-CpuPercent $consumerProcess $previous.process_metrics.consumer $elapsedSec
}
if ($null -ne $adapterProcess) { $adapterProcess["cpu_percent"] = $adapterCpu }
if ($null -ne $consumerProcess) { $consumerProcess["cpu_percent"] = $consumerCpu }

$dataRoot = Join-Path $repo ([string]$config.runtime.data_root)
$runtime = Get-RuntimeDataMetric $dataRoot $opsPaths.Root
$coreRuntimeMetrics = Get-CoreRuntimeMetrics $runtimeMetricsDir
$disk = Get-DiskMetric $repo
$realtimeAge = Get-RealtimeAgeSeconds $status.adapter.last_realtime_at
$realtimeAgeState = "NOT_APPLICABLE"
if ($status.adapter.connected -and $status.adapter.server_type -eq "PRODUCTION" -and
    $status.adapter.realtime_registered) {
    if ($null -eq $realtimeAge) {
        $realtimeAgeState = "NO_EVENT_OBSERVED"
    } elseif ($config.monitor.realtime_age_alerts_enabled -ne $true) {
        $realtimeAgeState = "OBSERVED_ONLY"
    } elseif ($realtimeAge -ge [double]$config.monitor.realtime_critical_age_sec) {
        $realtimeAgeState = "CRITICAL"
    } elseif ($realtimeAge -ge [double]$config.monitor.realtime_warn_age_sec) {
        $realtimeAgeState = "WARN"
    } else {
        $realtimeAgeState = "OK"
    }
}
$lastError = $null
$adapterSequence = $null
$adapterUpdatedAt = $null
if ($adapterRaw.Ok) {
    $lastError = $adapterRaw.Body.LastError
    $adapterSequence = $adapterRaw.Body.AdapterSequence
    $adapterUpdatedAt = $adapterRaw.Body.UpdatedAt
}

$sample = [ordered]@{
    schema_version = "0.1"
    sampled_at_utc = $now.ToString("o")
    overall = [string]$status.overall
    status_exit_code = [int]$statusExitCode
    status_reason_codes = @($status.reason_codes)
    observation_only = $true
    auto_recovery_enabled = $false
    safety = $status.safety
    signals = [ordered]@{
        process_down_detected = $processDown
        endpoint_failure_detected = $endpointFailure
        openapi_disconnect_detected = $disconnect
        safety_block_detected = $safetyBlock
        realtime_age_state = $realtimeAgeState
    }
    adapter = [ordered]@{
        process_state = $status.adapter.process_state
        health_reachable = $status.adapter.health_reachable
        connected = $status.adapter.connected
        server_type = $status.adapter.server_type
        front_future_code = $status.adapter.front_future_code
        front_future_name = $status.adapter.front_future_name
        realtime_registered = $status.adapter.realtime_registered
        last_realtime_at = $status.adapter.last_realtime_at
        realtime_age_sec = $realtimeAge
        adapter_sequence = $adapterSequence
        updated_at = $adapterUpdatedAt
        last_error = $lastError
    }
    consumer = [ordered]@{
        process_state = $status.consumer.process_state
        health_reachable = $status.consumer.health_reachable
        health_status = $status.consumer.health_status
        read_only = $status.consumer.read_only
        execution_enabled = $status.consumer.execution_enabled
    }
    process_metrics = [ordered]@{
        adapter = $adapterProcess
        consumer = $consumerProcess
    }
    runtime_data = $runtime
    disk = $disk
    counters = $counters
    runtime_instrumentation = $coreRuntimeMetrics
    unavailable_metrics = [ordered]@{
        provider_logical_rest_error_count = $null
        reason = "PROVIDER_LOGICAL_ERROR_COUNT_NOT_EXPOSED_AT_HTTP_TRANSPORT_SCOPE"
    }
    monitor_config = [ordered]@{
        sample_interval_sec = [int]$config.monitor.sample_interval_sec
        realtime_age_alerts_enabled = [bool]$config.monitor.realtime_age_alerts_enabled
        realtime_warn_age_sec = [int]$config.monitor.realtime_warn_age_sec
        realtime_critical_age_sec = [int]$config.monitor.realtime_critical_age_sec
        threshold_status = [string]$config.monitor.threshold_status
    }
}

$everConnected = [bool]$status.adapter.connected
if ($null -ne $previous -and [bool]$previous.ever_connected) { $everConnected = $true }
$state = [ordered]@{
    sampled_at_utc = $sample.sampled_at_utc
    ever_connected = $everConnected
    adapter = [ordered]@{ connected = [bool]$status.adapter.connected }
    signals = $sample.signals
    counters = $counters
    process_metrics = $sample.process_metrics
}

$metricPath = $null
if (-not $NoPersist) {
    $metricPath = Append-MonitorMetric $monitorPaths.Metrics $sample
    Save-MonitorState $monitorPaths.StateFile $state
    Write-OpsLog $opsPaths ("MONITOR overall=" + $sample.overall +
        " process_down=" + $processDown +
        " endpoint_failure=" + $endpointFailure +
        " disconnect=" + $disconnect +
        " realtime_age_state=" + $realtimeAgeState)
}

if ($Json) {
    $sample | ConvertTo-Json -Depth 12
    exit 0
}

Write-Host "AI-Kiwoom-Gateway Ops Monitor v0.1"
Write-Host ("Overall             : " + $sample.overall)
Write-Host ("Reason codes        : " + $(if (@($sample.status_reason_codes).Count -eq 0) { "(none)" } else { ($sample.status_reason_codes -join ",") }))
Write-Host ("Process down        : " + $processDown)
Write-Host ("Endpoint failure    : " + $endpointFailure)
Write-Host ("OpenAPI disconnect  : " + $disconnect)
Write-Host ("Realtime age        : " + $(if ($null -eq $realtimeAge) { "(none)" } else { "$realtimeAge sec" }))
Write-Host ("Realtime age state  : " + $realtimeAgeState)
Write-Host ("Runtime data bytes  : " + $runtime.total_bytes)
Write-Host ("Disk free bytes     : " + $(if ($null -eq $disk) { "(unknown)" } else { $disk.free_bytes }))
Write-Host ("Samples             : " + $counters.samples)
Write-Host ("Core metrics        : " + $(if ($coreRuntimeMetrics.available) { "AVAILABLE" } else { "NO SNAPSHOT" }))
if ($coreRuntimeMetrics.available) {
    Write-Host ("REST errors         : " + $coreRuntimeMetrics.rest.failure_count + " / retry=" + $coreRuntimeMetrics.rest.retry_count + " / backoff=" + $coreRuntimeMetrics.rest.backoff_count)
    Write-Host ("SQLite write fails  : " + $coreRuntimeMetrics.sqlite.write_failure_count)
}
Write-Host ("Auto recovery       : DISABLED")
if ($null -ne $metricPath) { Write-Host ("Metric file         : " + $metricPath) }
