param(
    [Parameter(Mandatory=$true)][string]$RunId,
    [int]$DurationSeconds = 1800,
    [int]$IntervalSec = 0,
    [ValidateSet("environment", "windows-credential-manager")]
    [string]$SecretProvider = "environment"
)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$opsPaths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config
if ($config.rest_shadow.enabled -ne $true) { throw "REST Shadow is disabled" }

if ($SecretProvider -eq "environment") {
    $keyPresent = -not [string]::IsNullOrWhiteSpace(
        [Environment]::GetEnvironmentVariable([string]$config.rest.app_key_env)
    )
    $secretPresent = -not [string]::IsNullOrWhiteSpace(
        [Environment]::GetEnvironmentVariable([string]$config.rest.app_secret_env)
    )
    if (-not $keyPresent -or -not $secretPresent) {
        throw "REST credentials are not present in this process environment"
    }
}
if ($DurationSeconds -lt 1) { throw "DurationSeconds must be >= 1" }
if ($IntervalSec -le 0) { $IntervalSec = [int]$config.rest_shadow.probe_interval_sec }
if ($IntervalSec -lt 1) { throw "IntervalSec must be >= 1" }

$metricsDir = Initialize-CoreRuntimeMetrics $opsPaths
$root = Join-Path $opsPaths.Root "rest_shadow_runs"
if (-not (Test-Path $root)) { New-Item -ItemType Directory -Path $root -Force | Out-Null }
$runDir = Join-Path $root $RunId
if (Test-Path $runDir) { throw "REST shadow run already exists: $runDir" }
New-Item -ItemType Directory -Path $runDir -Force | Out-Null
$started = [DateTimeOffset]::UtcNow
$watch = [Diagnostics.Stopwatch]::StartNew()
$probes = [System.Collections.Generic.List[object]]::new()
$probeIndex = 0
$targetElapsed = 0.0
$tool = Resolve-RepoRelativePath $repo ([string]$config.rest_shadow.capture_tool)
$python = Get-PythonExecutable

try {
    while ($targetElapsed -le $DurationSeconds) {
        $remaining = $targetElapsed - $watch.Elapsed.TotalSeconds
        if ($remaining -gt 0) {
            Start-Sleep -Milliseconds ([int][math]::Ceiling($remaining * 1000))
        }

        $probeIndex++
        $stamp = [DateTimeOffset]::UtcNow
        $prefix = "probe_" + $probeIndex.ToString("00")
        $db = Join-Path $runDir ($prefix + ".sqlite3")
        $manifest = Join-Path $runDir ($prefix + "_manifest.json")
        $stdout = Join-Path $runDir ($prefix + "_stdout.log")
        $stderr = Join-Path $runDir ($prefix + "_stderr.log")

        $args = @(
            $tool,
            "--db", $db,
            "--manifest", $manifest,
            "--ack-read-only-production",
            "--secret-provider", $SecretProvider
        )
        $process = Start-Process -FilePath $python -ArgumentList $args -WorkingDirectory $repo -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru -Wait
        $exitCode = [int]$process.ExitCode

        $probe = [ordered]@{
            probe_index = $probeIndex
            started_at_utc = $stamp.ToString("o")
            elapsed_sec = [math]::Round($watch.Elapsed.TotalSeconds, 3)
            exit_code = $exitCode
            passed = ($exitCode -eq 0)
            manifest = $manifest
            db = $db
        }
        $probes.Add([pscustomobject]$probe)
        Write-Host ("REST probe {0} exit={1} elapsed={2}s" -f $probeIndex, $exitCode, $probe.elapsed_sec)

        if ($targetElapsed -ge $DurationSeconds) { break }
        $targetElapsed += $IntervalSec
        if ($targetElapsed -gt $DurationSeconds -and $watch.Elapsed.TotalSeconds -lt $DurationSeconds) {
            $targetElapsed = [double]$DurationSeconds
        }
    }
} finally {
    $watch.Stop()
}

$passed = @($probes | Where-Object { $_.passed }).Count
$failed = $probes.Count - $passed
$summary = [ordered]@{
    schema_version = "0.1"
    run_id = $RunId
    started_at_utc = $started.ToString("o")
    stopped_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    duration_sec = [math]::Round($watch.Elapsed.TotalSeconds, 3)
    interval_sec = $IntervalSec
    probe_count = $probes.Count
    passed_probe_count = $passed
    failed_probe_count = $failed
    expected_read_only_market_requests_per_probe = [int]$config.rest_shadow.expected_read_only_market_requests_per_probe
    expected_total_read_only_market_requests = ($probes.Count * [int]$config.rest_shadow.expected_read_only_market_requests_per_probe)
    execution_enabled = $false
    orders_authorized = $false
    credentials_persisted_by_runner = $false
    runtime_metrics_dir = $metricsDir
    probes = @($probes)
    verdict = $(if ($failed -eq 0 -and $probes.Count -ge 2) { "PASS" } else { "REVIEW_REQUIRED" })
}
$summaryPath = Join-Path $runDir "summary.json"
$summary | ConvertTo-Json -Depth 10 | Set-Content $summaryPath -Encoding UTF8
Write-Host ("REST series verdict: " + $summary.verdict)
Write-Host ("REST summary: " + $summaryPath)
if ($summary.verdict -eq "PASS") { exit 0 }
exit 1
