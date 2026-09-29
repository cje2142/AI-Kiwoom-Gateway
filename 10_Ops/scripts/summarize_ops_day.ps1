param(
    [string]$Date = "",
    [switch]$Json,
    [switch]$NoPersist
)

. (Join-Path $PSScriptRoot "Monitor.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$opsPaths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config
$monitorPaths = Initialize-MonitorRuntime $repo $config

if ([string]::IsNullOrWhiteSpace($Date)) { $Date = Get-Date -Format "yyyy-MM-dd" }
$parsed = [DateTime]::MinValue
if (-not [DateTime]::TryParseExact($Date, "yyyy-MM-dd",
    [Globalization.CultureInfo]::InvariantCulture,
    [Globalization.DateTimeStyles]::None, [ref]$parsed)) {
    throw "Date must use yyyy-MM-dd"
}
$metricFile = Join-Path $monitorPaths.Metrics ("metrics_" + $parsed.ToString("yyyyMMdd") + ".ndjson")
if (-not (Test-Path $metricFile)) { throw "No monitor metrics for $Date" }

$samples = @(Get-Content $metricFile | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } |
    ForEach-Object { $_ | ConvertFrom-Json })
if ($samples.Count -eq 0) { throw "Monitor metrics file is empty" }
$first = $samples[0]
$last = $samples[-1]
$overallCounts = [ordered]@{}
foreach ($group in ($samples | Group-Object overall)) {
    $overallCounts[$group.Name] = $group.Count
}

function Get-InstrumentationObject {
    param($Sample)
    if ($null -eq $Sample) { return $null }
    $property = $Sample.PSObject.Properties["runtime_instrumentation"]
    if ($null -eq $property) { return $null }
    return $property.Value
}

function Get-InstrumentationCounter {
    param($Sample, [string]$Section, [string]$Field)
    $runtime = Get-InstrumentationObject $Sample
    if ($null -eq $runtime) { return 0L }
    $availableProperty = $runtime.PSObject.Properties["available"]
    if ($null -eq $availableProperty -or $availableProperty.Value -ne $true) { return 0L }
    $sectionProperty = $runtime.PSObject.Properties[$Section]
    if ($null -eq $sectionProperty) { return 0L }
    $fieldProperty = $sectionProperty.Value.PSObject.Properties[$Field]
    if ($null -eq $fieldProperty -or $null -eq $fieldProperty.Value) { return 0L }
    return [long]$fieldProperty.Value
}

function Get-MaxNumeric {
    param($Values)
    $valid = @($Values | Where-Object { $null -ne $_ })
    if ($valid.Count -eq 0) { return $null }
    return [double](($valid | Measure-Object -Maximum).Maximum)
}

$adapterCpuMax = Get-MaxNumeric ($samples | ForEach-Object { if ($null -ne $_.process_metrics.adapter) { $_.process_metrics.adapter.cpu_percent } })
$consumerCpuMax = Get-MaxNumeric ($samples | ForEach-Object { if ($null -ne $_.process_metrics.consumer) { $_.process_metrics.consumer.cpu_percent } })
$adapterRamMax = Get-MaxNumeric ($samples | ForEach-Object { if ($null -ne $_.process_metrics.adapter) { $_.process_metrics.adapter.working_set_bytes } })
$consumerRamMax = Get-MaxNumeric ($samples | ForEach-Object { if ($null -ne $_.process_metrics.consumer) { $_.process_metrics.consumer.working_set_bytes } })
$diskFreeValues = @($samples | ForEach-Object { $_.disk.free_bytes } | Where-Object { $null -ne $_ })
if ($diskFreeValues.Count -gt 0) {
    $diskFreeMin = [long](($diskFreeValues | Measure-Object -Minimum).Minimum)
} else { $diskFreeMin = $null }

