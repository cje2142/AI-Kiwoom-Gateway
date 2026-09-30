param(
    [switch]$Json,
    [switch]$Persist
)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")

$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

$baselinePath = Join-Path $repo "10_Ops\config\ops_integrity_baseline_v0.1.json"
if (-not (Test-Path $baselinePath -PathType Leaf)) {
    throw "Ops integrity baseline missing"
}
$baseline = Get-Content -Raw $baselinePath | ConvertFrom-Json
if ([string]$baseline.algorithm -ne "SHA256") {
    throw "Unsupported integrity algorithm"
}

$results = [System.Collections.Generic.List[object]]::new()
$missingCount = 0
$hashMismatchCount = 0
$sizeMismatchCount = 0

foreach ($entry in @($baseline.files)) {
    $relative = [string]$entry.path
    $full = Join-Path $repo ($relative -replace '/', '\')
    $exists = Test-Path $full -PathType Leaf
    $actualHash = $null
    $actualSize = $null
    $hashMatch = $false
    $sizeMatch = $false

    if ($exists) {
        $file = Get-Item -LiteralPath $full
        $actualSize = [long]$file.Length
        $actualHash = (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash.ToLowerInvariant()
        $hashMatch = ($actualHash -eq ([string]$entry.sha256).ToLowerInvariant())
        $sizeMatch = ($actualSize -eq [long]$entry.size_bytes)
        if (-not $hashMatch) { $hashMismatchCount++ }
        if (-not $sizeMatch) { $sizeMismatchCount++ }
    } else {
        $missingCount++
    }

    $results.Add([ordered]@{
        path = $relative
        kind = [string]$entry.kind
        exists = $exists
        expected_size_bytes = [long]$entry.size_bytes
        actual_size_bytes = $actualSize
        size_match = $sizeMatch
        hash_match = $hashMatch
    })
}

$pass = ($missingCount -eq 0 -and $hashMismatchCount -eq 0 -and $sizeMismatchCount -eq 0)
$verdict = if ($pass) { "PASS" } else { "REVIEW_REQUIRED" }

$result = [ordered]@{
    schema_version = "0.1"
    checked_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    baseline_version = [string]$baseline.version
    algorithm = [string]$baseline.algorithm
    verdict = $verdict
    file_count = @($baseline.files).Count
    missing_count = $missingCount
    hash_mismatch_count = $hashMismatchCount
    size_mismatch_count = $sizeMismatchCount
    files = @($results)
    values_emitted = $false
    action_performed = $false
    process_control_performed = $false
    network_changed = $false
    execution_used = $false
    orders_used = $false
}

if ($Persist) {
    $stateDir = Join-Path $paths.Root "state"
    if (-not (Test-Path $stateDir)) {
        New-Item -ItemType Directory -Path $stateDir -Force | Out-Null
    }
    $out = Join-Path $stateDir "ops_integrity_status.json"
    $result | ConvertTo-Json -Depth 10 | Set-Content $out -Encoding UTF8
    Write-OpsLog $paths ("OPS_INTEGRITY verdict=" + $verdict +
        " files=" + $result.file_count +
        " missing=" + $missingCount +
        " hash_mismatch=" + $hashMismatchCount +
        " size_mismatch=" + $sizeMismatchCount)
}

if ($Json) {
    $result | ConvertTo-Json -Depth 10
} else {
    Write-Host "Ops Integrity Validation"
    Write-Host ("Verdict        : " + $verdict)
    Write-Host ("Files          : " + $result.file_count)
    Write-Host ("Missing        : " + $missingCount)
    Write-Host ("Hash mismatch  : " + $hashMismatchCount)
    Write-Host ("Size mismatch  : " + $sizeMismatchCount)
}

if ($pass) { exit 0 }
exit 1
