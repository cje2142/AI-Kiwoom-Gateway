param(
    [int]$DurationSeconds = 1800,
    [int]$RestIntervalSec = 0,
    [string]$RunId = "",
    [ValidateSet("environment", "windows-credential-manager")]
    [string]$SecretProvider = "environment"
)

. (Join-Path $PSScriptRoot "Shadow.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$opsPaths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config
if ($config.rest_shadow.enabled -ne $true) { throw "REST Shadow is disabled" }
if ($RestIntervalSec -le 0) { $RestIntervalSec = [int]$config.rest_shadow.probe_interval_sec }

$gate = Get-ShadowStatus
$status = $gate.Status
if ($status.overall -ne "READY" -or
    $status.adapter.connected -ne $true -or
    $status.adapter.server_type -ne "PRODUCTION" -or
    $status.adapter.realtime_registered -ne $true) {
    throw "Combined Production Shadow requires READY + PRODUCTION + realtime registration before credential entry"
}
if ($status.safety.runtime_execution_safe -ne $true -or
    $status.safety.execution_enabled -ne $false -or
    $status.safety.orders_authorized -ne $false) {
    throw "Execution safety gate failed"
}

if ([string]::IsNullOrWhiteSpace($RunId)) { $RunId = New-ShadowRunId }
function Convert-SecureToPlain {
    param([Security.SecureString]$Value)
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Value)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    }
}

$secureKey = $null
$secureSecret = $null
$plainKey = $null
$plainSecret = $null
$credentialSource = "WINDOWS_CREDENTIAL_MANAGER"
if ($SecretProvider -eq "environment") {
    $plainKey = [Environment]::GetEnvironmentVariable([string]$config.rest.app_key_env)
    $plainSecret = [Environment]::GetEnvironmentVariable([string]$config.rest.app_secret_env)
    $credentialSource = "INHERITED_PROCESS_ENVIRONMENT"
    if ([string]::IsNullOrWhiteSpace($plainKey) -or [string]::IsNullOrWhiteSpace($plainSecret)) {
        Write-Host "REST Production read-only credential input"
        Write-Host "Values are kept only in this launcher/child process environment and are not written to Git or Ops logs."
        $secureKey = Read-Host "KIWOOM APP KEY" -AsSecureString
        $secureSecret = Read-Host "KIWOOM APP SECRET" -AsSecureString
        $plainKey = Convert-SecureToPlain $secureKey
        $plainSecret = Convert-SecureToPlain $secureSecret
        $credentialSource = "SECURE_INTERACTIVE_PROCESS_ONLY"
    }
    if ([string]::IsNullOrWhiteSpace($plainKey) -or [string]::IsNullOrWhiteSpace($plainSecret)) {
        throw "REST credential input cannot be empty"
    }
    $env:KIWOOM_APP_KEY = $plainKey
    $env:KIWOOM_APP_SECRET = $plainSecret
}

$metricsDir = Initialize-CoreRuntimeMetrics $opsPaths
$combinedRoot = Join-Path $opsPaths.Root "combined_runs"
if (-not (Test-Path $combinedRoot)) { New-Item -ItemType Directory -Path $combinedRoot -Force | Out-Null }
$combinedDir = Join-Path $combinedRoot $RunId
if (Test-Path $combinedDir) { throw "Combined run already exists: $combinedDir" }
New-Item -ItemType Directory -Path $combinedDir -Force | Out-Null
$restStdout = Join-Path $combinedDir "rest_series_stdout.log"
$restStderr = Join-Path $combinedDir "rest_series_stderr.log"
$shadowStdout = Join-Path $combinedDir "shadow_stdout.log"
$shadowStderr = Join-Path $combinedDir "shadow_stderr.log"
$combinedSummaryPath = Join-Path $combinedDir "summary.json"
$restScript = Join-Path $PSScriptRoot "run_rest_shadow_series.ps1"
$shadowScript = Join-Path $PSScriptRoot "run_shadow_observation.ps1"
$startedAt = [DateTimeOffset]::UtcNow
$restProcess = $null
$shadowExit = $null
$restExit = $null

