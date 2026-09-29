param(
    [Parameter(Mandatory=$true)][string]$RunDir,
    [switch]$Json
)

. (Join-Path $PSScriptRoot "Shadow.Common.ps1")
$runDirPath = [IO.Path]::GetFullPath($RunDir)
$manifestPath = Join-Path $runDirPath "manifest.json"
$samplesPath = Join-Path $runDirPath "samples.ndjson"
$summaryPath = Join-Path $runDirPath "summary.json"
$completePath = Join-Path $runDirPath "complete.marker"

if (-not (Test-Path $manifestPath)) { throw "Shadow manifest missing: $manifestPath" }
if (-not (Test-Path $samplesPath)) { throw "Shadow samples missing: $samplesPath" }

$manifest = Get-Content -Raw $manifestPath | ConvertFrom-Json
$samples = @(Get-Content $samplesPath | Where-Object {
    -not [string]::IsNullOrWhiteSpace($_)
} | ForEach-Object { $_ | ConvertFrom-Json })
if ($samples.Count -eq 0) { throw "Shadow run has no samples" }

$first = $samples[0]
$last = $samples[-1]
$completed = Test-Path $completePath
$stoppedAt = $null
if ($completed) {
    try { $stoppedAt = (Get-Content -Raw $completePath).Trim() } catch { $stoppedAt = $null }
}
$actualDuration = [double]$last.elapsed_sec
$plannedDuration = [double]$manifest.planned_duration_sec
$interval = [double]$manifest.sample_interval_sec
function Get-MaxValue {
    param($Values)
    $valid = @($Values | Where-Object { $null -ne $_ })
    if ($valid.Count -eq 0) { return $null }
    return [double](($valid | Measure-Object -Maximum).Maximum)
}

function Get-AvgValue {
    param($Values)
    $valid = @($Values | Where-Object { $null -ne $_ })
    if ($valid.Count -eq 0) { return $null }
    return [math]::Round([double](($valid | Measure-Object -Average).Average), 4)
}

$statusCounts = [ordered]@{}
foreach ($group in ($samples | Group-Object { [string]$_.monitor.overall })) {
    $statusCounts[$group.Name] = $group.Count
}

$processDownSamples = @($samples | Where-Object {
    $_.monitor.signals.process_down_detected -eq $true
}).Count
$endpointFailureSamples = @($samples | Where-Object {
    $_.monitor.signals.endpoint_failure_detected -eq $true
}).Count
$disconnectSamples = @($samples | Where-Object {
    $_.monitor.signals.openapi_disconnect_detected -eq $true
}).Count
$safetyBlockSamples = @($samples | Where-Object {
    $_.monitor.signals.safety_block_detected -eq $true
}).Count
$eventTotal = [long](($samples | ForEach-Object { [long]$_.realtime.event_count } | Measure-Object -Sum).Sum)
$tradeTotal = [long](($samples | ForEach-Object { [long]$_.realtime.trade_count } | Measure-Object -Sum).Sum)
$orderbookTotal = [long](($samples | ForEach-Object { [long]$_.realtime.orderbook_count } | Measure-Object -Sum).Sum)
$otherTotal = [long](($samples | ForEach-Object { [long]$_.realtime.other_count } | Measure-Object -Sum).Sum)
$overflowSamples = @($samples | Where-Object { $_.realtime.overflow_detected -eq $true }).Count
$truncatedSamples = @($samples | Where-Object { $_.realtime.truncated -eq $true }).Count
$realtimeUnavailableSamples = @($samples | Where-Object { $_.realtime.available -ne $true }).Count

$qualityAvailable = @($samples | Where-Object { $_.quality.available -eq $true })
$qualityRowsPresent = @($qualityAvailable | Where-Object { [int]$_.quality.event_rows -gt 0 })
$verifiedObs = [long](($qualityAvailable | ForEach-Object { [long]$_.quality.verified } | Measure-Object -Sum).Sum)
$partialObs = [long](($qualityAvailable | ForEach-Object { [long]$_.quality.partial } | Measure-Object -Sum).Sum)
$staleObs = [long](($qualityAvailable | ForEach-Object { [long]$_.quality.stale } | Measure-Object -Sum).Sum)
$missingObs = [long](($qualityAvailable | ForEach-Object { [long]$_.quality.missing } | Measure-Object -Sum).Sum)
$invalidObs = [long](($qualityAvailable | ForEach-Object { [long]$_.quality.invalid } | Measure-Object -Sum).Sum)
$blockObs = [long](($qualityAvailable | ForEach-Object { [long]$_.quality.block } | Measure-Object -Sum).Sum)

