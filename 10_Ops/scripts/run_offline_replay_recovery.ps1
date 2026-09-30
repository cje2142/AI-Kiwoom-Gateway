param(
    [string]$RunId = "",
    [switch]$Json
)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

if ([string]::IsNullOrWhiteSpace($RunId)) {
    $RunId = (Get-Date -Format "yyyyMMdd_HHmmss") + "_offline_replay"
}

$runRoot = Join-Path $paths.Root "offline_replay_runs"
$runDir = Join-Path $runRoot $RunId
if (Test-Path $runDir) { throw "Offline replay run already exists: $runDir" }
New-Item -ItemType Directory -Path $runDir -Force | Out-Null

function To-RelativePath {
    param([string]$FullPath)
    return $FullPath.Substring($repo.Length).TrimStart("\")
}

function Invoke-ReplayJson {
    param(
        [string]$Tool,
        [string[]]$Arguments,
        [string]$OutputPath
    )
    $allArgs = @($Tool) + $Arguments
    $output = & python @allArgs 2>&1
    $exitCode = $LASTEXITCODE
    $output | Set-Content -Path $OutputPath -Encoding UTF8
    if ($exitCode -ne 0) {
        throw "Replay tool failed: $Tool exit=$exitCode"
    }
    try {
        return (Get-Content -Raw -Encoding UTF8 $OutputPath | ConvertFrom-Json)
    } catch {
        throw "Replay JSON parse failed: $OutputPath"
    }
}

# Offline replay must not depend on credentials.
$env:KIWOOM_APP_KEY = $null
$env:KIWOOM_APP_SECRET = $null

# Latest successful REST shadow probe pair.
$restRoot = Join-Path $paths.Root "rest_shadow_runs"
$marketManifest = Get-ChildItem -Path $restRoot -File -Recurse -Filter "probe_*_manifest.json" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTimeUtc -Descending |
    Select-Object -First 1
if ($null -eq $marketManifest) { throw "No REST shadow probe manifest found" }
$marketDbPath = $marketManifest.FullName -replace '_manifest.json$', '.sqlite3'
if (-not (Test-Path $marketDbPath)) { throw "Matching Market Snapshot SQLite file not found" }

# Latest reviewed Production OpenAPI+ Futures segment pair.
$openapiRoot = Join-Path $repo "runtime_data\validation"
$openapiDir = Get-ChildItem -Path $openapiRoot -Directory -Filter "openapi_futures_production_*" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTimeUtc -Descending |
    Select-Object -First 1
if ($null -eq $openapiDir) { throw "No OpenAPI Futures Production validation directory found" }
$openapiFiles = Get-ChildItem -Path (Join-Path $openapiDir.FullName "segments") -File -Recurse -Filter "*.ndjson"
$openapiTrade = $openapiFiles | Where-Object { $_.FullName -match 'openapi_plus.futures.trades' } | Select-Object -First 1
$openapiOrderbook = $openapiFiles | Where-Object { $_.FullName -match 'openapi_plus.futures.orderbook' } | Select-Object -First 1
if ($null -eq $openapiTrade -or $null -eq $openapiOrderbook) {
    throw "OpenAPI Futures Production segment pair is incomplete"
}

# Latest reviewed 0B / 0D Production Raw pair.
$rawRealtime = Join-Path $repo "runtime_data\raw\realtime"
$segment0B = Get-ChildItem -Path (Join-Path $rawRealtime "0B") -File -Recurse -Filter "*.ndjson" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTimeUtc -Descending |
    Select-Object -First 1
$segment0D = Get-ChildItem -Path (Join-Path $rawRealtime "0D") -File -Recurse -Filter "*.ndjson" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTimeUtc -Descending |
    Select-Object -First 1
if ($null -eq $segment0B -or $null -eq $segment0D) {
    throw "0B/0D Production Raw segment pair is incomplete"
}

$marketTool = Join-Path $repo "09_Validation\tools\replay_market_snapshot_production.py"
$realtimeTool = Join-Path $repo "09_Validation\tools\replay_realtime_0b0d_normalizer_quality.py"
$openapiTool = Join-Path $repo "09_Validation\tools\replay_openapi_futures_normalizer_quality.py"

$marketAPath = Join-Path $runDir "market_a.json"
$marketBPath = Join-Path $runDir "market_b.json"
$marketA = Invoke-ReplayJson -Tool $marketTool -Arguments @(
    "--db", $marketDbPath,
    "--manifest", $marketManifest.FullName,
    "--ack-ka90005-runtime-freshness-evidence"
) -OutputPath $marketAPath
$marketB = Invoke-ReplayJson -Tool $marketTool -Arguments @(
    "--db", $marketDbPath,
    "--manifest", $marketManifest.FullName,
    "--ack-ka90005-runtime-freshness-evidence"
) -OutputPath $marketBPath

$realtimeAPath = Join-Path $runDir "realtime_a.json"
$realtimeBPath = Join-Path $runDir "realtime_b.json"
$realtimeA = Invoke-ReplayJson -Tool $realtimeTool -Arguments @(
    $segment0B.FullName,
    $segment0D.FullName,
    "--source-verification", "DIRECT_RUNTIME",
    "--continuity-status", "CONTIGUOUS"
) -OutputPath $realtimeAPath
$realtimeB = Invoke-ReplayJson -Tool $realtimeTool -Arguments @(
    $segment0B.FullName,
    $segment0D.FullName,
    "--source-verification", "DIRECT_RUNTIME",
    "--continuity-status", "CONTIGUOUS"
) -OutputPath $realtimeBPath

$openapiAPath = Join-Path $runDir "openapi_a.json"
$openapiBPath = Join-Path $runDir "openapi_b.json"
$openapiA = Invoke-ReplayJson -Tool $openapiTool -Arguments @(
    $openapiOrderbook.FullName,
    $openapiTrade.FullName,
    "--source-verification", "DIRECT_RUNTIME",
    "--continuity-status", "CONTIGUOUS"
) -OutputPath $openapiAPath
$openapiB = Invoke-ReplayJson -Tool $openapiTool -Arguments @(
    $openapiOrderbook.FullName,
    $openapiTrade.FullName,
    "--source-verification", "DIRECT_RUNTIME",
    "--continuity-status", "CONTIGUOUS"
) -OutputPath $openapiBPath

$marketPass = (
    [string]$marketA.status -eq "MARKET_SNAPSHOT_PRODUCTION_REPLAY_PASS" -and
    [string]$marketB.status -eq "MARKET_SNAPSHOT_PRODUCTION_REPLAY_PASS" -and
    [string]$marketA.semantic_hash -eq [string]$marketB.semantic_hash -and
    $marketA.network_used -eq $false -and
    $marketA.execution_used -eq $false -and
    $marketA.markets.KOSPI.pass -eq $true -and
    $marketA.markets.KOSDAQ.pass -eq $true
)
$realtimePass = (
    [string]$realtimeA.status -eq "REALTIME_NORMALIZER_DQ_REPLAY_PASS" -and
    [string]$realtimeB.status -eq "REALTIME_NORMALIZER_DQ_REPLAY_PASS" -and
    [string]$realtimeA.semantic_hash -eq [string]$realtimeB.semantic_hash -and
    $realtimeA.network_used -eq $false -and
    $realtimeA.execution_used -eq $false
)
$openapiPass = (
    [string]$openapiA.status -eq "OPENAPI_FUTURES_NORMALIZER_DQ_REPLAY_PASS" -and
    [string]$openapiB.status -eq "OPENAPI_FUTURES_NORMALIZER_DQ_REPLAY_PASS" -and
    [string]$openapiA.semantic_hash -eq [string]$openapiB.semantic_hash -and
    $openapiA.network_used -eq $false -and
    $openapiA.execution_used -eq $false
)

$summary = [ordered]@{
    schema_version = "0.1"
    run_id = $RunId
    replay_mode = "OFFLINE_NO_CREDENTIALS"
    credentials_present = $false
    execution_enabled = $false
    orders_authorized = $false
    network_required = $false
    market_snapshot = [ordered]@{
        pass = $marketPass
        source_manifest = To-RelativePath $marketManifest.FullName
        source_db = To-RelativePath $marketDbPath
        status = [string]$marketA.status
        semantic_hash_a = [string]$marketA.semantic_hash
        semantic_hash_b = [string]$marketB.semantic_hash
        hash_equal = ([string]$marketA.semantic_hash -eq [string]$marketB.semantic_hash)
        kospi_pass = [bool]$marketA.markets.KOSPI.pass
        kosdaq_pass = [bool]$marketA.markets.KOSDAQ.pass
        network_used = [bool]$marketA.network_used
        execution_used = [bool]$marketA.execution_used
    }
    realtime_0b0d = [ordered]@{
        pass = $realtimePass
        source_0b = To-RelativePath $segment0B.FullName
        source_0d = To-RelativePath $segment0D.FullName
        status = [string]$realtimeA.status
        semantic_hash_a = [string]$realtimeA.semantic_hash
        semantic_hash_b = [string]$realtimeB.semantic_hash
        hash_equal = ([string]$realtimeA.semantic_hash -eq [string]$realtimeB.semantic_hash)
        record_count = [int]$realtimeA.record_count
        quality_counts = $realtimeA.quality_counts
        gate_counts = $realtimeA.gate_counts
        network_used = [bool]$realtimeA.network_used
        execution_used = [bool]$realtimeA.execution_used
    }
    openapi_futures = [ordered]@{
        pass = $openapiPass
        source_orderbook = To-RelativePath $openapiOrderbook.FullName
        source_trades = To-RelativePath $openapiTrade.FullName
        status = [string]$openapiA.status
        semantic_hash_a = [string]$openapiA.semantic_hash
        semantic_hash_b = [string]$openapiB.semantic_hash
        hash_equal = ([string]$openapiA.semantic_hash -eq [string]$openapiB.semantic_hash)
        record_count = [int]$openapiA.record_count
        quality_counts = $openapiA.quality_counts
        gate_counts = $openapiA.gate_counts
        network_used = [bool]$openapiA.network_used
        execution_used = [bool]$openapiA.execution_used
    }
    verdict = $(if ($marketPass -and $realtimePass -and $openapiPass) { "PASS" } else { "REVIEW_REQUIRED" })
}

$summaryPath = Join-Path $runDir "summary.json"
$summary | ConvertTo-Json -Depth 10 | Set-Content -Path $summaryPath -Encoding UTF8
Write-OpsLog $paths ("OFFLINE_REPLAY_RECOVERY run_id=" + $RunId +
    " verdict=" + $summary.verdict +
    " market=" + $marketPass +
    " realtime=" + $realtimePass +
    " openapi=" + $openapiPass)

if ($Json) {
    $summary | ConvertTo-Json -Depth 10
} else {
    Write-Host "AI-Kiwoom-Gateway Offline Replay Recovery v0.1"
    Write-Host ("Run ID          : " + $RunId)
    Write-Host ("Market Snapshot : " + $(if ($marketPass) { "PASS" } else { "REVIEW_REQUIRED" }))
    Write-Host ("0B/0D Replay    : " + $(if ($realtimePass) { "PASS" } else { "REVIEW_REQUIRED" }))
    Write-Host ("OpenAPI Futures : " + $(if ($openapiPass) { "PASS" } else { "REVIEW_REQUIRED" }))
    Write-Host ("Credentials     : ABSENT")
    Write-Host ("Network required: false")
    Write-Host ("Execution       : false")
    Write-Host ("Verdict         : " + $summary.verdict)
    Write-Host ("Summary         : " + $summaryPath)
}

if ($summary.verdict -ne "PASS") { exit 1 }
exit 0
