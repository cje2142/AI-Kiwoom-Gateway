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
if (-not [DateTime]::TryParseExact(
    $Date,
    "yyyy-MM-dd",
    [Globalization.CultureInfo]::InvariantCulture,
    [Globalization.DateTimeStyles]::None,
    [ref]$parsed
)) {
    throw "Date must use yyyy-MM-dd"
}

function Invoke-JsonScript {
    param(
        [Parameter(Mandatory=$true)][string]$ScriptPath,
        [string[]]$ExtraArgs = @(),
        [int[]]$AllowedExitCodes = @(0)
    )
    $args = @("-NoProfile","-ExecutionPolicy","Bypass","-File",$ScriptPath,"-Json") + $ExtraArgs
    $text = & powershell.exe @args
    $exit = $LASTEXITCODE
    if ($exit -notin $AllowedExitCodes) {
        return [pscustomobject]@{ Ok=$false; ExitCode=$exit; Body=$null; Raw=$text }
    }
    $obj = $null
    try { $obj = ($text | Out-String) | ConvertFrom-Json } catch { }
    return [pscustomobject]@{ Ok=($null -ne $obj); ExitCode=$exit; Body=$obj; Raw=$text }
}

$statusRun = Invoke-JsonScript (Join-Path $PSScriptRoot "status_gateway.ps1") @() @(0,1,2)
if (-not $statusRun.Ok) { throw "status collection failed" }
$status = $statusRun.Body

$securityRun = Invoke-JsonScript (Join-Path $PSScriptRoot "audit_security.ps1") @("-NoPersist")
if (-not $securityRun.Ok) { throw "security audit collection failed" }

$retentionRun = Invoke-JsonScript (Join-Path $PSScriptRoot "cleanup_runtime_data.ps1")
if (-not $retentionRun.Ok) { throw "retention dry-run collection failed" }

$inventoryRun = Invoke-JsonScript (Join-Path $PSScriptRoot "inventory_validation_evidence.ps1")
if (-not $inventoryRun.Ok) { throw "validation inventory collection failed" }

$remoteRun = Invoke-JsonScript (Join-Path $PSScriptRoot "remote_status_snapshot.ps1") @("-NoPersist")
if (-not $remoteRun.Ok) { throw "remote-safe snapshot collection failed" }

$metricFile = Join-Path $monitorPaths.Metrics ("metrics_" + $parsed.ToString("yyyyMMdd") + ".ndjson")
$dailySummaryState = "NO_MONITOR_METRICS"
$dailySummary = $null
if (Test-Path $metricFile) {
    $summaryRun = Invoke-JsonScript (Join-Path $PSScriptRoot "summarize_ops_day.ps1") @("-Date",$Date,"-NoPersist")
    if ($summaryRun.Ok) {
        $dailySummaryState = "AVAILABLE"
        $dailySummary = $summaryRun.Body
    } else {
        $dailySummaryState = "SUMMARY_ERROR"
    }
}

$reviewFlags = [System.Collections.Generic.List[string]]::new()

if ([string]$status.overall -ne "STOPPED") {
    $reviewFlags.Add("GATEWAY_NOT_STOPPED")
}
if ($status.rest.credential_env_present -ne $false) {
    $reviewFlags.Add("REST_CREDENTIAL_ENV_PRESENT")
}
if ([string]$securityRun.Body.verdict -ne "PASS") {
    $reviewFlags.Add("SECURITY_AUDIT_NOT_PASS")
}
if ([bool]$retentionRun.Body.deletion_enabled) {
    $reviewFlags.Add("RETENTION_APPLY_ENABLED")
}
if ([int]$retentionRun.Body.removed_count -ne 0) {
    $reviewFlags.Add("RETENTION_REMOVAL_OBSERVED")
}
if ($inventoryRun.Body.production_data_modified -ne $false) {
    $reviewFlags.Add("VALIDATION_EVIDENCE_MODIFIED")
}
if ([bool]$remoteRun.Body.transport_configured) {
    $reviewFlags.Add("REMOTE_TRANSPORT_ENABLED")
}
if ([bool]$remoteRun.Body.external_listener_enabled) {
    $reviewFlags.Add("EXTERNAL_LISTENER_ENABLED")
}

