#requires -Version 5.1
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# AI-Kiwoom-Gateway Issue #22 — grouped offline synthetic validation.
# No primary checkout changes, service actions, network-to-broker calls, or Actions.

$RepoUrl = 'https://github.com/cje2142/AI-Kiwoom-Gateway.git'
$ExpectedCommit = 'de6a2fde10f8ac52101d9db2a46e693c6fcecfcd'
$ExpectedConfigBlob = 'b285cd9077bd4435a627eb8cdad07ad77c58c061'
$ExpectedMarketBridgeBlob = '44ce9a44bf3aeaf1c0b185e7529de59ac7f4a99c'
$ExpectedSharedTestBlob = '1a8eef4316ffbf4fa16fcaea0a2437d50cfc53b3'
$ExpectedRestBridgeTestBlob = '8d3c439f9de1127955f414d45e1692b759182d60'
$ExpectedSchemaBlob = '81da0de5e727e8df61a6590558b6d837754018d5'
$ExpectedBoundedFeedBlob = '32a4627154ea907e5e00f739b4e3a9c6906fd82d'
$ExpectedBoundedFeedTestBlob = '19b36a9b46707fe339c7aac3188181ef9dab41c9'
$ExpectedBoundedFeedEntrypointBlob = '7122f11577baaf31127bf3dc65b8f3a31d8f026d'
$ExpectedPR32BaseCommit = 'ef438f7d939c1b1e7271ffc9342fa736c8b2789f'

$Timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$Target = Join-Path $env:USERPROFILE ("AI-Kiwoom-Gateway-issue22-offline-final-" + $Timestamp)
$LogPath = Join-Path $env:USERPROFILE ("AIKG-Issue22-offline-final-" + $Timestamp + ".txt")
$Result = [ordered]@{
    status = 'NOT_STARTED'
    target = $Target
    expected_commit = $ExpectedCommit
    expected_base_commit = $ExpectedPR32BaseCommit
    actual_commit = $null
    actual_base_commit = $null
    config_blob = $null
    market_bridge_blob = $null
    shared_test_blob = $null
    rest_bridge_test_blob = $null
    schema_blob = $null
    bounded_feed_blob = $null
    bounded_feed_test_blob = $null
    bounded_feed_entrypoint_blob = $null
    config_market_capture_enabled = $null
    config_execution_enabled = $null
    config_orders_authorized = $null
    diff_check = 'NOT_RUN'
    pytest = 'NOT_RUN'
    exit_code = 1
    live_services_touched = $false
    production_requests_made = $false
    github_actions_used = $false
}
$OriginalPythonPath = [Environment]::GetEnvironmentVariable('PYTHONPATH', 'Process')
$OutputLines = New-Object System.Collections.Generic.List[string]

function Add-ResultLine([string]$Line) {
    $OutputLines.Add($Line)
    Write-Host $Line
}

