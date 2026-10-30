Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-OpsRepoRoot {
    return [IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\.."))
}

function Get-OpsConfig {
    param([Parameter(Mandatory=$true)][string]$RepoRoot)
    $path = Join-Path $RepoRoot "10_Ops\config\ops_config_v0.1.json"
    if (-not (Test-Path $path)) { throw "Ops config missing: $path" }
    return Get-Content -Raw -Path $path | ConvertFrom-Json
}

function Initialize-OpsRuntime {
    param($RepoRoot, $Config)
    $root = Join-Path $RepoRoot ([string]$Config.runtime.ops_root)
    $pids = Join-Path $root "pids"
    $logs = Join-Path $root "logs"
    foreach ($path in @($root, $pids, $logs)) {
        if (-not (Test-Path $path)) { New-Item -ItemType Directory -Path $path -Force | Out-Null }
    }
    return [pscustomobject]@{ Root=$root; Pids=$pids; Logs=$logs }
}

function Assert-LocalBind {
    param([string]$HostName)
    if ($HostName -notin @("127.0.0.1", "localhost")) {
        throw "Ops v0.1 requires localhost-only bind: $HostName"
    }
}
function Assert-OpsSafety {
    param($RepoRoot, $Config)
    if ($Config.mode -ne "READ_ONLY") { throw "Ops mode must remain READ_ONLY" }
    if ($Config.auto_start -ne $false) { throw "PC auto-start must remain disabled" }
    if ($Config.openapi_login -ne "MANUAL_INTERACTIVE") { throw "OpenAPI+ login must remain manual interactive" }
    if ($Config.safety.execution_enabled -ne $false) { throw "ExecutionEnabled must remain false" }
    if ($Config.safety.orders_authorized -ne $false) { throw "Orders must remain unauthorized" }
    Assert-LocalBind ([string]$Config.adapter.bind_host)
    Assert-LocalBind ([string]$Config.consumer.bind_host)

    $gateway = Get-Content -Raw (Join-Path $RepoRoot "03_Config\gateway_config.example.json") | ConvertFrom-Json
    if ($gateway.execution.enabled -ne $false) { throw "Gateway execution.enabled safety invariant failed" }
    $storage = Get-Content -Raw (Join-Path $RepoRoot "03_Config\storage_policy_v0.1.json") | ConvertFrom-Json
    if ($storage.replay.execution_enabled -ne $false) { throw "Storage replay execution safety invariant failed" }
}

function Write-OpsLog {
    param($Paths, [string]$Message)
    $stamp = [DateTimeOffset]::Now.ToString("yyyy-MM-ddTHH:mm:ss.fffzzz")
    $line = "$stamp $Message"
    $file = Join-Path $Paths.Logs ("ops_" + (Get-Date -Format "yyyyMMdd") + ".log")
    Add-Content -Path $file -Value $line
}

function Get-PidFile {
    param($Paths, [string]$Role)
    return Join-Path $Paths.Pids ($Role + ".json")
}
function Save-ManagedProcess {
    param($Paths, [string]$Role, [System.Diagnostics.Process]$Process, [string]$Marker)
    $record = [ordered]@{
        role = $Role
        pid = $Process.Id
        marker = $Marker
        started_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    }
    $record | ConvertTo-Json | Set-Content -Path (Get-PidFile $Paths $Role) -Encoding UTF8
}

function Get-ManagedProcessState {
    param($Paths, [string]$Role)
    $pidFile = Get-PidFile $Paths $Role
    if (-not (Test-Path $pidFile)) {
        return [pscustomobject]@{ Role=$Role; State="NOT_STARTED"; Pid=$null; Verified=$false }
    }
    $record = Get-Content -Raw $pidFile | ConvertFrom-Json
    $process = Get-Process -Id ([int]$record.pid) -ErrorAction SilentlyContinue
    if ($null -eq $process) {
        return [pscustomobject]@{ Role=$Role; State="STALE_PID"; Pid=[int]$record.pid; Verified=$false }
    }

    $verified = $false
    try {
        $cim = Get-CimInstance Win32_Process -Filter "ProcessId = $($record.pid)" -ErrorAction Stop
        $cmd = [string]$cim.CommandLine
        if ($cmd.IndexOf([string]$record.marker, [StringComparison]::OrdinalIgnoreCase) -ge 0) { $verified = $true }
    } catch { }
    if (-not $verified) {
        try {
            $image = [string]$process.Path
            if ($image.IndexOf([string]$record.marker, [StringComparison]::OrdinalIgnoreCase) -ge 0) { $verified = $true }
        } catch { }
    }
    $state = if ($verified) { "RUNNING" } else { "PID_MISMATCH" }
    return [pscustomobject]@{ Role=$Role; State=$state; Pid=[int]$record.pid; Verified=$verified }
}

function Remove-PidRecord {
    param($Paths, [string]$Role)
    $path = Get-PidFile $Paths $Role
    if (Test-Path $path) { Remove-Item -Path $path -Force }
}

function Invoke-LocalJson {
    param([string]$Url)
    try {
        $body = Invoke-RestMethod -Uri $Url -Method Get -TimeoutSec 2
        return [pscustomobject]@{ Ok=$true; Body=$body; Error=$null }
    } catch {
        return [pscustomobject]@{ Ok=$false; Body=$null; Error=$_.Exception.Message }
    }
}

function Test-TcpPortOpen {
    param([string]$HostName, [int]$Port)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect($HostName, $Port, $null, $null)
        if (-not $async.AsyncWaitHandle.WaitOne(300)) { return $false }
        $client.EndConnect($async)
        return $client.Connected
    } catch { return $false } finally { $client.Close() }
}
function Get-ConsumerLaunchArguments {
    param($RepoRoot, $Config)

    $runner = Resolve-RepoRelativePath $RepoRoot ([string]$Config.consumer.runner_relative_path)
    if (-not (Test-Path $runner)) { throw "Consumer runner missing: $runner" }

    $launchArgs = @(
        $runner,
        "--bind", [string]$Config.consumer.bind_host,
        "--port", [string]$Config.consumer.port
    )

    # Market capture ingestion is explicitly opt-in and reads an existing DB only.
    $marketCaptureProperty = $Config.consumer.PSObject.Properties["market_capture"]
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

        $captureDatabase = Resolve-RepoRelativePath $RepoRoot $databaseRelativePath
        if (-not (Test-Path -LiteralPath $captureDatabase -PathType Leaf)) {
            throw "Configured market capture database does not exist: $captureDatabase"
        }
        $launchArgs += @(
            "--market-capture-db", $captureDatabase,
            "--market-capture-max-age-sec", ([double]$marketCapture.max_age_sec).ToString([Globalization.CultureInfo]::InvariantCulture),
            "--market-capture-start-after-sequence", ([long]$marketCapture.start_after_sequence).ToString([Globalization.CultureInfo]::InvariantCulture),
            "--market-capture-poll-sec", ([double]$marketCapture.poll_sec).ToString([Globalization.CultureInfo]::InvariantCulture)
        )
    }

    return ,$launchArgs
}

function Get-PythonExecutable {
    $cmd = Get-Command python -ErrorAction Stop
    return [string]$cmd.Source
}

function Resolve-RepoRelativePath {
    param([string]$RepoRoot, [string]$RelativePath)
    $native = $RelativePath.Replace("/", "\")
    return [IO.Path]::GetFullPath((Join-Path $RepoRoot $native))
}

function Initialize-CoreRuntimeMetrics {
    param($Paths)
    $dir = Join-Path $Paths.Root "runtime_metrics"
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    $env:AI_KIWOOM_OPS_RUNTIME_METRICS_DIR = $dir
    return $dir
}