if ($dailySummaryState -eq "AVAILABLE") {
    if ([int]$dailySummary.safety_block_samples -gt 0) {
        $reviewFlags.Add("SAFETY_BLOCK_SAMPLES_PRESENT")
    }
    if ([int]$dailySummary.process_down_samples -gt 0) {
        $reviewFlags.Add("PROCESS_DOWN_SAMPLES_PRESENT")
    }
    if ([int]$dailySummary.endpoint_failure_samples -gt 0) {
        $reviewFlags.Add("ENDPOINT_FAILURE_SAMPLES_PRESENT")
    }
    if ([int]$dailySummary.runtime_instrumentation.rest_failure_delta -gt 0) {
        $reviewFlags.Add("REST_FAILURE_DELTA_PRESENT")
    }
    if ([int]$dailySummary.runtime_instrumentation.sqlite_write_failure_delta -gt 0) {
        $reviewFlags.Add("SQLITE_FAILURE_DELTA_PRESENT")
    }
    if ([int]$dailySummary.runtime_instrumentation.storage_pipeline_failure_delta -gt 0) {
        $reviewFlags.Add("STORAGE_FAILURE_DELTA_PRESENT")
    }
    if ([int]$dailySummary.runtime_instrumentation.metrics_persistence_failure_delta -gt 0) {
        $reviewFlags.Add("METRICS_PERSISTENCE_FAILURE_DELTA_PRESENT")
    }
} elseif ($dailySummaryState -eq "SUMMARY_ERROR") {
    $reviewFlags.Add("DAILY_SUMMARY_ERROR")
}

$criticalFlags = @(
    "GATEWAY_NOT_STOPPED",
    "REST_CREDENTIAL_ENV_PRESENT",
    "SECURITY_AUDIT_NOT_PASS",
    "RETENTION_APPLY_ENABLED",
    "RETENTION_REMOVAL_OBSERVED",
    "VALIDATION_EVIDENCE_MODIFIED",
    "REMOTE_TRANSPORT_ENABLED",
    "EXTERNAL_LISTENER_ENABLED",
    "DAILY_SUMMARY_ERROR"
)
$criticalFound = @($reviewFlags | Where-Object { $_ -in $criticalFlags })

$verdict = if ($criticalFound.Count -eq 0) {
    "SAFE_DAILY_CLOSE"
} else {
    "REVIEW_REQUIRED"
}

$result = [ordered]@{
    schema_version = "0.1"
    date = $Date
    generated_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    verdict = $verdict
    gateway_overall = [string]$status.overall
    daily_summary_state = $dailySummaryState
    daily_summary = $dailySummary
    security = [ordered]@{
        verdict = [string]$securityRun.Body.verdict
        tracked_literal_finding_count = [int]$securityRun.Body.tracked_literal_finding_count
        runtime_literal_finding_count = [int]$securityRun.Body.runtime_literal_finding_count
        environment_presence_count = [int]$securityRun.Body.environment_presence_count
    }
    retention = [ordered]@{
        mode = [string]$retentionRun.Body.mode
        retention_days = [int]$retentionRun.Body.retention_days
        deletion_enabled = [bool]$retentionRun.Body.deletion_enabled
        candidate_count = [int]$retentionRun.Body.candidate_count
        protected_count = [int]$retentionRun.Body.protected_count
        removed_count = [int]$retentionRun.Body.removed_count
    }
    validation_evidence = [ordered]@{
        file_count = [int]$inventoryRun.Body.file_count
        total_bytes = [long]$inventoryRun.Body.total_bytes
        checksum_algorithm = [string]$inventoryRun.Body.checksum_algorithm
        production_data_modified = [bool]$inventoryRun.Body.production_data_modified
        automatic_deletion_allowed = [bool]$inventoryRun.Body.automatic_deletion_allowed
    }
    remote_monitoring = [ordered]@{
        remote_safe = [bool]$remoteRun.Body.remote_safe
        transport_configured = [bool]$remoteRun.Body.transport_configured
        external_listener_enabled = [bool]$remoteRun.Body.external_listener_enabled
    }
    review_flags = @($reviewFlags)
    critical_review_flags = @($criticalFound)
    action_performed = $false
    process_control_performed = $false
    login_performed = $false
    network_changed = $false
    deletion_performed = $false
    execution_used = $false
    orders_used = $false
}

$reportPath = $null
if (-not $NoPersist) {
    $reportPath = Join-Path $monitorPaths.Reports ("daily_close_" + $parsed.ToString("yyyyMMdd") + ".json")
    $result | ConvertTo-Json -Depth 14 | Set-Content $reportPath -Encoding UTF8
    Write-OpsLog $opsPaths ("DAILY_CLOSE_REPORT date=" + $Date +
        " verdict=" + $verdict +
        " review_flags=" + $reviewFlags.Count)
}

if ($Json) {
    $result | ConvertTo-Json -Depth 14
} else {
    Write-Host ("Daily Close Report: " + $Date)
    Write-Host ("Verdict            : " + $verdict)
    Write-Host ("Gateway            : " + $result.gateway_overall)
    Write-Host ("Monitor metrics    : " + $dailySummaryState)
    Write-Host ("Review flags       : " + $reviewFlags.Count)
    if ($reviewFlags.Count -gt 0) {
        Write-Host ("Flags              : " + ($reviewFlags -join ", "))
    }
    if ($null -ne $reportPath) { Write-Host ("Report             : local ops/reports") }
}

if ($verdict -eq "SAFE_DAILY_CLOSE") { exit 0 }
exit 1