try {
    if (Test-Path -LiteralPath $Target) {
        throw "Target directory already exists; refusing reuse: $Target"
    }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        throw 'git executable not found'
    }
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
        throw 'python executable not found'
    }

    Add-ResultLine 'STEP=CREATE_FRESH_ISOLATED_CLONE'
    git clone --quiet --no-checkout --branch 'feat/issue22-bounded-persistent-market-feed-20261022' $RepoUrl $Target
    if ($LASTEXITCODE -ne 0) { throw "git clone failed with exit $LASTEXITCODE" }

    Push-Location $Target
    try {
        git checkout --quiet --detach $ExpectedCommit
        if ($LASTEXITCODE -ne 0) { throw "Detached checkout failed with exit $LASTEXITCODE" }

        $ActualCommit = (git rev-parse HEAD).Trim()
        $Result.actual_commit = $ActualCommit
        if ($ActualCommit -ne $ExpectedCommit) { throw "HEAD_PIN_MISMATCH: $ActualCommit" }
        git cat-file -e ($ExpectedPR32BaseCommit + '^{commit}')
        if ($LASTEXITCODE -ne 0) { throw 'EXPECTED_PR32_BASE_COMMIT_NOT_AVAILABLE' }
        git merge-base --is-ancestor $ExpectedPR32BaseCommit $ExpectedCommit
        if ($LASTEXITCODE -ne 0) { throw 'EXPECTED_PR32_BASE_IS_NOT_ANCESTOR_OF_TARGET' }
        $Result.actual_base_commit = $ExpectedPR32BaseCommit

        $pins = @(
            @{ Path = '10_Ops/config/ops_config_v0.1.json'; Expected = $ExpectedConfigBlob; Key = 'config_blob' },
            @{ Path = '04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py'; Expected = $ExpectedMarketBridgeBlob; Key = 'market_bridge_blob' },
            @{ Path = '08_Tests/unit/consumer/test_issue22_shared_writer_poller.py'; Expected = $ExpectedSharedTestBlob; Key = 'shared_test_blob' },
            @{ Path = '08_Tests/unit/consumer/test_market_rest_bridge.py'; Expected = $ExpectedRestBridgeTestBlob; Key = 'rest_bridge_test_blob' },
            @{ Path = '04_Core/storage/schema_v0.1.sql'; Expected = $ExpectedSchemaBlob; Key = 'schema_blob' },
            @{ Path = '04_Core/src/ai_kiwoom_gateway/consumer/bounded_market_capture_feed.py'; Expected = $ExpectedBoundedFeedBlob; Key = 'bounded_feed_blob' },
            @{ Path = '08_Tests/unit/consumer/test_issue22_bounded_market_capture_feed.py'; Expected = $ExpectedBoundedFeedTestBlob; Key = 'bounded_feed_test_blob' },
            @{ Path = '09_Validation/tools/run_market_capture_feed_bounded.py'; Expected = $ExpectedBoundedFeedEntrypointBlob; Key = 'bounded_feed_entrypoint_blob' }
        )
        foreach ($pin in $pins) {
            $ActualBlob = (git rev-parse ("HEAD:" + $pin.Path)).Trim()
            $Result[$pin.Key] = $ActualBlob
            Add-ResultLine ("PIN " + $pin.Path + "=" + $ActualBlob)
            if ($ActualBlob -ne $pin.Expected) {
                throw ("BLOB_PIN_MISMATCH:" + $pin.Path + ";expected=" + $pin.Expected + ";actual=" + $ActualBlob)
            }
        }

        $Config = Get-Content -LiteralPath (Join-Path $Target '10_Ops/config/ops_config_v0.1.json') -Raw | ConvertFrom-Json
        $Result.config_market_capture_enabled = [bool]$Config.consumer.market_capture.enabled
        $Result.config_execution_enabled = [bool]$Config.safety.execution_enabled
        $Result.config_orders_authorized = [bool]$Config.safety.orders_authorized
        if ($Result.config_market_capture_enabled -ne $false) { throw 'SAFETY_GATE_FAIL: consumer.market_capture.enabled must remain false' }
        if ($Result.config_execution_enabled -ne $false) { throw 'SAFETY_GATE_FAIL: execution_enabled must remain false' }
        if ($Result.config_orders_authorized -ne $false) { throw 'SAFETY_GATE_FAIL: orders_authorized must remain false' }
        Add-ResultLine 'OFFICIAL_CONFIG_SAFETY=PASS'

        Add-ResultLine 'STEP=GIT_DIFF_CHECK'
        $null = git diff --check $ExpectedPR32BaseCommit $ExpectedCommit
        if ($LASTEXITCODE -ne 0) {
            $Result.diff_check = 'FAIL'
            throw 'git diff --check failed'
        }
        $Result.diff_check = 'PASS'
        Add-ResultLine 'GIT_DIFF_CHECK=PASS'

        Add-ResultLine 'STEP=FOCUSED_OFFLINE_PYTEST'
        $env:PYTHONPATH = Join-Path $Target '04_Core/src'
        $PytestOutput = & python -m pytest -q '08_Tests/unit/consumer/test_issue22_shared_writer_poller.py' '08_Tests/unit/consumer/test_market_rest_bridge.py' '08_Tests/unit/consumer/test_issue22_bounded_market_capture_feed.py' 2>&1
        $PytestExit = $LASTEXITCODE
        $SummaryLines = @($PytestOutput | ForEach-Object { "$_" })
        $SafeSummary = @($SummaryLines | Where-Object {
            $_ -match '(^=+ .* in .* =+$| passed| failed| error| skipped|warnings?|ERROR|FAILED|PASSED|no tests ran)'
        } | Select-Object -Last 20)
        foreach ($line in $SafeSummary) { Add-ResultLine ("PYTEST> " + $line) }
        if ($PytestExit -ne 0) {
            $Result.pytest = "FAIL_EXIT_$PytestExit"
            throw "FOCUSED_PYTEST_FAILED_EXIT_$PytestExit"
        }
        $Result.pytest = 'PASS'
        Add-ResultLine 'FOCUSED_PYTEST=PASS'

        $Status = @(git status --porcelain)
        if ($LASTEXITCODE -ne 0) { throw 'git status failed' }
        if ($Status.Count -gt 0) {
            $Result.status = 'ISOLATED_TREE_DIRTY_AFTER_TESTS'
            $Result.exit_code = 1
            Add-ResultLine 'ISOLATED_TREE_STATUS=CHANGED_BY_TESTS; no cleanup performed; validation blocked'
        } else {
            Add-ResultLine 'ISOLATED_TREE_STATUS=CLEAN'
            $Result.status = 'OFFLINE_VALIDATION_PASS'
            $Result.exit_code = 0
        }
    }
    finally {
        Pop-Location
    }
}
catch {
    $Result.status = 'BLOCKED_OR_FAILED'
    $Result.exit_code = 1
    Add-ResultLine ("VALIDATION_ERROR=" + $_.Exception.Message)
}
finally {
    [Environment]::SetEnvironmentVariable('PYTHONPATH', $OriginalPythonPath, 'Process')
    Add-ResultLine ('PYTHONPATH_RESTORED=' + [string]($env:PYTHONPATH -eq $OriginalPythonPath))
    Add-ResultLine ('TARGET=' + $Target)
    Add-ResultLine ('FINAL_STATUS=' + $Result.status)
    Add-ResultLine ('DIFF_CHECK=' + $Result.diff_check)
    Add-ResultLine ('PYTEST=' + $Result.pytest)
    Add-ResultLine ('EXIT_CODE=' + $Result.exit_code)

    $Serialized = $Result | ConvertTo-Json -Depth 5
    Add-ResultLine 'SANITIZED_RESULT_JSON_BEGIN'
    foreach ($line in ($Serialized -split "\r?\n")) { Add-ResultLine $line }
    Add-ResultLine 'SANITIZED_RESULT_JSON_END'
    $OutputLines | Set-Content -LiteralPath $LogPath -Encoding UTF8
    Write-Host ("SANITIZED_LOG=" + $LogPath)
}

if ($Result.exit_code -ne 0) {
    throw "Issue #22 grouped offline validation did not pass. Preserve output and report the failure. Log: $LogPath"
}
