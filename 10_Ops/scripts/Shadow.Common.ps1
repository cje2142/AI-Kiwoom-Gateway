. (Join-Path $PSScriptRoot "Monitor.Common.ps1")

function Initialize-ShadowRuntime {
    param($RepoRoot, $Config)
    $opsRoot = Join-Path $RepoRoot ([string]$Config.runtime.ops_root)
    $root = Join-Path $opsRoot "shadow_runs"
    if (-not (Test-Path $root)) {
        New-Item -ItemType Directory -Path $root -Force | Out-Null
    }
    return $root
}

function New-ShadowRunId {
    $stamp = [DateTimeOffset]::Now.ToString("yyyyMMdd_HHmmss")
    $suffix = [Guid]::NewGuid().ToString("N").Substring(0, 8)
    return ($stamp + "_" + $suffix)
}

function New-ShadowRunPaths {
    param([string]$Root, [string]$RunId)
    $runDir = Join-Path $Root $RunId
    if (Test-Path $runDir) { throw "Shadow run directory already exists: $runDir" }
    New-Item -ItemType Directory -Path $runDir -Force | Out-Null
    return [pscustomobject]@{
        RunDir = $runDir
        Manifest = (Join-Path $runDir "manifest.json")
        Samples = (Join-Path $runDir "samples.ndjson")
        Summary = (Join-Path $runDir "summary.json")
        Complete = (Join-Path $runDir "complete.marker")
    }
}
function Write-ShadowJson {
    param([string]$Path, $Value)
    $Value | ConvertTo-Json -Depth 16 | Set-Content -Path $Path -Encoding UTF8
}

function Append-ShadowSample {
    param([string]$Path, $Value)
    $line = $Value | ConvertTo-Json -Depth 16 -Compress
    Add-Content -Path $Path -Value $line -Encoding UTF8
}

function Get-ShadowStatus {
    $script = Join-Path $PSScriptRoot "status_gateway.ps1"
    $text = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -Json
    $exitCode = $LASTEXITCODE
    if ([string]::IsNullOrWhiteSpace(($text | Out-String))) {
        throw "status_gateway returned no JSON"
    }
    $status = ($text | Out-String) | ConvertFrom-Json
    return [pscustomobject]@{ Status=$status; ExitCode=$exitCode }
}

function Get-ShadowMonitorSample {
    $script = Join-Path $PSScriptRoot "monitor_gateway.ps1"
    $text = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $script -Json -NoPersist
    if ($LASTEXITCODE -ne 0) { throw "monitor_gateway JSON collection failed" }
    return (($text | Out-String) | ConvertFrom-Json)
}
function Get-RealtimeCursor {
    param($Config)
    $base = "http://$($Config.adapter.bind_host):$($Config.adapter.port)"
    $result = Invoke-LocalJson ($base + "/futures/realtime/events?after_sequence=0&limit=1")
    if (-not $result.Ok) {
        return [ordered]@{
            available = $false
            latest_sequence = 0L
            error = $result.Error
        }
    }
    $latest = 0L
    if ($null -ne $result.Body.latest_sequence) {
        $latest = [long]$result.Body.latest_sequence
    }
    return [ordered]@{
        available = $true
        latest_sequence = $latest
        error = $null
    }
}

function Get-RealtimeEventDelta {
    param($Config, [long]$AfterSequence, [int]$MaxPages = 10)

    $base = "http://$($Config.adapter.bind_host):$($Config.adapter.port)"
    $cursor = $AfterSequence
    $eventCount = 0L
    $tradeCount = 0L
    $orderbookCount = 0L
    $otherCount = 0L
    $overflow = $false
    $pages = 0
    $available = $true
    $error = $null
    $targetLatest = $cursor

    while ($pages -lt $MaxPages) {
        $url = $base + "/futures/realtime/events?after_sequence=" + $cursor + "&limit=1000"
        $result = Invoke-LocalJson $url
        if (-not $result.Ok) {
            $available = $false
            $error = $result.Error
            break
        }
        $pages++
        $body = $result.Body
        if ($null -ne $body.latest_sequence) { $targetLatest = [long]$body.latest_sequence }
        if ($body.overflow_detected -eq $true) { $overflow = $true }
        $events = @($body.events)
        $eventCount += $events.Count

        foreach ($event in $events) {
            $eventType = [string]$event.EventType
            if ($eventType -eq "FUTURES_TRADE_RAW") {
                $tradeCount++
            } elseif ($eventType -eq "FUTURES_ORDERBOOK_RAW") {
                $orderbookCount++
            } else {
                $otherCount++
            }
        }
        if ($events.Count -gt 0) {
            $nextCursor = [long](($events | Measure-Object AdapterSequence -Maximum).Maximum)
            if ($nextCursor -le $cursor) { break }
            $cursor = $nextCursor
        }

        if ($events.Count -eq 0 -or $cursor -ge $targetLatest -or $events.Count -lt 1000) {
            break
        }
    }

    $truncated = $available -and $cursor -lt $targetLatest -and $pages -ge $MaxPages
    return [ordered]@{
        available = $available
        after_sequence = $AfterSequence
        next_sequence = $cursor
        latest_sequence = $targetLatest
        event_count = $eventCount
        trade_count = $tradeCount
        orderbook_count = $orderbookCount
        other_count = $otherCount
        overflow_detected = $overflow
        truncated = $truncated
        pages = $pages
        error = $error
    }
}

function Get-ConsumerQualityProbe {
    param($Config, [string]$Symbol)
    if ([string]::IsNullOrWhiteSpace($Symbol)) {
        return [ordered]@{ available=$false; reason="NO_FRONT_FUTURE"; events=@() }
    }
    $encoded = [Uri]::EscapeDataString($Symbol)
    $url = "http://$($Config.consumer.bind_host):$($Config.consumer.port)/v1/quality/futures/$encoded"
    $result = Invoke-LocalJson $url
    if (-not $result.Ok) {
        return [ordered]@{
            available = $false
            reason = "QUALITY_ENDPOINT_UNAVAILABLE"
            error = $result.Error
            events = @()
        }
    }

    $rows = @($result.Body.events)
    $verified = 0L
    $partial = 0L
    $stale = 0L
    $missing = 0L
    $invalid = 0L
    $block = 0L
    foreach ($row in $rows) {
        switch ([string]$row.data_quality) {
            "VERIFIED" { $verified++ }
            "PARTIAL" { $partial++ }
            "STALE" { $stale++ }
            "MISSING" { $missing++ }
            "INVALID" { $invalid++ }
        }
        if ([string]$row.gate_action -eq "BLOCK") { $block++ }
    }
    return [ordered]@{
        available = $true
        reason = $null
        event_rows = $rows.Count
        verified = $verified
        partial = $partial
        stale = $stale
        missing = $missing
        invalid = $invalid
        block = $block
    }
}

function Get-ShadowCpuPercent {
    param($Current, $Previous, [double]$ElapsedSec)
    return Get-CpuPercent $Current $Previous $ElapsedSec
}

function Get-ShadowCounter {
    param($Sample, [string]$Section, [string]$Field)
    if ($null -eq $Sample.runtime_instrumentation) { return 0L }
    if ($Sample.runtime_instrumentation.available -ne $true) { return 0L }
    $sectionValue = $Sample.runtime_instrumentation.$Section
    if ($null -eq $sectionValue) { return 0L }
    $property = $sectionValue.PSObject.Properties[$Field]
    if ($null -eq $property -or $null -eq $property.Value) { return 0L }
    return [long]$property.Value
}
