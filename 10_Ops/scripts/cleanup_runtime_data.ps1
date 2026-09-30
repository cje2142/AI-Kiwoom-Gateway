param([switch]$Apply, [switch]$Json)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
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
$monitorStateFile = Join-Path $paths.Root "state\monitor_state.json"
$eligible = @()
$protected = @()

if (Test-Path $dataRoot) {
    $oldFiles = Get-ChildItem -Path $dataRoot -File -Recurse -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTimeUtc -lt $boundary } |
        Sort-Object LastWriteTimeUtc

    foreach ($file in $oldFiles) {
        $reason = $null
        if ($file.FullName.StartsWith($paths.Pids, [StringComparison]::OrdinalIgnoreCase)) {
            $reason = "MANAGED_PID_IDENTITY"
        } elseif ($file.FullName.Equals($monitorStateFile, [StringComparison]::OrdinalIgnoreCase)) {
            $reason = "MONITOR_CURRENT_STATE"
        }

        if ($null -ne $reason) {
            $protected += [pscustomobject]@{ File=$file; Reason=$reason }
        } else {
            $eligible += $file
        }
    }
}

$removed = 0
if ($Apply) {
    foreach ($file in $eligible) {
        Remove-Item -LiteralPath $file.FullName -Force
        $removed++
    }
}

$candidateBytes = 0L
if (@($eligible).Count -gt 0) {
    $candidateBytes = [long](($eligible | Measure-Object Length -Sum).Sum)
}
$protectedBytes = 0L
if (@($protected).Count -gt 0) {
    $protectedBytes = [long](($protected | ForEach-Object { $_.File } | Measure-Object Length -Sum).Sum)
}
$summary = [ordered]@{
    mode = if ($Apply) { "APPLY" } else { "DRY_RUN" }
    retention_days = $retentionDays
    boundary_utc = $boundary.ToString("o")
    gateway_overall = [string]$status.overall
    gateway_stopped = $gatewayStopped
    status_exit_code = [int]$statusExitCode
    deletion_enabled = [bool]$config.runtime.retention_apply_enabled
    apply_requires_stopped = $true
    candidate_count = @($eligible).Count
    candidate_bytes = $candidateBytes
    protected_count = @($protected).Count
    protected_bytes = $protectedBytes
    removed_count = $removed
    candidates = @($eligible | ForEach-Object {
        [ordered]@{
            relative_path = $_.FullName.Substring($repo.Length).TrimStart("\")
            last_write_utc = $_.LastWriteTimeUtc.ToString("o")
            size_bytes = $_.Length
        }
    })
    protected = @($protected | ForEach-Object {
        [ordered]@{
            relative_path = $_.File.FullName.Substring($repo.Length).TrimStart("\")
            last_write_utc = $_.File.LastWriteTimeUtc.ToString("o")
            size_bytes = $_.File.Length
            reason = $_.Reason
        }
    })
}

Write-OpsLog $paths ("RETENTION mode=" + $summary.mode +
    " candidates=" + $summary.candidate_count +
    " protected=" + $summary.protected_count +
    " removed=" + $removed +
    " gateway=" + $summary.gateway_overall)

if ($Json) {
    $summary | ConvertTo-Json -Depth 7
} else {
    Write-Host ("runtime_data retention: " + $retentionDays + " days")
    Write-Host ("Mode: " + $summary.mode)
    Write-Host ("Gateway: " + $summary.gateway_overall)
    Write-Host ("Candidates: " + $summary.candidate_count + " / " + $summary.candidate_bytes + " bytes")
    Write-Host ("Protected: " + $summary.protected_count + " / " + $summary.protected_bytes + " bytes")
    if (-not $Apply) { Write-Host "No files deleted. Dry-run only." }
    if ($summary.candidate_count -gt 0) {
        $summary.candidates | Format-Table relative_path, last_write_utc, size_bytes -AutoSize
    }
    if ($summary.protected_count -gt 0) {
        Write-Host "Protected old files:"
        $summary.protected | Format-Table relative_path, reason, last_write_utc, size_bytes -AutoSize
    }
}