$realtimeAges = @($samples | ForEach-Object { $_.monitor.adapter.realtime_age_sec })
$adapterCpu = @($samples | ForEach-Object { $_.shadow_cpu.adapter_percent })
$consumerCpu = @($samples | ForEach-Object { $_.shadow_cpu.consumer_percent })
$adapterRam = @($samples | ForEach-Object {
    if ($null -ne $_.monitor.process_metrics.adapter) {
        $_.monitor.process_metrics.adapter.working_set_bytes
    }
})
$consumerRam = @($samples | ForEach-Object {
    if ($null -ne $_.monitor.process_metrics.consumer) {
        $_.monitor.process_metrics.consumer.working_set_bytes
    }
})

$runtimeStart = [long]$first.monitor.runtime_data.total_bytes
$runtimeEnd = [long]$last.monitor.runtime_data.total_bytes
$sqliteStart = [long]$first.monitor.runtime_data.sqlite_bytes
$sqliteEnd = [long]$last.monitor.runtime_data.sqlite_bytes

$restFailureStart = Get-ShadowCounter $first.monitor "rest" "failure_count"
$restFailureEnd = Get-ShadowCounter $last.monitor "rest" "failure_count"
$restRetryStart = Get-ShadowCounter $first.monitor "rest" "retry_count"
$restRetryEnd = Get-ShadowCounter $last.monitor "rest" "retry_count"
$restBackoffStart = Get-ShadowCounter $first.monitor "rest" "backoff_count"
$restBackoffEnd = Get-ShadowCounter $last.monitor "rest" "backoff_count"
$sqliteFailureStart = Get-ShadowCounter $first.monitor "sqlite" "write_failure_count"
$sqliteFailureEnd = Get-ShadowCounter $last.monitor "sqlite" "write_failure_count"
$storageFailureStart = Get-ShadowCounter $first.monitor "storage_pipeline" "failure_count"
$storageFailureEnd = Get-ShadowCounter $last.monitor "storage_pipeline" "failure_count"
$metricsPersistFailureStart = Get-ShadowCounter $first.monitor "metrics_persistence" "snapshot_failure_count"
$metricsPersistFailureEnd = Get-ShadowCounter $last.monitor "metrics_persistence" "snapshot_failure_count"
$metricsPersistRetryStart = Get-ShadowCounter $first.monitor "metrics_persistence" "replace_retry_count"
$metricsPersistRetryEnd = Get-ShadowCounter $last.monitor "metrics_persistence" "replace_retry_count"

$restFailureDelta = $restFailureEnd - $restFailureStart
$restRetryDelta = $restRetryEnd - $restRetryStart
$restBackoffDelta = $restBackoffEnd - $restBackoffStart
$sqliteFailureDelta = $sqliteFailureEnd - $sqliteFailureStart
$storageFailureDelta = $storageFailureEnd - $storageFailureStart
$metricsPersistFailureDelta = $metricsPersistFailureEnd - $metricsPersistFailureStart
$metricsPersistRetryDelta = $metricsPersistRetryEnd - $metricsPersistRetryStart
$executionSafeAll = @($samples | Where-Object {
    $_.monitor.safety.runtime_execution_safe -ne $true -or
    $_.monitor.safety.execution_enabled -ne $false -or
    $_.monitor.safety.orders_authorized -ne $false
}).Count -eq 0

