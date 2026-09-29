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

function Get-CoreRuntimeMetrics {
    param([string]$MetricsDir)

    $records = @()
    if (Test-Path $MetricsDir) {
        foreach ($file in Get-ChildItem $MetricsDir -Filter "process_*.json" -File -ErrorAction SilentlyContinue) {
            try {
                $records += (Get-Content -Raw $file.FullName | ConvertFrom-Json)
            } catch { }
        }
    }

    if ($records.Count -eq 0) {
        return [ordered]@{
            available = $false
            process_snapshot_count = 0
            authoritative = $true
            reason = "NO_INSTRUMENTED_RUNTIME_SNAPSHOT"
        }
    }

    $restRequests = 0L
    $restSuccess = 0L
    $restFailure = 0L
    $restRetry = 0L
    $restBackoff = 0L
    $restMaxConsecutive = 0L
    $sqliteAttempts = 0L
    $sqliteSuccess = 0L
    $sqliteFailure = 0L
    $sqliteMaxConsecutive = 0L
    $pipelineAttempts = 0L
    $pipelineSuccess = 0L
    $pipelineFailure = 0L
    $pipelineMaxConsecutive = 0L
    $metricsPersistAttempts = 0L
    $metricsPersistSuccess = 0L
    $metricsPersistFailure = 0L
    $metricsPersistRetry = 0L
    $metricsPersistMaxConsecutive = 0L
    $latest = $null

    foreach ($record in $records) {
        $restRequests += [long]$record.rest.request_count
        $restSuccess += [long]$record.rest.success_count
        $restFailure += [long]$record.rest.failure_count
        $restRetry += [long]$record.rest.retry_count
        $restBackoff += [long]$record.rest.backoff_count
        $restMaxConsecutive = [math]::Max($restMaxConsecutive, [long]$record.rest.consecutive_error_count)

        $sqliteAttempts += [long]$record.sqlite.write_attempt_count
        $sqliteSuccess += [long]$record.sqlite.write_success_count
        $sqliteFailure += [long]$record.sqlite.write_failure_count
        $sqliteMaxConsecutive = [math]::Max($sqliteMaxConsecutive, [long]$record.sqlite.consecutive_write_failure_count)
        $pipelineAttempts += [long]$record.storage_pipeline.write_attempt_count
        $pipelineSuccess += [long]$record.storage_pipeline.success_count
        $pipelineFailure += [long]$record.storage_pipeline.failure_count
        $pipelineMaxConsecutive = [math]::Max($pipelineMaxConsecutive, [long]$record.storage_pipeline.consecutive_failure_count)

        $persistProperty = $record.PSObject.Properties["metrics_persistence"]
        if ($null -ne $persistProperty -and $null -ne $record.metrics_persistence) {
            $metricsPersistAttempts += [long]$record.metrics_persistence.snapshot_attempt_count
            $metricsPersistSuccess += [long]$record.metrics_persistence.snapshot_success_count
            $metricsPersistFailure += [long]$record.metrics_persistence.snapshot_failure_count
            $metricsPersistRetry += [long]$record.metrics_persistence.replace_retry_count
            $metricsPersistMaxConsecutive = [math]::Max(
                $metricsPersistMaxConsecutive,
                [long]$record.metrics_persistence.consecutive_failure_count
            )
        }

        try {
            $candidate = [DateTimeOffset]::Parse([string]$record.updated_at_utc)
            if ($null -eq $latest -or $candidate -gt $latest) { $latest = $candidate }
        } catch { }
    }

    return [ordered]@{
        available = $true
        process_snapshot_count = $records.Count
        authoritative = $true
        aggregation_scope = "ALL_PROCESS_SNAPSHOTS_IN_OPS_DIR"
        last_updated_at_utc = $(if ($null -eq $latest) { $null } else { $latest.ToUniversalTime().ToString("o") })
        rest = [ordered]@{
            request_count = $restRequests
            success_count = $restSuccess
            failure_count = $restFailure
            max_consecutive_error_count = $restMaxConsecutive
            retry_count = $restRetry
            backoff_count = $restBackoff
            retry_policy = "NONE_V0_1"
            error_scope = "HTTP_TRANSPORT_ONLY"
        }
        sqlite = [ordered]@{
            write_attempt_count = $sqliteAttempts
            write_success_count = $sqliteSuccess
            write_failure_count = $sqliteFailure
            max_consecutive_write_failure_count = $sqliteMaxConsecutive
            scope = "SQLITE_STORE_AND_SEQUENCE_WRITES"
        }
        storage_pipeline = [ordered]@{
            write_attempt_count = $pipelineAttempts
            success_count = $pipelineSuccess
            failure_count = $pipelineFailure
            max_consecutive_failure_count = $pipelineMaxConsecutive
            scope = "RAW_CAPTURE_STORAGE_WRITER"
        }
        metrics_persistence = [ordered]@{
            snapshot_attempt_count = $metricsPersistAttempts
            snapshot_success_count = $metricsPersistSuccess
            snapshot_failure_count = $metricsPersistFailure
            replace_retry_count = $metricsPersistRetry
            max_consecutive_failure_count = $metricsPersistMaxConsecutive
            scope = "OPS_RUNTIME_SNAPSHOT_ONLY"
        }
    }
}
