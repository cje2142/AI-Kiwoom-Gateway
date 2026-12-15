param([switch]$NoLoginRequest, [switch]$ResearchHistoryProbe)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")

# Resolve the stable operator identity from the protected per-user file.
# Never emit the UUID or its fingerprint to logs or console.
$identityPath = Join-Path $env:LOCALAPPDATA "AI-Kiwoom-Gateway\operator-identity\source-installation-id.json"
if (-not (Test-Path -LiteralPath $identityPath -PathType Leaf)) {
    throw "Operator SourceInstallationId file is missing; refusing Adapter launch"
}
try {
    $identity = Get-Content -LiteralPath $identityPath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
} catch {
    throw "Operator SourceInstallationId file is invalid JSON; refusing Adapter launch"
}
if ([string]$identity.schema_version -cne "1.0" -or
    [string]$identity.purpose -cne "AI-Kiwoom-Gateway Adapter SourceInstallationId" -or
    [string]$identity.fingerprint_algorithm -cne "SHA-256") {
    throw "Operator SourceInstallationId file schema/purpose/algorithm is invalid"
}
$sourceInstallationId = [string]$identity.source_installation_id
$parsedSourceInstallationId = [Guid]::Empty
if (-not [Guid]::TryParse($sourceInstallationId, [ref]$parsedSourceInstallationId) -or
    $sourceInstallationId -cne $parsedSourceInstallationId.ToString("D").ToLowerInvariant()) {
    throw "Operator SourceInstallationId is not a canonical GUID"
}
$sha = [Security.Cryptography.SHA256]::Create()
try {
    $computedFingerprint = ([BitConverter]::ToString(
        $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($sourceInstallationId))
    )).Replace("-", "")
} finally {
    $sha.Dispose()
}
if ($computedFingerprint -cne [string]$identity.source_installation_id_sha256) {
    throw "Operator SourceInstallationId fingerprint mismatch; refusing Adapter launch"
}
if ([string]$identity.status -cne "PROVISIONED_NOT_APPLIED") {
    throw "Operator SourceInstallationId file status is not eligible for launch"
}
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

if ($adapterState.State -eq "RUNNING") {
    $adapterBase = "http://$($config.adapter.bind_host):$($config.adapter.port)"
    $adapterStatusResult = Invoke-LocalJson ($adapterBase + "/status")

    if ($null -eq $adapterStatusResult -or
        -not $adapterStatusResult.Ok -or
        $null -eq $adapterStatusResult.Body) {
        throw "Running Adapter /status query failed; refusing Consumer launch"
    }

    $identityProperty = $adapterStatusResult.Body.PSObject.Properties["SourceInstallationId"]
    if ($null -eq $identityProperty) {
        throw "Running Adapter /status has no SourceInstallationId; refusing Consumer launch"
    }

    $reportedSourceInstallationId = [string]$identityProperty.Value
    $reportedGuid = [Guid]::Empty
    if ([string]::IsNullOrWhiteSpace($reportedSourceInstallationId) -or
        -not [Guid]::TryParse($reportedSourceInstallationId, [ref]$reportedGuid) -or
        $reportedGuid -ne $parsedSourceInstallationId) {
        throw "Running Adapter SourceInstallationId mismatch; refusing Consumer launch"
    }
}
if ($adapterState.State -ne "RUNNING" -and $config.adapter.enabled) {
    if (Test-TcpPortOpen ([string]$config.adapter.bind_host) ([int]$config.adapter.port)) {
        throw "Adapter localhost port is already in use by an unmanaged process"
    }
    $exe = Resolve-RepoRelativePath $repo ([string]$config.adapter.exe_relative_path)
    if (-not (Test-Path $exe)) { throw "Adapter executable missing: $exe" }
    $args = @("--bind", [string]$config.adapter.bind_host, "--port", [string]$config.adapter.port)

    # Identity was loaded and integrity-checked from the operator file above.
    $args += @("--source-installation-id", $parsedSourceInstallationId.ToString("D"))

    # Stock realtime subscriptions are explicit opt-in.
    $stockSymbolsProperty = $config.adapter.PSObject.Properties["stock_symbols"]
    $stockSymbols = @()

    if ($null -ne $stockSymbolsProperty) {
        $configuredSymbols = $stockSymbolsProperty.Value
        if ($configuredSymbols -isnot [System.Array]) {
            throw "adapter.stock_symbols must be an array"
        }
        if ($configuredSymbols.Count -gt 100) {
            throw "adapter.stock_symbols cannot contain more than 100 symbols"
        }

        $seenSymbols = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::Ordinal)
        foreach ($symbol in $configuredSymbols) {
            if ($symbol -isnot [string] -or $symbol -cnotmatch '^[0-9]{6}$') {
                throw "Invalid stock symbol; expected exactly six numeric digits"
            }
            if (-not $seenSymbols.Add($symbol)) {
                throw "Duplicate stock symbol: $symbol"
            }
            $stockSymbols += $symbol
        }
    }

    if ($stockSymbols.Count -gt 0) {
        $args += @("--stock-symbols", ($stockSymbols -join ","))
    }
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

    # Market capture ingestion is explicitly opt-in and reads an existing DB only.
    $marketCaptureProperty = $config.consumer.PSObject.Properties["market_capture"]
    if ($null -ne $marketCaptureProperty -and [bool]$marketCaptureProperty.Value.enabled) {
        $marketCapture = $marketCaptureProperty.Value
        $databaseRelativePath = [string]$marketCapture.database_relative_path
        if ([string]::IsNullOrWhiteSpace($databaseRelativePath)) {
            throw "consumer.market_capture.database_relative_path is required when market_capture.enabled=true"
        }
        if ([IO.Path]::IsPathRooted($databaseRelativePath)) {
            throw "consumer.market_capture.database_relative_path must be repository-relative"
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

        $captureDatabase = Resolve-RepoRelativePath $repo $databaseRelativePath
        if (-not (Test-Path -LiteralPath $captureDatabase -PathType Leaf)) {
            throw "Configured market capture database does not exist: $captureDatabase"
        }
        $args += @(
            "--market-capture-db", $captureDatabase,
            "--market-capture-max-age-sec", ([double]$marketCapture.max_age_sec).ToString([Globalization.CultureInfo]::InvariantCulture),
            "--market-capture-start-after-sequence", ([long]$marketCapture.start_after_sequence).ToString([Globalization.CultureInfo]::InvariantCulture),
            "--market-capture-poll-sec", ([double]$marketCapture.poll_sec).ToString([Globalization.CultureInfo]::InvariantCulture)
        )
    }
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
    Start-Sleep -Milliseconds 700
    if ($consumer.HasExited) { throw "Consumer exited during startup with code $($consumer.ExitCode)" }
    Save-ManagedProcess $paths "consumer" $consumer "run_consumer_api.py"
    Write-OpsLog $paths "consumer started pid=$($consumer.Id)"
}

$keyPresent = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable([string]$config.rest.app_key_env))
$secretPresent = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable([string]$config.rest.app_secret_env))
Write-OpsLog $paths "REST mode=$($config.rest.mode) credential_env_present=$($keyPresent -and $secretPresent)"
& (Join-Path $PSScriptRoot "status_gateway.ps1")
