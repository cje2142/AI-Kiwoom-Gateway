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

$readinessRun = Invoke-JsonScript (Join-Path $PSScriptRoot "stable_ops_readiness.ps1")
$startPreRun = Invoke-JsonScript (Join-Path $PSScriptRoot "operation_checklist.ps1") @("-Phase","START_PRE")
$remoteRun = Invoke-JsonScript (Join-Path $PSScriptRoot "remote_status_snapshot.ps1") @("-NoPersist")
$retentionRun = Invoke-JsonScript (Join-Path $PSScriptRoot "cleanup_runtime_data.ps1")

$reviewFlags = [System.Collections.Generic.List[string]]::new()

if (-not $readinessRun.Ok) {
    $reviewFlags.Add("STABLE_OPS_READINESS_NOT_PASS")
} elseif ([string]$readinessRun.Body.verdict -ne "CORE_STABLE_OPERATIONS_READY") {
    $reviewFlags.Add("STABLE_OPS_READINESS_NOT_PASS")
}

if (-not $startPreRun.Ok) {
    $reviewFlags.Add("START_PRE_NOT_PASS")
} elseif ([string]$startPreRun.Body.verdict -ne "READY_FOR_MANUAL_START") {
    $reviewFlags.Add("START_PRE_NOT_PASS")
}

if (-not $remoteRun.Ok) {
    $reviewFlags.Add("REMOTE_SNAPSHOT_ERROR")
} else {
    if ($remoteRun.Body.transport_configured -ne $false) {
        $reviewFlags.Add("REMOTE_TRANSPORT_ENABLED")
    }
    if ($remoteRun.Body.external_listener_enabled -ne $false) {
        $reviewFlags.Add("EXTERNAL_LISTENER_ENABLED")
    }
}

if (-not $retentionRun.Ok) {
    $reviewFlags.Add("RETENTION_DRY_RUN_ERROR")
} else {
    if ([bool]$retentionRun.Body.deletion_enabled) {
        $reviewFlags.Add("RETENTION_APPLY_ENABLED")
    }
    if ([int]$retentionRun.Body.removed_count -ne 0) {
        $reviewFlags.Add("RETENTION_REMOVAL_OBSERVED")
    }
}

$pass = ($reviewFlags.Count -eq 0)
$verdict = if ($pass) { "READY_FOR_DAILY_OPERATION" } else { "REVIEW_REQUIRED" }

$result = [ordered]@{
    schema_version = "0.1"
    date = $Date
    generated_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    verdict = $verdict
    pass = $pass
    stable_ops_readiness = if ($readinessRun.Ok) { [string]$readinessRun.Body.verdict } else { "ERROR" }
    start_pre = if ($startPreRun.Ok) { [string]$startPreRun.Body.verdict } else { "ERROR" }
    gateway_overall = if ($startPreRun.Ok) { [string]$startPreRun.Body.gateway_overall } else { $null }
    remote_monitoring = if ($remoteRun.Ok) {
        [ordered]@{
            remote_safe = [bool]$remoteRun.Body.remote_safe
            transport_configured = [bool]$remoteRun.Body.transport_configured
            external_listener_enabled = [bool]$remoteRun.Body.external_listener_enabled
        }
    } else { $null }
    retention = if ($retentionRun.Ok) {
        [ordered]@{
            mode = [string]$retentionRun.Body.mode
            retention_days = [int]$retentionRun.Body.retention_days
            deletion_enabled = [bool]$retentionRun.Body.deletion_enabled
            candidate_count = [int]$retentionRun.Body.candidate_count
            removed_count = [int]$retentionRun.Body.removed_count
        }
    } else { $null }
    review_flags = @($reviewFlags)
    next_manual_action = if ($pass) { "RUN_START_GATEWAY_MANUALLY" } else { "REVIEW_FAILED_CHECKS" }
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
    $reportPath = Join-Path $monitorPaths.Reports ("daily_open_" + $parsed.ToString("yyyyMMdd") + ".json")
    $result | ConvertTo-Json -Depth 12 | Set-Content $reportPath -Encoding UTF8
    Write-OpsLog $opsPaths ("DAILY_OPEN_REPORT date=" + $Date +
        " verdict=" + $verdict +
        " review_flags=" + $reviewFlags.Count)
}

if ($Json) {
    $result | ConvertTo-Json -Depth 12
} else {
    Write-Host ("Daily Open Report: " + $Date)
    Write-Host ("Verdict         : " + $verdict)
    Write-Host ("Stable readiness: " + $result.stable_ops_readiness)
    Write-Host ("Start precheck  : " + $result.start_pre)
    Write-Host ("Review flags    : " + $reviewFlags.Count)
    Write-Host ("Next action     : " + $result.next_manual_action)
    if ($null -ne $reportPath) { Write-Host ("Report          : local ops/reports") }
}

if ($pass) { exit 0 }
exit 1