try {
    $restArgs = @(
        "-NoProfile", "-ExecutionPolicy", "Bypass",
        "-File", $restScript,
        "-RunId", $RunId,
        "-DurationSeconds", [string]$DurationSeconds,
        "-IntervalSec", [string]$RestIntervalSec,
        "-SecretProvider", $SecretProvider
    )
    $restProcess = Start-Process -FilePath "powershell.exe" -ArgumentList $restArgs -WindowStyle Hidden -RedirectStandardOutput $restStdout -RedirectStandardError $restStderr -PassThru

    $shadowOutput = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $shadowScript -RunId $RunId -DurationSeconds $DurationSeconds 2>&1
    $shadowExit = $LASTEXITCODE
    $shadowOutput | Set-Content -Path $shadowStdout -Encoding UTF8
    if ($shadowExit -ne 0) { $shadowOutput | Set-Content -Path $shadowStderr -Encoding UTF8 }

    $restProcess.WaitForExit()
    $restProcess.Refresh()
    try { $restExit = [int]$restProcess.ExitCode } catch { $restExit = $null }
    $shadowSummaryPath = Join-Path (Join-Path $opsPaths.Root ("shadow_runs\" + $RunId)) "summary.json"
    $restSummaryPath = Join-Path (Join-Path $opsPaths.Root ("rest_shadow_runs\" + $RunId)) "summary.json"
    $shadowSummary = if (Test-Path $shadowSummaryPath) {
        Get-Content -Raw $shadowSummaryPath | ConvertFrom-Json
    } else { $null }
    $restSummary = if (Test-Path $restSummaryPath) {
        Get-Content -Raw $restSummaryPath | ConvertFrom-Json
    } else { $null }

    $shadowPass = $null -ne $shadowSummary -and [string]$shadowSummary.verdict -eq "PASS" -and $shadowExit -eq 0
    $restPass = $null -ne $restSummary -and [string]$restSummary.verdict -eq "PASS" -and [int]$restSummary.failed_probe_count -eq 0 -and [int]$restSummary.passed_probe_count -eq [int]$restSummary.probe_count
    $combined = [ordered]@{
        schema_version = "0.1"
        run_id = $RunId
        started_at_utc = $startedAt.ToString("o")
        stopped_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
        environment = "PRODUCTION"
        execution_enabled = $false
        orders_authorized = $false
        openapi_shadow_exit_code = $shadowExit
        rest_series_exit_code = $restExit
        rest_series_exit_code_authoritative = $false
        rest_series_summary_authoritative = $true
        openapi_shadow_verdict = $(if ($null -ne $shadowSummary) { [string]$shadowSummary.verdict } else { "MISSING" })
        rest_series_verdict = $(if ($null -ne $restSummary) { [string]$restSummary.verdict } else { "MISSING" })
        rest_probe_count = $(if ($null -ne $restSummary) { [int]$restSummary.probe_count } else { 0 })
        rest_expected_read_only_market_requests = $(if ($null -ne $restSummary) { [int]$restSummary.expected_total_read_only_market_requests } else { 0 })
        credential_values_logged = $false
        credential_source = $credentialSource
        credential_values_persisted_by_launcher = $false
        verdict = $(if ($shadowPass -and $restPass) { "PASS" } else { "REVIEW_REQUIRED" })
    }
    $combined | ConvertTo-Json -Depth 10 | Set-Content $combinedSummaryPath -Encoding UTF8
    Write-Host ("Combined verdict: " + $combined.verdict)
    Write-Host ("Run ID: " + $RunId)
    Write-Host ("Combined summary: " + $combinedSummaryPath)
    if ($combined.verdict -eq "PASS") { exit 0 }
    exit 1
} finally {
    if ($null -ne $restProcess -and -not $restProcess.HasExited) {
        Stop-Process -Id $restProcess.Id -Force -ErrorAction SilentlyContinue
    }
    if ($SecretProvider -eq "environment") {
        $env:KIWOOM_APP_KEY = $null
        $env:KIWOOM_APP_SECRET = $null
    }
    $plainKey = $null
    $plainSecret = $null
    $secureKey = $null
    $secureSecret = $null
}
