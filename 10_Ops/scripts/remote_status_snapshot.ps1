param(
    [switch]$Json,
    [switch]$NoPersist
)

. (Join-Path $PSScriptRoot "Monitor.Common.ps1")

$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$opsPaths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config
$monitorPaths = Initialize-MonitorRuntime $repo $config

$monitorText = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "monitor_gateway.ps1") -Json -NoPersist
if ($LASTEXITCODE -ne 0) {
    throw "monitor_gateway remote snapshot collection failed"
}
$monitor = ($monitorText | Out-String) | ConvertFrom-Json

$runtime = $monitor.runtime_instrumentation
$runtimeAvailable = ($null -ne $runtime -and $runtime.available -eq $true)

$restFailures = $null
$sqliteFailures = $null
$storageFailures = $null
$metricsPersistenceFailures = $null
if ($runtimeAvailable) {
    $restFailures = [long]$runtime.rest.failure_count
    $sqliteFailures = [long]$runtime.sqlite.write_failure_count
    $storageFailures = [long]$runtime.storage_pipeline.failure_count
    $metricsPersistenceFailures = [long]$runtime.metrics_persistence.snapshot_failure_count
}

$snapshot = [ordered]@{
    schema_version = "0.1"
    generated_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    remote_safe = $true
    transport_configured = $false
    external_listener_enabled = $false
    overall = [string]$monitor.overall
    reason_codes = @($monitor.status_reason_codes)
    mode = "READ_ONLY"
    gateway = [ordered]@{
        adapter_process_state = [string]$monitor.adapter.process_state
        adapter_health_reachable = [bool]$monitor.adapter.health_reachable
        openapi_connected = [bool]$monitor.adapter.connected
        server_type = [string]$monitor.adapter.server_type
        front_future_code = [string]$monitor.adapter.front_future_code
        front_future_name = [string]$monitor.adapter.front_future_name
        realtime_registered = [bool]$monitor.adapter.realtime_registered
        consumer_process_state = [string]$monitor.consumer.process_state
        consumer_health_reachable = [bool]$monitor.consumer.health_reachable
        consumer_health_status = [string]$monitor.consumer.health_status
    }
    realtime = [ordered]@{
        last_realtime_at = $monitor.adapter.last_realtime_at
        age_sec = $monitor.adapter.realtime_age_sec
        age_state = [string]$monitor.signals.realtime_age_state
        adapter_sequence = $monitor.adapter.adapter_sequence
    }
    signals = [ordered]@{
        process_down = [bool]$monitor.signals.process_down_detected
        endpoint_failure = [bool]$monitor.signals.endpoint_failure_detected
        openapi_disconnect = [bool]$monitor.signals.openapi_disconnect_detected
        safety_block = [bool]$monitor.signals.safety_block_detected
    }
    resources = [ordered]@{
        runtime_data_bytes = [long]$monitor.runtime_data.total_bytes
        runtime_data_file_count = [int]$monitor.runtime_data.file_count
        disk_free_bytes = $(if ($null -eq $monitor.disk) { $null } else { [long]$monitor.disk.free_bytes })
    }
    runtime_health = [ordered]@{
        instrumentation_available = $runtimeAvailable
        rest_failure_count = $restFailures
        sqlite_write_failure_count = $sqliteFailures
        storage_pipeline_failure_count = $storageFailures
        metrics_persistence_failure_count = $metricsPersistenceFailures
    }
    policy = [ordered]@{
        auto_start_enabled = [bool]$config.auto_start
        manual_openapi_login = ([string]$config.openapi_login -eq "MANUAL_INTERACTIVE")
        execution_enabled = [bool]$config.safety.execution_enabled
        orders_authorized = [bool]$config.safety.orders_authorized
        auto_recovery_enabled = [bool]$config.monitor.auto_recovery_enabled
        retention_days = [int]$config.runtime.retention_days
        retention_apply_enabled = [bool]$config.runtime.retention_apply_enabled
    }
    privacy = [ordered]@{
        secret_values_included = $false
        credential_presence_included = $false
        account_identifiers_included = $false
        process_ids_included = $false
        local_paths_included = $false
        machine_identifier_included = $false
        raw_market_payload_included = $false
    }
}

$outputPath = $null
if (-not $NoPersist) {
    $outputPath = Join-Path $monitorPaths.State "remote_status_snapshot.json"
    $snapshot | ConvertTo-Json -Depth 10 | Set-Content $outputPath -Encoding UTF8
    Write-OpsLog $opsPaths ("REMOTE_STATUS_SNAPSHOT overall=" + $snapshot.overall +
        " connected=" + $snapshot.gateway.openapi_connected +
        " realtime_registered=" + $snapshot.gateway.realtime_registered)
}

if ($Json) {
    $snapshot | ConvertTo-Json -Depth 10
    exit 0
}

Write-Host "AI-Kiwoom-Gateway Remote-safe Status Snapshot"
Write-Host ("Overall            : " + $snapshot.overall)
Write-Host ("OpenAPI connected  : " + $snapshot.gateway.openapi_connected)
Write-Host ("Realtime registered: " + $snapshot.gateway.realtime_registered)
Write-Host ("Realtime age state : " + $snapshot.realtime.age_state)
Write-Host ("Adapter sequence   : " + $(if ($null -eq $snapshot.realtime.adapter_sequence) { "(none)" } else { $snapshot.realtime.adapter_sequence }))
Write-Host ("Disk free bytes    : " + $(if ($null -eq $snapshot.resources.disk_free_bytes) { "(unknown)" } else { $snapshot.resources.disk_free_bytes }))
Write-Host ("Remote transport   : NOT CONFIGURED")
if ($null -ne $outputPath) { Write-Host ("Snapshot file      : protected Ops state") }
exit 0
