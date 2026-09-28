param([switch]$Apply, [switch]$Json)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

$retentionDays = [int]$config.runtime.retention_days
if ($retentionDays -lt 1) { throw "retention_days must be >= 1" }
if ($Apply -and $config.runtime.retention_apply_enabled -ne $true) {
    throw "Retention deletion is disabled in Batch 1; run without -Apply for dry-run/list mode"
}

$dataRoot = Join-Path $repo ([string]$config.runtime.data_root)
$boundary = [DateTime]::UtcNow.AddDays(-$retentionDays)
$candidates = @()
if (Test-Path $dataRoot) {
    $candidates = Get-ChildItem -Path $dataRoot -File -Recurse -ErrorAction SilentlyContinue |
        Where-Object {
            $_.LastWriteTimeUtc -lt $boundary -and
            $_.FullName -notlike ($paths.Pids + "*")
        } |
        Sort-Object LastWriteTimeUtc
}
$removed = 0
if ($Apply) {
    foreach ($file in $candidates) {
        Remove-Item -LiteralPath $file.FullName -Force
        $removed++
    }
}

$summary = [ordered]@{
    mode = if ($Apply) { "APPLY" } else { "DRY_RUN" }
    retention_days = $retentionDays
    boundary_utc = $boundary.ToString("o")
    candidate_count = @($candidates).Count
    removed_count = $removed
    deletion_enabled = [bool]$config.runtime.retention_apply_enabled
    candidates = @($candidates | ForEach-Object {
        [ordered]@{
            relative_path = $_.FullName.Substring($repo.Length).TrimStart("\")
            last_write_utc = $_.LastWriteTimeUtc.ToString("o")
            size_bytes = $_.Length
        }
    })
}
Write-OpsLog $paths "RETENTION mode=$($summary.mode) candidates=$($summary.candidate_count) removed=$removed"
if ($Json) {
    $summary | ConvertTo-Json -Depth 6
} else {
    Write-Host ("runtime_data retention: " + $retentionDays + " days")
    Write-Host ("Mode: " + $summary.mode)
    Write-Host ("Candidates: " + $summary.candidate_count)
    if (-not $Apply) { Write-Host "No files deleted. Batch 1 deletion remains disabled by configuration." }
    $summary.candidates | Format-Table relative_path, last_write_utc, size_bytes -AutoSize
}
