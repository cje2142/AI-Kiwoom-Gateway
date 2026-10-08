param([switch]$NoLoginRequest, [switch]$ResearchHistoryProbe)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config
$runtimeMetricsDir = Initialize-CoreRuntimeMetrics $paths
Write-OpsLog $paths "START requested; read_only=true execution_enabled=false"
Write-OpsLog $paths ("core runtime metrics dir=" + $runtimeMetricsDir)

$adapterState = Get-ManagedProcessState $paths "adapter"
if ($adapterState.State -eq "STALE_PID") {
    Remove-PidRecord $paths "adapter"
    $adapterState = Get-ManagedProcessState $paths "adapter"
}
if ($adapterState.State -eq "PID_MISMATCH") {
    throw "Adapter PID record does not match the recorded process; refusing duplicate start"
}
if ($adapterState.State -ne "RUNNING" -and $config.adapter.enabled) {
    if (Test-TcpPortOpen ([string]$config.adapter.bind_host) ([int]$config.adapter.port)) {
        throw "Adapter localhost port is already in use by an unmanaged process"
    }
    $exe = Resolve-RepoRelativePath $repo ([string]$config.adapter.exe_relative_path)
    if (-not (Test-Path $exe)) { throw "Adapter executable missing: $exe" }
    $args = @("--bind", [string]$config.adapter.bind_host, "--port", [string]$config.adapter.port)
    if ($config.adapter.request_login_on_start -and -not $NoLoginRequest) { $args += "--login" }
    $researchProbeEnabled = ([bool]$config.adapter.research_history_probe_enabled) -or $ResearchHistoryProbe
    if ($researchProbeEnabled) { $args += "--research-history-probe" }
    Write-OpsLog $paths ("adapter launch flags login=" + ($args -contains "--login") + " research_history_probe=" + $researchProbeEnabled)
    $adapter = Start-Process -FilePath $exe -ArgumentList $args -WorkingDirectory (Split-Path $exe) -PassThru
    Start-Sleep -Milliseconds 700
    if ($adapter.HasExited) { throw "Adapter exited during startup with code $($adapter.ExitCode)" }
    Save-ManagedProcess $paths "adapter" $adapter "AI.Kiwoom.OpenApi.WindowsAdapter.exe"
    if ($researchProbeEnabled) {
        $adapterCim = Get-CimInstance Win32_Process -Filter "ProcessId = $($adapter.Id)" -ErrorAction SilentlyContinue
        $adapterCommandLine = if ($null -eq $adapterCim) { "" } else { [string]$adapterCim.CommandLine }
        if ($adapterCommandLine.IndexOf("--research-history-probe", [StringComparison]::OrdinalIgnoreCase) -lt 0) {
            throw "Research history probe was required but the Adapter launch flag was not present"
        }
    }
    Write-OpsLog $paths "adapter started pid=$($adapter.Id) login_request=$($args -contains '--login') research_history_probe=$($args -contains '--research-history-probe')"
}

$consumerState = Get-ManagedProcessState $paths "consumer"
if ($consumerState.State -eq "STALE_PID") {
    Remove-PidRecord $paths "consumer"
    $consumerState = Get-ManagedProcessState $paths "consumer"
}
if ($consumerState.State -eq "PID_MISMATCH") {
    throw "Consumer PID record does not match the recorded process; refusing duplicate start"
}
if ($consumerState.State -ne "RUNNING" -and $config.consumer.enabled) {
    if (Test-TcpPortOpen ([string]$config.consumer.bind_host) ([int]$config.consumer.port)) {
        throw "Consumer localhost port is already in use by an unmanaged process"
    }
    $python = Get-PythonExecutable
    $runner = Resolve-RepoRelativePath $repo ([string]$config.consumer.runner_relative_path)
    if (-not (Test-Path $runner)) { throw "Consumer runner missing: $runner" }
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $stdout = Join-Path $paths.Logs ("consumer_" + $stamp + "_stdout.log")
    $stderr = Join-Path $paths.Logs ("consumer_" + $stamp + "_stderr.log")
    $args = @($runner, "--bind", [string]$config.consumer.bind_host, "--port", [string]$config.consumer.port)
    $consumer = Start-Process -FilePath $python -ArgumentList $args -WorkingDirectory $repo -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
    Start-Sleep -Milliseconds 700
    if ($consumer.HasExited) { throw "Consumer exited during startup with code $($consumer.ExitCode)" }
    Save-ManagedProcess $paths "consumer" $consumer "run_consumer_api.py"
    Write-OpsLog $paths "consumer started pid=$($consumer.Id)"
}

$keyPresent = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable([string]$config.rest.app_key_env))
$secretPresent = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable([string]$config.rest.app_secret_env))
Write-OpsLog $paths "REST mode=$($config.rest.mode) credential_env_present=$($keyPresent -and $secretPresent)"
& (Join-Path $PSScriptRoot "status_gateway.ps1")
