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
Write-Host "Auto recovery       : DISABLED"
if ($null -ne $reportPath) { Write-Host ("Report file         : " + $reportPath) }