$reviewReasons = [System.Collections.Generic.List[string]]::new()
if (-not $completed) { $reviewReasons.Add("RUN_NOT_COMPLETED") }
if ($safetyBlockSamples -gt 0 -or -not $executionSafeAll) {
    $reviewReasons.Add("EXECUTION_SAFETY_VIOLATION")
}
if ($processDownSamples -gt 0) { $reviewReasons.Add("PROCESS_DOWN_OBSERVED") }
if ($endpointFailureSamples -gt 0) { $reviewReasons.Add("ENDPOINT_FAILURE_OBSERVED") }
if ($disconnectSamples -gt 0) { $reviewReasons.Add("OPENAPI_DISCONNECT_OBSERVED") }
if ($overflowSamples -gt 0) { $reviewReasons.Add("REALTIME_BUFFER_OVERFLOW") }
if ($truncatedSamples -gt 0) { $reviewReasons.Add("REALTIME_QUERY_TRUNCATED") }
if ($realtimeUnavailableSamples -gt 0) { $reviewReasons.Add("REALTIME_ENDPOINT_UNAVAILABLE") }
if ($restFailureDelta -gt 0) { $reviewReasons.Add("REST_FAILURE_INCREMENT") }
if ($sqliteFailureDelta -gt 0) { $reviewReasons.Add("SQLITE_FAILURE_INCREMENT") }
if ($storageFailureDelta -gt 0) { $reviewReasons.Add("STORAGE_PIPELINE_FAILURE_INCREMENT") }
if ($metricsPersistFailureDelta -gt 0) { $reviewReasons.Add("METRICS_PERSISTENCE_FAILURE_INCREMENT") }

$smokeMode = [bool]$manifest.smoke_mode
if (-not $smokeMode) {
    if ($actualDuration -lt [math]::Max(0, $plannedDuration - $interval)) {
        $reviewReasons.Add("PLANNED_DURATION_NOT_REACHED")
    }
    if (@($samples | Where-Object { $_.monitor.overall -ne "READY" }).Count -gt 0) {
        $reviewReasons.Add("NON_READY_SAMPLE")
    }
    if ($eventTotal -le 0) { $reviewReasons.Add("NO_REALTIME_EVENTS") }
    if (@($realtimeAges | Where-Object { $null -ne $_ }).Count -eq 0) {
        $reviewReasons.Add("NO_REALTIME_AGE_OBSERVATION")
    }
}

if ($smokeMode) {
    $verdict = if ($reviewReasons.Count -eq 0) { "SMOKE_PASS" } else { "SMOKE_REVIEW_REQUIRED" }
} else {
    $verdict = if ($reviewReasons.Count -eq 0) { "PASS" } else { "REVIEW_REQUIRED" }
}

