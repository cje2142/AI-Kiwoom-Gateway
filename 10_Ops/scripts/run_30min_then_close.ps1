param(
    [int]$FirstDurationSeconds = 1800,
    [int]$RestIntervalSec = 600,
    [string]$CloseTime = "15:45"
)

. (Join-Path $PSScriptRoot "Shadow.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$opsPaths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

$gate = Get-ShadowStatus
$status = $gate.Status
if ($status.overall -ne "READY" -or $status.adapter.connected -ne $true -or $status.adapter.server_type -ne "PRODUCTION" -or $status.adapter.realtime_registered -ne $true) { throw "Session chain requires READY + PRODUCTION + realtime registration" }
if ($status.safety.execution_enabled -ne $false -or $status.safety.orders_authorized -ne $false -or $status.safety.runtime_execution_safe -ne $true) { throw "Execution safety gate failed" }

function Convert-SecureToPlain {
    param([Security.SecureString]$Value)
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($Value)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}

function New-ChainRunId {
    param([string]$Suffix)
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $short = [Guid]::NewGuid().ToString("N").Substring(0,8)
    return ($stamp + "_" + $Suffix + "_" + $short)
}
function Invoke-CombinedChild {
    param([string]$RunId,[int]$DurationSeconds,[int]$IntervalSec,[string]$Stdout,[string]$Stderr)
    $script = Join-Path $PSScriptRoot "run_combined_production_shadow.ps1"
    $args = @("-NoProfile","-ExecutionPolicy","Bypass","-File",$script,"-RunId",$RunId,"-DurationSeconds",[string]$DurationSeconds,"-RestIntervalSec",[string]$IntervalSec)
    $proc = Start-Process -FilePath "powershell.exe" -ArgumentList $args -WindowStyle Hidden -RedirectStandardOutput $Stdout -RedirectStandardError $Stderr -PassThru
    $proc.WaitForExit()
    $proc.Refresh()
    $exitCode = $null
    try { $exitCode = [int]$proc.ExitCode } catch { }
    $summaryPath = Join-Path (Join-Path $opsPaths.Root ("combined_runs\" + $RunId)) "summary.json"
    $summary = if (Test-Path $summaryPath) { Get-Content -Raw -Encoding UTF8 $summaryPath | ConvertFrom-Json } else { $null }
    return [pscustomobject]@{ RunId=$RunId; ExitCode=$exitCode; SummaryPath=$summaryPath; Summary=$summary }
}

Write-Host "REST Production read-only credential input for chained validation"
Write-Host "Credentials remain only in this chain process and child-process memory, then are cleared."
$secureKey = Read-Host "KIWOOM APP KEY" -AsSecureString
$secureSecret = Read-Host "KIWOOM APP SECRET" -AsSecureString
$plainKey = Convert-SecureToPlain $secureKey
$plainSecret = Convert-SecureToPlain $secureSecret
if ([string]::IsNullOrWhiteSpace($plainKey) -or [string]::IsNullOrWhiteSpace($plainSecret)) { throw "REST credential input cannot be empty" }
$env:KIWOOM_APP_KEY = $plainKey
$env:KIWOOM_APP_SECRET = $plainSecret
$chainId = New-ChainRunId "chain"
$chainRoot = Join-Path $opsPaths.Root "session_chains"
if (-not (Test-Path $chainRoot)) { New-Item -ItemType Directory -Path $chainRoot -Force | Out-Null }
$chainDir = Join-Path $chainRoot $chainId
New-Item -ItemType Directory -Path $chainDir -Force | Out-Null
$chainSummaryPath = Join-Path $chainDir "summary.json"
$firstRunId = New-ChainRunId "repeat30m"
$longRunId = $null
$first = $null
$long = $null
$chainVerdict = "REVIEW_REQUIRED"
$stopReason = $null
$closeParts = $CloseTime.Split(":")
if ($closeParts.Count -ne 2) { throw "CloseTime must be HH:mm" }

try {
    Write-Host ("Starting repeat 30-minute gate: " + $firstRunId)
    $first = Invoke-CombinedChild -RunId $firstRunId -DurationSeconds $FirstDurationSeconds -IntervalSec $RestIntervalSec -Stdout (Join-Path $chainDir "first_stdout.log") -Stderr (Join-Path $chainDir "first_stderr.log")
    $firstPass = $null -ne $first.Summary -and [string]$first.Summary.verdict -eq "PASS"
    if (-not $firstPass) {
        $stopReason = "FIRST_30MIN_NOT_PASS"
    } else {
        $now = Get-Date
        $targetClose = $now.Date.AddHours([int]$closeParts[0]).AddMinutes([int]$closeParts[1])
        $remaining = [int][math]::Floor(($targetClose - $now).TotalSeconds)
        if ($remaining -lt 60) {
            $stopReason = "INSUFFICIENT_TIME_BEFORE_CLOSE"
        } else {
            $longRunId = New-ChainRunId "to_close"
            Write-Host ("First gate PASS. Starting long run to " + $targetClose.ToString("HH:mm:ss") + ": " + $longRunId)
            $long = Invoke-CombinedChild -RunId $longRunId -DurationSeconds $remaining -IntervalSec $RestIntervalSec -Stdout (Join-Path $chainDir "long_stdout.log") -Stderr (Join-Path $chainDir "long_stderr.log")
            $longPass = $null -ne $long.Summary -and [string]$long.Summary.verdict -eq "PASS"
            if ($longPass) { $chainVerdict = "PASS"; $stopReason = "CLOSE_RUN_COMPLETED" } else { $stopReason = "LONG_RUN_NOT_PASS" }
        }
    }
    $finalStatus = Get-ShadowStatus
    $result = [ordered]@{
        schema_version = "0.1"
        chain_id = $chainId
        first_run_id = $firstRunId
        first_summary = $(if ($null -ne $first) { $first.SummaryPath } else { $null })
        first_verdict = $(if ($null -ne $first -and $null -ne $first.Summary) { [string]$first.Summary.verdict } else { "MISSING" })
        long_run_id = $longRunId
        long_summary = $(if ($null -ne $long) { $long.SummaryPath } else { $null })
        long_verdict = $(if ($null -ne $long -and $null -ne $long.Summary) { [string]$long.Summary.verdict } else { "NOT_RUN" })
        target_close_local = $CloseTime
        execution_enabled = $false
        orders_authorized = $false
        credential_values_logged = $false
        credential_values_persisted = $false
        final_gateway_overall = [string]$finalStatus.Status.overall
        final_gateway_server_type = [string]$finalStatus.Status.adapter.server_type
        final_execution_enabled = [bool]$finalStatus.Status.safety.execution_enabled
        stop_reason = $stopReason
        verdict = $chainVerdict
    }
    $result | ConvertTo-Json -Depth 8 | Set-Content $chainSummaryPath -Encoding UTF8
    Write-Host ("Chain verdict: " + $chainVerdict)
    Write-Host ("Chain summary: " + $chainSummaryPath)
} finally {
    $env:KIWOOM_APP_KEY = $null
    $env:KIWOOM_APP_SECRET = $null
    $plainKey = $null
    $plainSecret = $null
    $secureKey = $null
    $secureSecret = $null
}
