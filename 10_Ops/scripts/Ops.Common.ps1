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
function Get-PythonExecutable {
    $cmd = Get-Command python -ErrorAction Stop
    return [string]$cmd.Source
}

function Resolve-RepoRelativePath {
    param([string]$RepoRoot, [string]$RelativePath)
    $native = $RelativePath.Replace("/", "\")
    return [IO.Path]::GetFullPath((Join-Path $RepoRoot $native))
}


function Resolve-RepoRelativeDbPath {
    param(
        [Parameter(Mandatory=$true)][string]$RepoRoot,
        [Parameter(Mandatory=$true)][AllowEmptyString()][string]$RelativePath
    )
    $rootText = [string]$RepoRoot
    $rootIsFullyQualified = (
        $rootText -match '^[A-Za-z]:\\' -or
        $rootText -match '^\\\\[^\\]+\\[^\\]+(?:\\|$)'
    )
    if (-not $rootIsFullyQualified) {
        throw "Repository root must be a fully-qualified absolute path"
    }
    if ([string]::IsNullOrWhiteSpace($RelativePath)) {
        throw "Database path must be a non-empty repository-relative path"
    }
    $native = $RelativePath.Replace("/", "\")
    if ($native.Replace([string][char]92, "/") -cne "runtime_data/market_capture/market_raw.sqlite3") {
        throw "Database path must match the approved canonical relative path"
    }
    if ([IO.Path]::IsPathRooted($native)) {
        throw "Database path must not be rooted"
    }
    $segments = $native.Split([char[]]@("\"), [StringSplitOptions]::None)
    if ($segments.Count -eq 0 -or @($segments | Where-Object { $_ -in @("", ".", "..") }).Count -gt 0) {
        throw "Database path must be canonical and must not traverse"
    }
    $root = [IO.Path]::GetFullPath($RepoRoot).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $candidate = [IO.Path]::GetFullPath((Join-Path $root $native))
    $prefix = $root + [IO.Path]::DirectorySeparatorChar
    if (-not $candidate.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Database path is outside repository root"
    }
    return $candidate
}

function Resolve-GatewayOperationalDbPath {
    param(
        [Parameter(Mandatory=$true)][string]$OperationalDataRoot,
        [Parameter(Mandatory=$true)][AllowEmptyString()][string]$RelativePath
    )
    if ([string]::IsNullOrWhiteSpace($OperationalDataRoot)) {
        throw "consumer.market_capture.operational_data_root is required when enabled"
    }
    $root = [IO.Path]::GetFullPath($OperationalDataRoot)
    if (-not (Test-Path -LiteralPath $root -PathType Container)) {
        throw "Operational data root must be an existing Gateway checkout directory"
    }
    $approvedRoot = [IO.Path]::GetFullPath("D:\\chatgpr\\AI-Kiwoom-Gateway")
    $rootForCompare = $root.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    $approvedForCompare = $approvedRoot.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    if (-not [String]::Equals($rootForCompare, $approvedForCompare, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Operational data root must match the approved canonical Gateway checkout"
    }
    if (-not (Test-Path -LiteralPath (Join-Path $root ".git"))) {
        throw "Operational data root must be a Gateway Git checkout"
    }
    foreach ($marker in @(
        "10_Ops\config\ops_config_v0.1.json",
        "03_Config\gateway_config.example.json"
    )) {
        if (-not (Test-Path -LiteralPath (Join-Path $root $marker) -PathType Leaf)) {
            throw "Operational data root is missing Gateway marker: $marker"
        }
    }
    return Resolve-RepoRelativeDbPath $root $RelativePath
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
