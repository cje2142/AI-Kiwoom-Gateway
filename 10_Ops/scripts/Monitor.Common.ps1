. (Join-Path $PSScriptRoot "Ops.Common.ps1")

function Initialize-MonitorRuntime {
    param($RepoRoot, $Config)
    $opsRoot = Join-Path $RepoRoot ([string]$Config.runtime.ops_root)
    $metrics = Join-Path $opsRoot "metrics"
    $state = Join-Path $opsRoot "state"
    $reports = Join-Path $opsRoot "reports"
    foreach ($path in @($metrics, $state, $reports)) {
        if (-not (Test-Path $path)) {
            New-Item -ItemType Directory -Path $path -Force | Out-Null
        }
    }
    return [pscustomobject]@{
        Metrics = $metrics
        State = $state
        Reports = $reports
        StateFile = (Join-Path $state "monitor_state.json")
    }
}

function Get-ProcessMetric {
    param($PidValue)
    if ($null -eq $PidValue) { return $null }
    $p = Get-Process -Id ([int]$PidValue) -ErrorAction SilentlyContinue
    if ($null -eq $p) { return $null }
    return [ordered]@{
        pid = [int]$p.Id
        cpu_total_sec = [double]$p.CPU
        working_set_bytes = [long]$p.WorkingSet64
        private_memory_bytes = [long]$p.PrivateMemorySize64
        handle_count = [int]$p.HandleCount
    }
}

function Get-RuntimeDataMetric {
    param([string]$DataRoot, [string]$OpsRoot)
    $files = @()
    if (Test-Path $DataRoot) {
        $files = @(Get-ChildItem $DataRoot -File -Recurse -ErrorAction SilentlyContinue)
    }
    $sqlite = @($files | Where-Object { $_.Extension -eq ".sqlite3" })
    $ndjson = @($files | Where-Object { $_.Extension -eq ".ndjson" })
    $opsFiles = @($files | Where-Object { $_.FullName.StartsWith($OpsRoot, [StringComparison]::OrdinalIgnoreCase) })
    return [ordered]@{
        file_count = $files.Count
        total_bytes = [long](($files | Measure-Object Length -Sum).Sum)
        sqlite_file_count = $sqlite.Count
        sqlite_bytes = [long](($sqlite | Measure-Object Length -Sum).Sum)
        ndjson_file_count = $ndjson.Count
        ndjson_bytes = [long](($ndjson | Measure-Object Length -Sum).Sum)
        ops_file_count = $opsFiles.Count
        ops_bytes = [long](($opsFiles | Measure-Object Length -Sum).Sum)
    }
}

function Get-DiskMetric {
    param([string]$RepoRoot)
    $driveName = [IO.Path]::GetPathRoot($RepoRoot).Substring(0,1)
    $drive = Get-PSDrive -Name $driveName -ErrorAction SilentlyContinue
    if ($null -eq $drive) { return $null }
    return [ordered]@{
        drive = $driveName
        used_bytes = [long]$drive.Used
        free_bytes = [long]$drive.Free
    }
}

function Read-MonitorState {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return $null }
    try { return Get-Content -Raw $Path | ConvertFrom-Json } catch { return $null }
}

function Save-MonitorState {
    param([string]$Path, $State)
    $State | ConvertTo-Json -Depth 12 | Set-Content -Path $Path -Encoding UTF8
}

function Append-MonitorMetric {
    param([string]$MetricsDir, $Sample)
    $path = Join-Path $MetricsDir ("metrics_" + (Get-Date -Format "yyyyMMdd") + ".ndjson")
    $line = $Sample | ConvertTo-Json -Depth 12 -Compress
    Add-Content -Path $path -Value $line -Encoding UTF8
    return $path
}

function Get-RealtimeAgeSeconds {
    param($LastRealtimeAt)
    if ($null -eq $LastRealtimeAt -or [string]::IsNullOrWhiteSpace([string]$LastRealtimeAt)) {
        return $null
    }
    try {
        $last = [DateTimeOffset]::Parse([string]$LastRealtimeAt)
        return [math]::Max(0, [math]::Round(([DateTimeOffset]::UtcNow - $last.ToUniversalTime()).TotalSeconds, 3))
    } catch {
        return $null
    }
}

function Get-CpuPercent {
    param($Current, $Previous, [double]$ElapsedSec)
    if ($null -eq $Current -or $null -eq $Previous -or $ElapsedSec -le 0) { return $null }
    if ([int]$Current.pid -ne [int]$Previous.pid) { return $null }
    $delta = [double]$Current.cpu_total_sec - [double]$Previous.cpu_total_sec
    if ($delta -lt 0) { return $null }
    $pct = ($delta / $ElapsedSec) * 100.0 / [Environment]::ProcessorCount
    return [math]::Round($pct, 3)
}

function New-EmptyCounters {
    return [ordered]@{
        samples = 0
        process_down_events = 0
        endpoint_failure_events = 0
        openapi_disconnect_events = 0
        openapi_reconnect_events = 0
        safety_block_events = 0
    }
}
