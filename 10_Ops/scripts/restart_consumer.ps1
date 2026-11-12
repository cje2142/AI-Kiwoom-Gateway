param([switch]$Json)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")

$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

$statusText = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "status_gateway.ps1") -Json
if ($LASTEXITCODE -notin @(0,1,2)) { throw "status_gateway failed" }
$status = ($statusText | Out-String) | ConvertFrom-Json

$adapterReady = (
    [string]$status.adapter.process_state -eq "RUNNING" -and
    $status.adapter.health_reachable -eq $true -and
    $status.adapter.connected -eq $true -and
    [string]$status.adapter.server_type -eq "PRODUCTION" -and
    $status.adapter.realtime_registered -eq $true -and
    $status.adapter.execution_enabled -eq $false
)
if (-not $adapterReady) {
    throw "Consumer reconnect requires Adapter READY / PRODUCTION / realtime registered / execution disabled"
}

# Resolve and validate the entire launch configuration before changing the
# currently running Consumer. Reconnect remains a lifecycle operation.
$python = Get-PythonExecutable
$runner = Resolve-RepoRelativePath $repo ([string]$config.consumer.runner_relative_path)
if (-not (Test-Path $runner)) { throw "Consumer runner missing: $runner" }

$args = @($runner, "--bind", [string]$config.consumer.bind_host, "--port", [string]$config.consumer.port)

# Market Capture remains opt-in. Resolve the canonical relative path beneath
# the explicitly configured and validated operational Gateway checkout.
$marketCaptureProperty = $config.consumer.PSObject.Properties["market_capture"]
if ($null -ne $marketCaptureProperty -and [bool]$marketCaptureProperty.Value.enabled) {
    $marketCapture = $marketCaptureProperty.Value
    $databaseRelativePath = [string]$marketCapture.database_relative_path
    $operationalDataRoot = [string]$marketCapture.operational_data_root
    if ([string]::IsNullOrWhiteSpace($databaseRelativePath)) {
        throw "consumer.market_capture.database_relative_path is required when market_capture.enabled=true"
    }
    if ([string]::IsNullOrWhiteSpace($operationalDataRoot)) {
        throw "consumer.market_capture.operational_data_root is required when market_capture.enabled=true"
    }
    if ($null -eq $marketCapture.max_age_sec -or [double]$marketCapture.max_age_sec -le 0) {
        throw "consumer.market_capture.max_age_sec must be positive when enabled"
    }
    if ($null -eq $marketCapture.start_after_sequence -or [long]$marketCapture.start_after_sequence -lt 0) {
        throw "consumer.market_capture.start_after_sequence must be non-negative when enabled"
    }
    if ($null -eq $marketCapture.poll_sec -or [double]$marketCapture.poll_sec -lt 0.2) {
        throw "consumer.market_capture.poll_sec must be at least 0.2 when enabled"
    }

    $captureDatabase = Resolve-GatewayOperationalDbPath $operationalDataRoot $databaseRelativePath
    if (-not (Test-Path -LiteralPath $captureDatabase -PathType Leaf)) {
        throw "Configured market capture database does not exist: $captureDatabase"
    }
    $args += @(
        "--market-capture-db", $databaseRelativePath,
        "--market-capture-db-root", $operationalDataRoot,
        "--market-capture-max-age-sec", ([double]$marketCapture.max_age_sec).ToString([Globalization.CultureInfo]::InvariantCulture),
        "--market-capture-start-after-sequence", ([long]$marketCapture.start_after_sequence).ToString([Globalization.CultureInfo]::InvariantCulture),
        "--market-capture-poll-sec", ([double]$marketCapture.poll_sec).ToString([Globalization.CultureInfo]::InvariantCulture)
    )
}

$consumerState = Get-ManagedProcessState $paths "consumer"
$stopped = $false
if ($consumerState.State -eq "STALE_PID") {
    Remove-PidRecord $paths "consumer"
    $consumerState = Get-ManagedProcessState $paths "consumer"
}
if ($consumerState.State -eq "PID_MISMATCH") {
    throw "Consumer PID identity mismatch; refusing reconnect"
}
if ($consumerState.State -eq "RUNNING") {
    if (-not $consumerState.Verified) { throw "Consumer process is not verified" }
    Stop-Process -Id $consumerState.Pid -Force -ErrorAction Stop
    Start-Sleep -Milliseconds 500
    Remove-PidRecord $paths "consumer"
    $stopped = $true
    Write-OpsLog $paths "consumer reconnect stopped pid=$($consumerState.Pid)"
}

if (Test-TcpPortOpen ([string]$config.consumer.bind_host) ([int]$config.consumer.port)) {
    throw "Consumer port still in use; refusing duplicate reconnect"
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$stdout = Join-Path $paths.Logs ("consumer_" + $stamp + "_stdout.log")
$stderr = Join-Path $paths.Logs ("consumer_" + $stamp + "_stderr.log")
$coreSrc = Join-Path $repo "04_Core\src"
$previousPythonPath = $env:PYTHONPATH
$env:PYTHONPATH = if ([string]::IsNullOrWhiteSpace($previousPythonPath)) {
    $coreSrc
} else {
    $coreSrc + [IO.Path]::PathSeparator + $previousPythonPath
}
try {
    $consumer = Start-Process -FilePath $python -ArgumentList $args -WorkingDirectory $repo -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
} finally {
    if ($null -eq $previousPythonPath) {
        Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
    } else {
        $env:PYTHONPATH = $previousPythonPath
    }
}
Start-Sleep -Milliseconds 1000
if ($consumer.HasExited) { throw "Consumer exited during reconnect with code $($consumer.ExitCode)" }
Save-ManagedProcess $paths "consumer" $consumer "run_consumer_api.py"

$health = Invoke-LocalJson ("http://$($config.consumer.bind_host):$($config.consumer.port)/health")
$ready = $health.Ok -and [string]$health.Body.status -eq "READY"
Write-OpsLog $paths "consumer reconnect started pid=$($consumer.Id) health=$($health.Body.status)"

$result = [ordered]@{
    schema_version = "consumer-reconnect-0.1"
    stopped_existing = $stopped
    consumer_pid = $consumer.Id
    health_reachable = [bool]$health.Ok
    health_status = if ($health.Ok) { [string]$health.Body.status } else { $null }
    ready = $ready
    adapter_preserved = $true
    login_performed = $false
    execution_used = $false
    orders_used = $false
}

if ($Json) { $result | ConvertTo-Json -Depth 6 } else {
    Write-Host "Consumer reconnect complete"
    Write-Host ("PID    : " + $consumer.Id)
    Write-Host ("Health : " + $(if ($health.Ok) { $health.Body.status } else { "UNREACHABLE" }))
}
if ($ready) { exit 0 }
exit 1
