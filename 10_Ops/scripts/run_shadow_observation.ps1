param(
    [int]$DurationSeconds = 0,
    [int]$IntervalSec = 0,
    [switch]$SmokeMode,
    [string]$RunId = ""
)

. (Join-Path $PSScriptRoot "Shadow.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$opsPaths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

if ($config.shadow.enabled -ne $true) { throw "Shadow Runtime is disabled" }
if ($config.monitor.auto_recovery_enabled -ne $false -or
    $config.shadow.automatic_recovery_enabled -ne $false) {
    throw "Shadow Runtime requires automatic recovery to remain disabled"
}
if ($config.shadow.store_raw_market_events -ne $false) {
    throw "Shadow Runtime v0.1 must not persist raw market events"
}
if ($DurationSeconds -le 0) { $DurationSeconds = [int]$config.shadow.default_duration_sec }
if ($DurationSeconds -lt 1) { throw "DurationSeconds must be >= 1" }
if ($IntervalSec -le 0) { $IntervalSec = [int]$config.shadow.sample_interval_sec }
if ($IntervalSec -lt 1) { throw "IntervalSec must be >= 1" }

$gate = Get-ShadowStatus
$status = $gate.Status
if ($status.safety.runtime_execution_safe -ne $true -or
    $status.safety.execution_enabled -ne $false -or
    $status.safety.orders_authorized -ne $false) {
    throw "Execution safety gate failed; Shadow Runtime refused"
}

if (-not $SmokeMode) {
    if ($config.shadow.require_production_ready -ne $true) {
        throw "Production Shadow Runtime requires require_production_ready=true"
    }
    if ($status.overall -ne "READY" -or
        $status.adapter.connected -ne $true -or
        $status.adapter.server_type -ne "PRODUCTION" -or
        $status.adapter.realtime_registered -ne $true) {
        throw "Production Shadow Runtime requires READY + PRODUCTION + realtime registration"
    }
}

$shadowRoot = Initialize-ShadowRuntime $repo $config
if ([string]::IsNullOrWhiteSpace($RunId)) { $RunId = New-ShadowRunId }
$paths = New-ShadowRunPaths $shadowRoot $RunId
$startedAt = [DateTimeOffset]::UtcNow
$commit = (& git -C $repo rev-parse HEAD 2>$null | Select-Object -First 1)
$cursorInfo = if ($status.adapter.process_state -eq "RUNNING") {
    Get-RealtimeCursor $config
} else {
    [ordered]@{ available=$false; latest_sequence=0L; error="ADAPTER_NOT_RUNNING" }
}
$cursor = [long]$cursorInfo.latest_sequence

$manifest = [ordered]@{
    schema_version = "0.1"
    run_id = $RunId
    mode = "OPS_SHADOW_OBSERVATION"
    smoke_mode = [bool]$SmokeMode
    started_at_utc = $startedAt.ToString("o")
    planned_duration_sec = $DurationSeconds
    sample_interval_sec = $IntervalSec
    git_commit = [string]$commit
    initial_status = $status
    start_realtime_sequence = $cursor
    realtime_cursor_available = [bool]$cursorInfo.available
    execution_enabled = $false
    orders_authorized = $false
    automatic_recovery_enabled = $false
    gateway_start_stop_managed_by_harness = $false
    openapi_login_managed_by_harness = $false
}
Write-ShadowJson $paths.Manifest $manifest
Write-OpsLog $opsPaths ("SHADOW_START run_id=" + $RunId +
    " smoke=" + [bool]$SmokeMode + " duration_sec=" + $DurationSeconds)

$watch = [Diagnostics.Stopwatch]::StartNew()
$sampleIndex = 0
$previousAdapterProcess = $null
$previousConsumerProcess = $null
$previousSampleAt = $null
$normalCompletion = $false

try {
    while ($true) {
        $sampleIndex++
        $sampleAt = [DateTimeOffset]::UtcNow
        $monitor = Get-ShadowMonitorSample

        if ($monitor.adapter.process_state -eq "RUNNING") {
            $realtime = Get-RealtimeEventDelta $config $cursor ([int]$config.shadow.max_realtime_pages_per_sample)
            if ($realtime.available) { $cursor = [long]$realtime.next_sequence }
        } else {
            $realtime = [ordered]@{
                available=$false; after_sequence=$cursor; next_sequence=$cursor
                latest_sequence=$cursor; event_count=0L; trade_count=0L
                orderbook_count=0L; other_count=0L; overflow_detected=$false
                truncated=$false; pages=0; error="ADAPTER_NOT_RUNNING"
            }
        }

        if ($monitor.consumer.process_state -eq "RUNNING") {
            $quality = Get-ConsumerQualityProbe $config ([string]$monitor.adapter.front_future_code)
        } else {
            $quality = [ordered]@{
                available=$false; reason="CONSUMER_NOT_RUNNING"; events=@()
            }
        }

        $sampleElapsed = 0.0
        if ($null -ne $previousSampleAt) {
            $sampleElapsed = ($sampleAt - $previousSampleAt).TotalSeconds
        }
        $adapterCpu = Get-ShadowCpuPercent $monitor.process_metrics.adapter $previousAdapterProcess $sampleElapsed
        $consumerCpu = Get-ShadowCpuPercent $monitor.process_metrics.consumer $previousConsumerProcess $sampleElapsed

        $sample = [ordered]@{
            schema_version = "0.1"
            run_id = $RunId
            sample_index = $sampleIndex
            sampled_at_utc = $sampleAt.ToString("o")
            elapsed_sec = [math]::Round($watch.Elapsed.TotalSeconds, 3)
            monitor = $monitor
            realtime = $realtime
            quality = $quality
            shadow_cpu = [ordered]@{
                adapter_percent = $adapterCpu
                consumer_percent = $consumerCpu
            }
        }
        Append-ShadowSample $paths.Samples $sample

        $previousAdapterProcess = $monitor.process_metrics.adapter
        $previousConsumerProcess = $monitor.process_metrics.consumer
        $previousSampleAt = $sampleAt

        $localStamp = $sampleAt.ToLocalTime().ToString("HH:mm:ss")
        Write-Host ("{0} sample={1} overall={2} events=+{3} rt_age={4}" -f $localStamp, $sampleIndex, $monitor.overall, $realtime.event_count, $monitor.adapter.realtime_age_sec)

        if ($watch.Elapsed.TotalSeconds -ge $DurationSeconds) { break }
        $remaining = $DurationSeconds - $watch.Elapsed.TotalSeconds
        $sleepSec = [math]::Min([double]$IntervalSec, [math]::Max(0.05, $remaining))
        Start-Sleep -Milliseconds ([int][math]::Ceiling($sleepSec * 1000))
    }

    $normalCompletion = $true
    [DateTimeOffset]::UtcNow.ToString("o") | Set-Content $paths.Complete -Encoding UTF8
} catch {
    $errorRecord = [ordered]@{
        run_id = $RunId
        failed_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
        error_type = $_.Exception.GetType().Name
        error_message = $_.Exception.Message
        execution_enabled = $false
        automatic_recovery_attempted = $false
    }
    Write-ShadowJson (Join-Path $paths.RunDir "error.json") $errorRecord
    Write-OpsLog $opsPaths ("SHADOW_ERROR run_id=" + $RunId +
        " type=" + $errorRecord.error_type)
    throw
} finally {
    $watch.Stop()
}

if ($normalCompletion) {
    $summaryScript = Join-Path $PSScriptRoot "summarize_shadow_run.ps1"
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $summaryScript -RunDir $paths.RunDir
    $summaryExit = $LASTEXITCODE
    Write-OpsLog $opsPaths ("SHADOW_COMPLETE run_id=" + $RunId +
        " summary_exit=" + $summaryExit)
    exit $summaryExit
}