$summary = [ordered]@{
    schema_version = "0.1"
    run_id = [string]$manifest.run_id
    verdict = $verdict
    review_reasons = @($reviewReasons)
    smoke_mode = $smokeMode
    completed = $completed
    started_at_utc = [string]$manifest.started_at_utc
    last_sample_at_utc = [string]$last.sampled_at_utc
    stopped_at_utc = $stoppedAt
    stop_type = $(if ($completed) { "GRACEFUL" } else { "INCOMPLETE_OR_ABNORMAL" })
    planned_duration_sec = $plannedDuration
    actual_duration_sec = [math]::Round($actualDuration, 3)
    sample_interval_sec = $interval
    sample_count = $samples.Count
    status_counts = $statusCounts
    health = [ordered]@{
        process_down_samples = $processDownSamples
        endpoint_failure_samples = $endpointFailureSamples
        disconnect_samples = $disconnectSamples
        safety_block_samples = $safetyBlockSamples
        execution_safe_all_samples = $executionSafeAll
        recovery_action_count = 0
        automatic_recovery_enabled = $false
    }
    realtime = [ordered]@{
        event_count = $eventTotal
        trade_count = $tradeTotal
        orderbook_count = $orderbookTotal
        other_count = $otherTotal
        overflow_samples = $overflowSamples
        truncated_samples = $truncatedSamples
        unavailable_samples = $realtimeUnavailableSamples
        age_sec_max = Get-MaxValue $realtimeAges
        age_sec_average = Get-AvgValue $realtimeAges
        latency = [ordered]@{
            measurable = $false
            max_ms = $null
            average_ms = $null
            reason = "NO_COMPARABLE_SOURCE_TIMESTAMP_AT_OPS_LAYER"
        }
    }
    quality_observations = [ordered]@{
        endpoint_available_samples = $qualityAvailable.Count
        row_present_samples = $qualityRowsPresent.Count
        unavailable_samples = ($samples.Count - $qualityAvailable.Count)
        verified = $verifiedObs
        partial = $partialObs
        stale = $staleObs
        missing = $missingObs
        invalid = $invalidObs
        block = $blockObs
        meaning = "SAMPLED_CURRENT_QUALITY_ROWS_NOT_UNIQUE_EVENT_COUNTS"
    }
    runtime_instrumentation_delta = [ordered]@{
        rest_failure = $restFailureDelta
        rest_retry = $restRetryDelta
        rest_backoff = $restBackoffDelta
        sqlite_write_failure = $sqliteFailureDelta
        storage_pipeline_failure = $storageFailureDelta
        metrics_persistence_failure = $metricsPersistFailureDelta
        metrics_persistence_retry = $metricsPersistRetryDelta
    }
    resources = [ordered]@{
        adapter_cpu_percent_max = Get-MaxValue $adapterCpu
        adapter_cpu_percent_average = Get-AvgValue $adapterCpu
        consumer_cpu_percent_max = Get-MaxValue $consumerCpu
        consumer_cpu_percent_average = Get-AvgValue $consumerCpu
        adapter_working_set_bytes_max = Get-MaxValue $adapterRam
        consumer_working_set_bytes_max = Get-MaxValue $consumerRam
    }
    storage = [ordered]@{
        runtime_data_start_bytes = $runtimeStart
        runtime_data_end_bytes = $runtimeEnd
        runtime_data_growth_bytes = ($runtimeEnd - $runtimeStart)
        sqlite_start_bytes = $sqliteStart
        sqlite_end_bytes = $sqliteEnd
        sqlite_growth_bytes = ($sqliteEnd - $sqliteStart)
    }
    final = [ordered]@{
        overall = [string]$last.monitor.overall
        server_type = [string]$last.monitor.adapter.server_type
        connected = [bool]$last.monitor.adapter.connected
        realtime_registered = [bool]$last.monitor.adapter.realtime_registered
        execution_enabled = [bool]$last.monitor.safety.execution_enabled
        orders_authorized = [bool]$last.monitor.safety.orders_authorized
    }
}
Write-ShadowJson $summaryPath $summary

if ($Json) {
    $summary | ConvertTo-Json -Depth 16
    if ($summary.verdict -in @("PASS", "SMOKE_PASS")) { exit 0 }
    exit 1
}

Write-Host "AI-Kiwoom-Gateway Shadow Runtime Summary"
Write-Host ("Run ID              : " + $summary.run_id)
Write-Host ("Verdict             : " + $summary.verdict)
Write-Host ("Samples             : " + $summary.sample_count)
Write-Host ("Actual duration     : " + $summary.actual_duration_sec + " sec")
Write-Host ("Realtime events     : " + $summary.realtime.event_count)
Write-Host ("Trade / orderbook   : " + $summary.realtime.trade_count + " / " + $summary.realtime.orderbook_count)
Write-Host ("REST failures delta : " + $summary.runtime_instrumentation_delta.rest_failure)
Write-Host ("SQLite fail delta   : " + $summary.runtime_instrumentation_delta.sqlite_write_failure)
Write-Host ("Storage fail delta  : " + $summary.runtime_instrumentation_delta.storage_pipeline_failure)
Write-Host ("Metrics persist f/r : " + $summary.runtime_instrumentation_delta.metrics_persistence_failure + "/" + $summary.runtime_instrumentation_delta.metrics_persistence_retry)
Write-Host ("Execution safe      : " + $summary.health.execution_safe_all_samples)
Write-Host ("Stop type           : " + $summary.stop_type)
if ($summary.review_reasons.Count -gt 0) {
    Write-Host ("Review reasons      : " + ($summary.review_reasons -join ", "))
}
Write-Host ("Summary             : " + $summaryPath)

if ($summary.verdict -in @('PASS','SMOKE_PASS')) { exit 0 }
exit 1
