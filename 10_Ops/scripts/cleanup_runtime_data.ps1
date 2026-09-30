param([switch]$Apply, [switch]$Json)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
. (Join-Path $PSScriptRoot "Retention.Common.ps1")

$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

$retentionDays = [int]$config.runtime.retention_days
if ($retentionDays -lt 1) { throw "retention_days must be >= 1" }

$statusText = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "status_gateway.ps1") -Json
$statusExitCode = $LASTEXITCODE
if ($statusExitCode -notin @(0, 1, 2)) {
    throw "status_gateway JSON collection failed with unexpected exit code $statusExitCode"
}
$status = ($statusText | Out-String) | ConvertFrom-Json
$gatewayStopped = [string]$status.overall -eq "STOPPED"

if ($Apply -and $config.runtime.retention_apply_enabled -ne $true) {
    throw "Retention deletion is disabled; run without -Apply for dry-run/list mode"
}
if ($Apply -and -not $gatewayStopped) {
    throw "Retention apply requires Gateway overall=STOPPED"
}

$dataRoot = Join-Path $repo ([string]$config.runtime.data_root)
$boundary = [DateTime]::UtcNow.AddDays(-$retentionDays)
$plan = Get-RetentionPlan -DataRoot $dataRoot -BoundaryUtc $boundary
$eligible = @($plan.Eligible)
$protected = @($plan.Protected)

$removed = @()
if ($Apply) {
    $removed = @(Invoke-RetentionPlan -Plan $plan)
}

$candidateBytes = 0L
if ($eligible.Count -gt 0) {
    $candidateBytes = [long]((
        $eligible | ForEach-Object { $_.File } | Measure-Object Length -Sum
    ).Sum)
}
$protectedBytes = 0L
if ($protected.Count -gt 0) {
    $protectedBytes = [long]((
        $protected | ForEach-Object { $_.File } | Measure-Object Length -Sum
    ).Sum)
}

$summary = [ordered]@{
    schema_version = "0.2"
    mode = if ($Apply) { "APPLY" } else { "DRY_RUN" }
    retention_days = $retentionDays
    boundary_utc = $boundary.ToString("o")
    gateway_overall = [string]$status.overall
    gateway_stopped = $gatewayStopped
    status_exit_code = [int]$statusExitCode
    deletion_enabled = [bool]$config.runtime.retention_apply_enabled
    apply_requires_stopped = $true
    scope_policy = "ALLOWLIST_RAW_OPS_SHADOW_PROTECT_VALIDATION"
    approved_roots = @("raw", "ops", "shadow_*")
    protected_roots = @("validation", "ops/pids", "ops/state")
    unknown_roots_default = "PROTECT"
    candidate_count = $eligible.Count
    candidate_bytes = $candidateBytes
    protected_count = $protected.Count
    protected_bytes = $protectedBytes
    removed_count = @($removed).Count
    candidates = @($eligible | ForEach-Object {
        [ordered]@{
            relative_path = $_.RelativePath
            last_write_utc = $_.File.LastWriteTimeUtc.ToString("o")
            size_bytes = $_.File.Length
            reason = $_.Reason
        }
    })
    protected = @($protected | ForEach-Object {
        [ordered]@{
            relative_path = $_.RelativePath
            last_write_utc = $_.File.LastWriteTimeUtc.ToString("o")
            size_bytes = $_.File.Length
            reason = $_.Reason
        }
    })
}

Write-OpsLog $paths ("RETENTION mode=" + $summary.mode +
    " candidates=" + $summary.candidate_count +
    " protected=" + $summary.protected_count +
    " removed=" + $summary.removed_count +
    " gateway=" + $summary.gateway_overall +
    " policy=" + $summary.scope_policy)

if ($Json) {
    $summary | ConvertTo-Json -Depth 8
} else {
    Write-Host ("runtime_data retention: " + $retentionDays + " days")
    Write-Host ("Mode: " + $summary.mode)
    Write-Host ("Gateway: " + $summary.gateway_overall)
    Write-Host ("Policy: " + $summary.scope_policy)
    Write-Host ("Candidates: " + $summary.candidate_count + " / " + $summary.candidate_bytes + " bytes")
    Write-Host ("Protected: " + $summary.protected_count + " / " + $summary.protected_bytes + " bytes")
    if (-not $Apply) { Write-Host "No files deleted. Dry-run only." }
    if ($summary.candidate_count -gt 0) {
        $summary.candidates | Format-Table relative_path, reason, last_write_utc, size_bytes -AutoSize
    }
    if ($summary.protected_count -gt 0) {
        Write-Host "Protected old files:"
        $summary.protected | Format-Table relative_path, reason, last_write_utc, size_bytes -AutoSize
    }
}

if ($Apply -and @($removed).Count -ne $eligible.Count) {
    throw "Retention apply removed count mismatch"
}
