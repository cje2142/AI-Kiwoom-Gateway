param(
    [int]$ObservationSeconds = 300,
    [int]$PollSeconds = 2,
    [switch]$Json
)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
. (Join-Path $PSScriptRoot "Shadow.Common.ps1")

$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

if ($ObservationSeconds -lt 1) { throw "ObservationSeconds must be >= 1" }
if ($PollSeconds -lt 1) { throw "PollSeconds must be >= 1" }
if ($config.monitor.auto_recovery_enabled -ne $false) {
    throw "OpenAPI continuity observer requires automatic recovery disabled"
}

$runId = (Get-Date -Format "yyyyMMdd_HHmmss") + "_openapi_continuity"
$runRoot = Join-Path $paths.Root "openapi_continuity_runs"
$runDir = Join-Path $runRoot $runId
New-Item -ItemType Directory -Force -Path $runDir | Out-Null
$summaryPath = Join-Path $runDir "summary.json"

$initial = Get-ShadowStatus
$initialStatus = $initial.Status
$gateReady = (
    $initial.ExitCode -eq 0 -and
    [string]$initialStatus.overall -eq "READY" -and
    [string]$initialStatus.adapter.process_state -eq "RUNNING" -and
    [bool]$initialStatus.adapter.connected -and
    [string]$initialStatus.adapter.server_type -eq "PRODUCTION" -and
    [bool]$initialStatus.safety.read_only -and
    $initialStatus.safety.execution_enabled -eq $false -and
    $initialStatus.safety.orders_authorized -eq $false
)
if (-not $gateReady) {
    $result = [ordered]@{
        schema_version = "0.1"
        run_id = $runId
        verdict = "REVIEW_REQUIRED"
        reason = "GATEWAY_NOT_READY_FOR_OPENAPI_CONTINUITY_OBSERVATION"
        observation_only = $true
        automatic_recovery_used = $false
        network_manipulation_performed = $false
        execution_used = $false
        gateway_overall = [string]$initialStatus.overall
        status_exit_code = [int]$initial.ExitCode
    }
    $result | ConvertTo-Json -Depth 8 | Set-Content $summaryPath -Encoding UTF8
    if ($Json) { $result | ConvertTo-Json -Depth 8 }
    else {
        Write-Host "OpenAPI continuity observation: REVIEW_REQUIRED"
        Write-Host ("Reason: " + $result.reason)
    }
    exit 1
}

$startedAt = [DateTimeOffset]::UtcNow
$deadline = $startedAt.AddSeconds($ObservationSeconds)
$previousConnected = $true
$disconnectObserved = $false
$reconnectObserved = $false
$processFailureObserved = $false
$endpointFailureObserved = $false
$safetyBlockObserved = $false
$sampleCount = 0
$transitions = [System.Collections.Generic.List[object]]::new()
while ([DateTimeOffset]::UtcNow -lt $deadline) {
    $monitor = Get-ShadowMonitorSample
    $sampleCount++

    if ([bool]$monitor.signals.process_down_detected) {
        $processFailureObserved = $true
    }
    if ([bool]$monitor.signals.endpoint_failure_detected) {
        $endpointFailureObserved = $true
    }
    if ([bool]$monitor.signals.safety_block_detected) {
        $safetyBlockObserved = $true
    }

    $connected = [bool]$monitor.adapter.connected
    if ($previousConnected -and -not $connected) {
        $disconnectObserved = $true
        $transitions.Add([pscustomobject]@{
            at_utc = [string]$monitor.sampled_at_utc
            transition = "CONNECTED_TO_DISCONNECTED"
        })
    } elseif (-not $previousConnected -and $connected) {
        $reconnectObserved = $true
        $transitions.Add([pscustomobject]@{
            at_utc = [string]$monitor.sampled_at_utc
            transition = "DISCONNECTED_TO_CONNECTED"
        })
    }
    $previousConnected = $connected

    if ($disconnectObserved -and $reconnectObserved) { break }
    Start-Sleep -Seconds $PollSeconds
}
$completedAt = [DateTimeOffset]::UtcNow
$final = Get-ShadowStatus
$finalStatus = $final.Status

$verdict = "REVIEW_REQUIRED"
$reason = "NO_DISCONNECT_EVENT_OBSERVED"

if ($processFailureObserved -or $endpointFailureObserved) {
    $reason = "LOCAL_COMPONENT_FAILURE_CONTAMINATED_OBSERVATION"
} elseif ($safetyBlockObserved) {
    $reason = "SAFETY_BLOCK_OBSERVED"
} elseif ($disconnectObserved -and -not $reconnectObserved) {
    $reason = "DISCONNECT_OBSERVED_RECONNECT_NOT_OBSERVED"
} elseif ($disconnectObserved -and $reconnectObserved -and
    [string]$finalStatus.adapter.process_state -eq "RUNNING" -and
    [bool]$finalStatus.adapter.connected -and
    [string]$finalStatus.adapter.server_type -eq "PRODUCTION") {
    $verdict = "PASS"
    $reason = "DISCONNECT_RECONNECT_OBSERVED"
}

$result = [ordered]@{
    schema_version = "0.1"
    run_id = $runId
    started_at_utc = $startedAt.ToString("o")
    completed_at_utc = $completedAt.ToString("o")
    observation_seconds_requested = $ObservationSeconds
    poll_seconds = $PollSeconds
    sample_count = $sampleCount
    initial = [ordered]@{
        overall = [string]$initialStatus.overall
        connected = [bool]$initialStatus.adapter.connected
        server_type = [string]$initialStatus.adapter.server_type
        adapter_process = [string]$initialStatus.adapter.process_state
    }
    final = [ordered]@{
        overall = [string]$finalStatus.overall
        connected = [bool]$finalStatus.adapter.connected
        server_type = [string]$finalStatus.adapter.server_type
        adapter_process = [string]$finalStatus.adapter.process_state
    }
    disconnect_observed = $disconnectObserved
    reconnect_observed = $reconnectObserved
    process_failure_observed = $processFailureObserved
    endpoint_failure_observed = $endpointFailureObserved
    safety_block_observed = $safetyBlockObserved
    transitions = @($transitions)
    observation_only = $true
    automatic_recovery_used = $false
    network_manipulation_performed = $false
    execution_used = $false
    verdict = $verdict
    reason = $reason
}

$result | ConvertTo-Json -Depth 10 | Set-Content $summaryPath -Encoding UTF8
Write-OpsLog $paths ("OPENAPI_CONTINUITY run_id=" + $runId +
    " verdict=" + $verdict +
    " reason=" + $reason +
    " disconnect=" + $disconnectObserved +
    " reconnect=" + $reconnectObserved +
    " local_failure=" + ($processFailureObserved -or $endpointFailureObserved))

if ($Json) {
    $result | ConvertTo-Json -Depth 10
} else {
    Write-Host "AI-Kiwoom-Gateway OpenAPI Continuity Observer"
    Write-Host ("Verdict           : " + $verdict)
    Write-Host ("Reason            : " + $reason)
    Write-Host ("Disconnect        : " + $disconnectObserved)
    Write-Host ("Reconnect         : " + $reconnectObserved)
    Write-Host ("Process failure   : " + $processFailureObserved)
    Write-Host ("Endpoint failure  : " + $endpointFailureObserved)
    Write-Host ("Summary           : " + $summaryPath)
}

if ($verdict -eq "PASS") { exit 0 }
exit 1
