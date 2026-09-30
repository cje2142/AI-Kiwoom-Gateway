param(
    [int]$ObservationSeconds = 60,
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

$runId = (Get-Date -Format "yyyyMMdd_HHmmss") + "_live_callback"
$runRoot = Join-Path $paths.Root "callback_validations"
$runDir = Join-Path $runRoot $runId
New-Item -ItemType Directory -Force -Path $runDir | Out-Null
$summaryPath = Join-Path $runDir "summary.json"

$gate = Get-ShadowStatus
$status = $gate.Status
$ready = (
    $gate.ExitCode -eq 0 -and
    [string]$status.overall -eq "READY" -and
    [bool]$status.adapter.connected -and    [string]$status.adapter.server_type -eq "PRODUCTION" -and
    [bool]$status.adapter.realtime_registered -and
    [bool]$status.safety.read_only -and
    $status.safety.execution_enabled -eq $false -and
    $status.safety.orders_authorized -eq $false
)

if (-not $ready) {
    $result = [ordered]@{
        schema_version = "0.1"
        run_id = $runId
        verdict = "REVIEW_REQUIRED"
        reason = "GATEWAY_NOT_READY_FOR_LIVE_CALLBACK_VALIDATION"
        market_activity_inferred = $false
        execution_used = $false
        raw_payload_persisted = $false
        gateway_overall = [string]$status.overall
        status_exit_code = [int]$gate.ExitCode
    }
    $result | ConvertTo-Json -Depth 8 | Set-Content $summaryPath -Encoding UTF8
    if ($Json) { $result | ConvertTo-Json -Depth 8 }
    else {
        Write-Host "Live callback validation: REVIEW_REQUIRED"
        Write-Host ("Reason: " + $result.reason)
    }
    exit 1
}

$cursor = Get-RealtimeCursor $config
if (-not $cursor.available) {    throw "Realtime cursor endpoint unavailable: $($cursor.error)"
}

$baselineSequence = [long]$cursor.latest_sequence
$currentSequence = $baselineSequence
$tradeCount = 0L
$orderbookCount = 0L
$otherCount = 0L
$overflow = $false
$truncated = $false
$pollCount = 0
$startedAt = [DateTimeOffset]::UtcNow
$deadline = $startedAt.AddSeconds($ObservationSeconds)

while ([DateTimeOffset]::UtcNow -lt $deadline) {
    $delta = Get-RealtimeEventDelta -Config $config -AfterSequence $currentSequence -MaxPages 10
    $pollCount++

    if (-not $delta.available) {
        $truncated = $true
        break
    }

    $tradeCount += [long]$delta.trade_count
    $orderbookCount += [long]$delta.orderbook_count
    $otherCount += [long]$delta.other_count
    if ($delta.overflow_detected) { $overflow = $true }
    if ($delta.truncated) { $truncated = $true }
    if ([long]$delta.next_sequence -gt $currentSequence) {
        $currentSequence = [long]$delta.next_sequence
    }
    if ($tradeCount -gt 0 -and $orderbookCount -gt 0 -and
        $currentSequence -gt $baselineSequence -and
        -not $overflow -and -not $truncated) {
        break
    }
    Start-Sleep -Seconds $PollSeconds
}

$sequenceAdvanced = $currentSequence -gt $baselineSequence
$callbackPass = (
    $sequenceAdvanced -and
    $tradeCount -gt 0 -and
    $orderbookCount -gt 0 -and
    -not $overflow -and
    -not $truncated
)

$reason = "PASS"
if (-not $callbackPass) {
    if ($overflow) {
        $reason = "EVENT_BUFFER_OVERFLOW"
    } elseif ($truncated) {
        $reason = "EVENT_COLLECTION_INCOMPLETE"
    } elseif (-not $sequenceAdvanced -and $tradeCount -eq 0 -and $orderbookCount -eq 0) {
        $reason = "NO_CALLBACK_OBSERVED"
    } elseif ($tradeCount -eq 0 -or $orderbookCount -eq 0) {
        $reason = "PARTIAL_CALLBACK_TYPES"
    } else {
        $reason = "CALLBACK_EVIDENCE_INCOMPLETE"
    }
}
$stoppedAt = [DateTimeOffset]::UtcNow
$result = [ordered]@{
    schema_version = "0.1"
    run_id = $runId
    started_at_utc = $startedAt.ToString("o")
    stopped_at_utc = $stoppedAt.ToString("o")
    observation_seconds_requested = $ObservationSeconds
    poll_seconds = $PollSeconds
    poll_count = $pollCount
    gateway = [ordered]@{
        overall = [string]$status.overall
        server_type = [string]$status.adapter.server_type
        front_future_code = [string]$status.adapter.front_future_code
        front_future_name = [string]$status.adapter.front_future_name
        realtime_registered = [bool]$status.adapter.realtime_registered
    }
    baseline_sequence = $baselineSequence
    final_sequence = $currentSequence
    sequence_advanced = $sequenceAdvanced
    event_counts = [ordered]@{
        trade = $tradeCount
        orderbook = $orderbookCount
        other = $otherCount
    }
    overflow_detected = $overflow
    truncated = $truncated
    market_activity_inferred = $false
    no_callback_means_system_failure = $false
    execution_used = $false
    raw_payload_persisted = $false
    verdict = $(if ($callbackPass) { "PASS" } else { "REVIEW_REQUIRED" })
    reason = $reason
}
$result | ConvertTo-Json -Depth 10 | Set-Content $summaryPath -Encoding UTF8
Write-OpsLog $paths ("LIVE_CALLBACK_VALIDATION run_id=" + $runId +
    " verdict=" + $result.verdict +
    " reason=" + $reason +
    " baseline_sequence=" + $baselineSequence +
    " final_sequence=" + $currentSequence +
    " trade=" + $tradeCount +
    " orderbook=" + $orderbookCount)

if ($Json) {
    $result | ConvertTo-Json -Depth 10
} else {
    Write-Host "AI-Kiwoom-Gateway Live Callback Validation"
    Write-Host ("Verdict          : " + $result.verdict)
    Write-Host ("Reason           : " + $reason)
    Write-Host ("Sequence         : " + $baselineSequence + " -> " + $currentSequence)
    Write-Host ("Trade callbacks  : " + $tradeCount)
    Write-Host ("Orderbook callbacks: " + $orderbookCount)
    Write-Host ("Overflow         : " + $overflow)
    Write-Host ("Truncated        : " + $truncated)
    Write-Host ("Summary          : " + $summaryPath)
}

if ($callbackPass) { exit 0 }
exit 1