$runtimeStart = [long]$first.runtime_data.total_bytes
$runtimeEnd = [long]$last.runtime_data.total_bytes
$restFailureStart = Get-InstrumentationCounter $first "rest" "failure_count"
$restFailureEnd = Get-InstrumentationCounter $last "rest" "failure_count"
$restRetryStart = Get-InstrumentationCounter $first "rest" "retry_count"
$restRetryEnd = Get-InstrumentationCounter $last "rest" "retry_count"
$restBackoffStart = Get-InstrumentationCounter $first "rest" "backoff_count"
$restBackoffEnd = Get-InstrumentationCounter $last "rest" "backoff_count"
$sqliteFailureStart = Get-InstrumentationCounter $first "sqlite" "write_failure_count"
$sqliteFailureEnd = Get-InstrumentationCounter $last "sqlite" "write_failure_count"
$pipelineFailureStart = Get-InstrumentationCounter $first "storage_pipeline" "failure_count"
$pipelineFailureEnd = Get-InstrumentationCounter $last "storage_pipeline" "failure_count"
$metricsPersistFailureStart = Get-InstrumentationCounter $first "metrics_persistence" "snapshot_failure_count"
$metricsPersistFailureEnd = Get-InstrumentationCounter $last "metrics_persistence" "snapshot_failure_count"
$metricsPersistRetryStart = Get-InstrumentationCounter $first "metrics_persistence" "replace_retry_count"
$metricsPersistRetryEnd = Get-InstrumentationCounter $last "metrics_persistence" "replace_retry_count"
$lastInstrumentation = Get-InstrumentationObject $last
$instrumentationAvailableAtEnd = $false
if ($null -ne $lastInstrumentation) {
    $availableProperty = $lastInstrumentation.PSObject.Properties["available"]
    if ($null -ne $availableProperty -and $availableProperty.Value -eq $true) { $instrumentationAvailableAtEnd = $true }
}
$summary = [ordered]@{
    schema_version = "0.1"
    date = $Date
    sample_count = $samples.Count
    first_sample_utc = $first.sampled_at_utc
    last_sample_utc = $last.sampled_at_utc
    overall_counts = $overallCounts
    safety_block_samples = @($samples | Where-Object { $_.signals.safety_block_detected }).Count
    process_down_samples = @($samples | Where-Object { $_.signals.process_down_detected }).Count
    endpoint_failure_samples = @($samples | Where-Object { $_.signals.endpoint_failure_detected }).Count
    disconnect_samples = @($samples | Where-Object { $_.signals.openapi_disconnect_detected }).Count
    cumulative_counters = $last.counters
    resources = [ordered]@{
        adapter_cpu_percent_max = $adapterCpuMax
        consumer_cpu_percent_max = $consumerCpuMax
        adapter_working_set_bytes_max = $adapterRamMax
        consumer_working_set_bytes_max = $consumerRamMax
        disk_free_bytes_min = $diskFreeMin
    }
    runtime_data = [ordered]@{
        start_bytes = $runtimeStart
        end_bytes = $runtimeEnd
        growth_bytes = ($runtimeEnd - $runtimeStart)
    }
    runtime_instrumentation = [ordered]@{
        available_at_end = $instrumentationAvailableAtEnd
        rest_failure_delta = ($restFailureEnd - $restFailureStart)
        rest_retry_delta = ($restRetryEnd - $restRetryStart)
        rest_backoff_delta = ($restBackoffEnd - $restBackoffStart)
        sqlite_write_failure_delta = ($sqliteFailureEnd - $sqliteFailureStart)
        storage_pipeline_failure_delta = ($pipelineFailureEnd - $pipelineFailureStart)
        metrics_persistence_failure_delta = ($metricsPersistFailureEnd - $metricsPersistFailureStart)
        metrics_persistence_retry_delta = ($metricsPersistRetryEnd - $metricsPersistRetryStart)
        end_snapshot = $lastInstrumentation
    }
    unavailable_metrics = $last.unavailable_metrics
    auto_recovery_enabled = $false
}
$reportPath = $null
if (-not $NoPersist) {
    $reportPath = Join-Path $monitorPaths.Reports ("summary_" + $parsed.ToString("yyyyMMdd") + ".json")
    $summary | ConvertTo-Json -Depth 12 | Set-Content $reportPath -Encoding UTF8
    Write-OpsLog $opsPaths ("DAILY_SUMMARY date=" + $Date + " samples=" + $samples.Count)
}

if ($Json) {
    $summary | ConvertTo-Json -Depth 12
    exit 0
}

Write-Host ("Ops Daily Summary: " + $Date)
Write-Host ("Samples             : " + $samples.Count)
Write-Host ("Process-down samples: " + $summary.process_down_samples)
Write-Host ("Endpoint failures   : " + $summary.endpoint_failure_samples)
Write-Host ("Disconnect samples  : " + $summary.disconnect_samples)
Write-Host ("Safety blocks       : " + $summary.safety_block_samples)
Write-Host ("Runtime growth bytes: " + $summary.runtime_data.growth_bytes)
Write-Host ("Adapter CPU max     : " + $(if ($null -eq $adapterCpuMax) { "(n/a)" } else { $adapterCpuMax }))
Write-Host ("Consumer CPU max    : " + $(if ($null -eq $consumerCpuMax) { "(n/a)" } else { $consumerCpuMax }))
Write-Host ("REST failure delta  : " + $summary.runtime_instrumentation.rest_failure_delta)
Write-Host ("REST retry/backoff : " + $summary.runtime_instrumentation.rest_retry_delta + "/" + $summary.runtime_instrumentation.rest_backoff_delta)
Write-Host ("SQLite fail delta  : " + $summary.runtime_instrumentation.sqlite_write_failure_delta)
Write-Host ("Storage fail delta : " + $summary.runtime_instrumentation.storage_pipeline_failure_delta)
Write-Host ("Metrics persist f/r: " + $summary.runtime_instrumentation.metrics_persistence_failure_delta + "/" + $summary.runtime_instrumentation.metrics_persistence_retry_delta)
Write-Host "Auto recovery       : DISABLED"
if ($null -ne $reportPath) { Write-Host ("Report file         : " + $reportPath) }
