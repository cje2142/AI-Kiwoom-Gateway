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

$python = Get-PythonExecutable
$runner = Resolve-RepoRelativePath $repo ([string]$config.consumer.runner_relative_path)
if (-not (Test-Path $runner)) { throw "Consumer runner missing: $runner" }

# Validate optional market-poller arguments before stopping the current Consumer.
$marketCaptureArgs = @()
$marketCapture = $config.consumer.market_capture
if ($marketCapture.enabled -eq $true) {
    $expectedRoot = [IO.Path]::GetFullPath("D:\chatgpr\AI-Kiwoom-Gateway")
    $configuredRoot = [string]$marketCapture.operational_data_root
    if ([string]::IsNullOrWhiteSpace($configuredRoot)) {
        throw "market_capture.operational_data_root is required when market capture is enabled"
    }
    $resolvedRoot = [IO.Path]::GetFullPath($configuredRoot)
    $trimChars = [char[]]@([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    if (-not [string]::Equals($resolvedRoot.TrimEnd($trimChars), $expectedRoot.TrimEnd($trimChars), [StringComparison]::OrdinalIgnoreCase)) {
        throw "market_capture.operational_data_root must equal the canonical Gateway workspace"
    }
    if (-not (Test-Path -LiteralPath (Join-Path $resolvedRoot ".git") -PathType Container) -or
        -not (Test-Path -LiteralPath (Join-Path $resolvedRoot "PROJECT_INSTRUCTIONS.md") -PathType Leaf) -or
        -not (Test-Path -LiteralPath (Join-Path $resolvedRoot "04_Core\storage\schema_v0.1.sql") -PathType Leaf)) {
        throw "canonical operational data root markers are missing"
    }
    $gitConfigPath = Join-Path $resolvedRoot ".git\config"
    if (-not (Test-Path -LiteralPath $gitConfigPath -PathType Leaf)) {
        throw "canonical operational data root Git config is missing"
    }
    $gitConfig = Get-Content -LiteralPath $gitConfigPath -Raw
    $originMatch = [regex]::Match($gitConfig, '(?ms)^\[remote "origin"\]\s*\n(.*?)(?=^\[|\z)')
    if (-not $originMatch.Success -or
        $originMatch.Groups[1].Value -notmatch '(?im)^\s*url\s*=\s*(https://github\.com/cje2142/AI-Kiwoom-Gateway\.git|git@github\.com:cje2142/AI-Kiwoom-Gateway\.git)\s*
    $expectedDb = "runtime_data/market_capture/market_raw.sqlite3"
    $dbPath = Join-Path $resolvedRoot "runtime_data\market_capture\market_raw.sqlite3"
    if ([string]$marketCapture.database_relative_path -ne $expectedDb) {
        throw "market_capture.database_relative_path must use the approved canonical relative path"
    }
    if (-not (Test-Path -LiteralPath $dbPath -PathType Leaf)) {
        throw "approved operational Raw DB does not exist; refusing Consumer transition"
    }
    if ($null -eq $marketCapture.max_age_sec -or [double]$marketCapture.max_age_sec -le 0) {
        throw "market_capture.max_age_sec must be positive"
    }
    if ($null -eq $marketCapture.start_after_sequence -or [long]$marketCapture.start_after_sequence -lt 0) {
        throw "market_capture.start_after_sequence must be non-negative"
    }
    if ($null -eq $marketCapture.poll_sec -or [double]$marketCapture.poll_sec -lt 0.2) {
        throw "market_capture.poll_sec must be at least 0.2"
    }
    $marketCaptureArgs += @(
        "--market-capture-db", $expectedDb,
        "--market-capture-operational-data-root", $resolvedRoot,
        "--market-capture-max-age-sec", [string]$marketCapture.max_age_sec,
        "--market-capture-start-after-sequence", [string]$marketCapture.start_after_sequence,
        "--market-capture-poll-sec", [string]$marketCapture.poll_sec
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
$args = @($runner, "--bind", [string]$config.consumer.bind_host, "--port", [string]$config.consumer.port) + $marketCaptureArgs
$consumer = Start-Process -FilePath $python -ArgumentList $args -WorkingDirectory $repo -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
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
) {
        throw "canonical operational data root origin is not AI-Kiwoom-Gateway"
    }
    $expectedDb = "runtime_data/market_capture/market_raw.sqlite3"
    $dbPath = Join-Path $resolvedRoot "runtime_data\market_capture\market_raw.sqlite3"
    if ([string]$marketCapture.database_relative_path -ne $expectedDb) {
        throw "market_capture.database_relative_path must use the approved canonical relative path"
    }
    if (-not (Test-Path -LiteralPath $dbPath -PathType Leaf)) {
        throw "approved operational Raw DB does not exist; refusing Consumer transition"
    }
    if ($null -eq $marketCapture.max_age_sec -or [double]$marketCapture.max_age_sec -le 0) {
        throw "market_capture.max_age_sec must be positive"
    }
    if ($null -eq $marketCapture.start_after_sequence -or [long]$marketCapture.start_after_sequence -lt 0) {
        throw "market_capture.start_after_sequence must be non-negative"
    }
    if ($null -eq $marketCapture.poll_sec -or [double]$marketCapture.poll_sec -lt 0.2) {
        throw "market_capture.poll_sec must be at least 0.2"
    }
    $marketCaptureArgs += @(
        "--market-capture-db", $expectedDb,
        "--market-capture-operational-data-root", $resolvedRoot,
        "--market-capture-max-age-sec", [string]$marketCapture.max_age_sec,
        "--market-capture-start-after-sequence", [string]$marketCapture.start_after_sequence,
        "--market-capture-poll-sec", [string]$marketCapture.poll_sec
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
$args = @($runner, "--bind", [string]$config.consumer.bind_host, "--port", [string]$config.consumer.port) + $marketCaptureArgs
$consumer = Start-Process -FilePath $python -ArgumentList $args -WorkingDirectory $repo -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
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
