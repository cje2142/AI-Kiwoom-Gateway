param(
    [int]$IntervalSec = 0,
    [int]$MaxSamples = 0
)

. (Join-Path $PSScriptRoot "Monitor.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
Assert-OpsSafety $repo $config
if ($config.monitor.auto_recovery_enabled -ne $false) {
    throw "Batch 2 watchdog must remain observation-only"
}
if ($IntervalSec -le 0) { $IntervalSec = [int]$config.monitor.sample_interval_sec }
if ($IntervalSec -lt 1) { throw "IntervalSec must be >= 1" }
if ($MaxSamples -lt 0) { throw "MaxSamples must be >= 0" }

Write-Host "AI-Kiwoom-Gateway Watchdog v0.1"
Write-Host ("Interval: " + $IntervalSec + " sec")
Write-Host "Auto recovery: DISABLED"
Write-Host "Ctrl+C to stop."
$count = 0

while ($true) {
    $jsonText = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "monitor_gateway.ps1") -Json
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "monitor_gateway failed"
    } else {
        try {
            $sample = ($jsonText | Out-String) | ConvertFrom-Json
            $count++
            $stamp = [DateTimeOffset]::Parse([string]$sample.sampled_at_utc).ToLocalTime()
            $reasonText = if (@($sample.status_reason_codes).Count -eq 0) { "-" } else { ($sample.status_reason_codes -join ",") }
            $line = "{0} overall={1} reasons={2} down={3} endpoint={4} disconnect={5} rt_age={6}" -f $stamp.ToString("HH:mm:ss"), $sample.overall, $reasonText, $sample.signals.process_down_detected, $sample.signals.endpoint_failure_detected, $sample.signals.openapi_disconnect_detected, $sample.adapter.realtime_age_sec
            Write-Host $line
        } catch {
            Write-Warning "monitor JSON parse failed"
        }
    }

    if ($MaxSamples -gt 0 -and $count -ge $MaxSamples) { break }
    Start-Sleep -Seconds $IntervalSec
}
