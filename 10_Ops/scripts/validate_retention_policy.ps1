param(
    [string]$RunId = "",
    [switch]$Json
)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
. (Join-Path $PSScriptRoot "Retention.Common.ps1")

$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

if ([string]::IsNullOrWhiteSpace($RunId)) {
    $RunId = (Get-Date -Format "yyyyMMdd_HHmmss") + "_retention_policy"
}

$testRoot = Join-Path $paths.Root ("retention_policy_tests\" + $RunId)
$sandbox = Join-Path $testRoot "sandbox"
$summaryPath = Join-Path $testRoot "summary.json"
if (Test-Path $testRoot) { throw "Retention policy test run already exists: $testRoot" }
New-Item -ItemType Directory -Path $sandbox -Force | Out-Null

function New-TestFile {
    param(
        [string]$RelativePath,
        [string]$Content,
        [int]$AgeDays
    )
    $path = Join-Path $sandbox $RelativePath
    $parent = Split-Path -Parent $path
    if (-not (Test-Path $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    Set-Content -Path $path -Value $Content -Encoding ASCII
    (Get-Item $path).LastWriteTimeUtc = [DateTime]::UtcNow.AddDays(-$AgeDays)
    return $path
}

$oldRaw = New-TestFile "raw\old_raw.ndjson" "old raw" 8
$oldOps = New-TestFile "ops\logs\old_ops.log" "old ops" 8
$oldShadow = New-TestFile "shadow_demo\old_shadow.ndjson" "old shadow" 8
$oldValidation = New-TestFile "validation\production\raw.sqlite3" "validation evidence" 8
$oldPid = New-TestFile "ops\pids\adapter.json" "pid identity" 8
$oldState = New-TestFile "ops\state\monitor_state.json" "monitor state" 8
$oldUnknown = New-TestFile "future_component\old.dat" "unknown future root" 8
$recentRaw = New-TestFile "raw\recent_raw.ndjson" "recent raw" 1

$boundary = [DateTime]::UtcNow.AddDays(-7)
$plan = Get-RetentionPlan -DataRoot $sandbox -BoundaryUtc $boundary

$candidatePaths = @($plan.Eligible | ForEach-Object { $_.RelativePath })
$protectedRows = @($plan.Protected)
$protectedPaths = @($protectedRows | ForEach-Object { $_.RelativePath })
$protectedReasons = @{}
foreach ($row in $protectedRows) {
    $protectedReasons[[string]$row.RelativePath] = [string]$row.Reason
}

$removed = @(Invoke-RetentionPlan -Plan $plan)

$checks = [ordered]@{
    raw_old_deleted = -not (Test-Path $oldRaw)
    ops_old_deleted = -not (Test-Path $oldOps)
    shadow_old_deleted = -not (Test-Path $oldShadow)
    validation_old_preserved = (Test-Path $oldValidation)
    pid_old_preserved = (Test-Path $oldPid)
    state_old_preserved = (Test-Path $oldState)
    unknown_old_preserved = (Test-Path $oldUnknown)
    recent_raw_preserved = (Test-Path $recentRaw)
    validation_reason_correct = (
        $protectedReasons["validation\production\raw.sqlite3"] -eq "VALIDATION_EVIDENCE_LONG_TERM"
    )
    pid_reason_correct = (
        $protectedReasons["ops\pids\adapter.json"] -eq "OPS_IDENTITY_STATE"
    )
    state_reason_correct = (
        $protectedReasons["ops\state\monitor_state.json"] -eq "OPS_IDENTITY_STATE"
    )
    unknown_reason_correct = (
        $protectedReasons["future_component\old.dat"] -eq "UNAPPROVED_RETENTION_ROOT"
    )
}

$allPass = @($checks.GetEnumerator() | Where-Object { -not [bool]$_.Value }).Count -eq 0
$summary = [ordered]@{
    schema_version = "0.1"
    run_id = $RunId
    mode = "ISOLATED_APPLY_VALIDATION"
    production_data_touched = $false
    retention_days = 7
    candidate_count = @($plan.Eligible).Count
    protected_count = @($plan.Protected).Count
    removed_count = $removed.Count
    candidate_paths = $candidatePaths
    protected_paths = $protectedPaths
    checks = $checks
    verdict = $(if ($allPass) { "PASS" } else { "REVIEW_REQUIRED" })
}

$summary | ConvertTo-Json -Depth 8 | Set-Content -Path $summaryPath -Encoding UTF8
Write-OpsLog $paths ("RETENTION_POLICY_TEST run_id=" + $RunId +
    " verdict=" + $summary.verdict +
    " candidates=" + $summary.candidate_count +
    " protected=" + $summary.protected_count +
    " removed=" + $summary.removed_count)

# Remove only the disposable sandbox; keep compact summary evidence.
if (Test-Path $sandbox) {
    Remove-Item -Path $sandbox -Recurse -Force
}

if ($Json) {
    $summary | ConvertTo-Json -Depth 8
} else {
    Write-Host "AI-Kiwoom-Gateway Retention Policy Validation"
    Write-Host ("Run ID          : " + $RunId)
    Write-Host ("Candidates      : " + $summary.candidate_count)
    Write-Host ("Protected       : " + $summary.protected_count)
    Write-Host ("Removed         : " + $summary.removed_count)
    Write-Host ("Production data : untouched")
    Write-Host ("Verdict         : " + $summary.verdict)
    Write-Host ("Summary         : " + $summaryPath)
}

if ($summary.verdict -ne "PASS") { exit 1 }
exit 0
