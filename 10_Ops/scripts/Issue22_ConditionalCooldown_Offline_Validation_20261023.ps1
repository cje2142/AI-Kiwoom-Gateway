[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$Repo = 'cje2142/AI-Kiwoom-Gateway'
$Base = 'de6a2fde10f8ac52101d9db2a46e693c6fcecfcd'
$Head = 'd124cdeaaad109618f12f79728342ade67f839d8'
$ExpectedConfigBlob = 'b285cd9077bd4435a627eb8cdad07ad77c58c061'
$ExpectedProducerBlob = 'ff0f510cdc8b79a87edf8bde88e3bd908b705b2e'
$ExpectedTestBlob = 'bf68333bdc48b9d9014d32acf57a1f85984c5708'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$WorkParent = 'D:\chatgpr'
$Target = Join-Path $WorkParent "AI-Kiwoom-Gateway-issue22-cooldown-offline-$Stamp"
$Logs = Join-Path $WorkParent "Issue22-cooldown-offline-logs-$Stamp"
$TranscriptStarted = $false
$HadPythonPath = Test-Path Env:PYTHONPATH
$OldPythonPath = $env:PYTHONPATH
$Overall = 'FAIL_CLOSED'

function Quote-WindowsArgument {
    param([string]$Value)
    if ($Value -match '\s|"') { return '"' + $Value.Replace('"','\"') + '"' }
    return $Value
}
function Invoke-GitCapture {
    param([string[]]$Arguments,[string]$LogPath)
    $git = (Get-Command git.exe -ErrorAction Stop).Source
    $outPath = "$LogPath.stdout"
    $errPath = "$LogPath.stderr"
    $line = [string]::Join(' ', @($Arguments | ForEach-Object { Quote-WindowsArgument $_ }))
    $prev = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $p = Start-Process -FilePath $git -ArgumentList $line -Wait -PassThru -NoNewWindow -RedirectStandardOutput $outPath -RedirectStandardError $errPath
    } finally { $ErrorActionPreference = $prev }
    # ReadAllText returns a real empty string for an existing zero-byte file;
    # Get-Content -Raw can yield $null in Windows PowerShell for that case.
    $stdout = ''
    if (Test-Path -LiteralPath $outPath) { $stdout = [System.IO.File]::ReadAllText($outPath) }
    $stderr = ''
    if (Test-Path -LiteralPath $errPath) { $stderr = [System.IO.File]::ReadAllText($errPath) }
    Set-Content -LiteralPath $LogPath -Value ("EXIT=$($p.ExitCode)`r`n--- STDOUT ---`r`n$stdout`r`n--- STDERR ---`r`n$stderr") -Encoding UTF8
    if ([int]$p.ExitCode -ne 0) { throw "GIT_FAILED_EXIT_$($p.ExitCode); log=$LogPath" }
    # Successful git commands may emit no stdout. Normalize only after the explicit
    # null guard; use PowerShell's -replace operator rather than .Trim()/Concat().
    if ($null -eq $stdout) { $stdout = '' }
    if ($stdout.Length -gt 0) { $stdout = $stdout -replace '\A\s+|\s+\z', '' }
    return $stdout
}
try {
    if (-not (Test-Path -LiteralPath $WorkParent -PathType Container)) { throw "WORK_PARENT_MISSING=$WorkParent" }
    if (Test-Path -LiteralPath $Target) { throw 'TARGET_ALREADY_EXISTS_REFUSE_REUSE' }
    New-Item -ItemType Directory -Path $Logs | Out-Null
    Start-Transcript -Path (Join-Path $Logs 'transcript.txt') | Out-Null
    $TranscriptStarted = $true

    $Python = (Get-Command python.exe -ErrorAction Stop).Source
    $Remote = "https://github.com/$Repo.git"

    Invoke-GitCapture -Arguments @('clone','--filter=blob:none','--no-checkout','--single-branch','--branch','main',$Remote,$Target) -LogPath (Join-Path $Logs 'clone.log') | Out-Null
    Invoke-GitCapture -Arguments @('-C',$Target,'fetch','--no-tags','origin',$Base,$Head) -LogPath (Join-Path $Logs 'fetch.log') | Out-Null
    Invoke-GitCapture -Arguments @('-C',$Target,'merge-base','--is-ancestor',$Base,$Head) -LogPath (Join-Path $Logs 'ancestry.log') | Out-Null
    Invoke-GitCapture -Arguments @('-C',$Target,'checkout','--detach',$Head) -LogPath (Join-Path $Logs 'checkout.log') | Out-Null

    $ActualHead = Invoke-GitCapture -Arguments @('-C',$Target,'rev-parse','HEAD') -LogPath (Join-Path $Logs 'head.log')
    if ($ActualHead -ne $Head) { throw "HEAD_PIN_MISMATCH=$ActualHead" }
    $Status = Invoke-GitCapture -Arguments @('-C',$Target,'status','--porcelain') -LogPath (Join-Path $Logs 'status.log')
    if (-not [string]::IsNullOrWhiteSpace([string]$Status)) { throw 'ISOLATED_CHECKOUT_DIRTY' }

    $ProducerBlob = Invoke-GitCapture -Arguments @('-C',$Target,'rev-parse',"$Head`:04_Core/src/ai_kiwoom_gateway/consumer/bounded_market_capture_feed.py") -LogPath (Join-Path $Logs 'producer-blob.log')
    $TestBlob = Invoke-GitCapture -Arguments @('-C',$Target,'rev-parse',"$Head`:08_Tests/unit/consumer/test_issue22_bounded_market_capture_feed.py") -LogPath (Join-Path $Logs 'test-blob.log')
    $ConfigBlob = Invoke-GitCapture -Arguments @('-C',$Target,'rev-parse',"$Base`:10_Ops/config/ops_config_v0.1.json") -LogPath (Join-Path $Logs 'config-blob.log')
    if ($ProducerBlob -ne $ExpectedProducerBlob) { throw "PRODUCER_BLOB_PIN_MISMATCH=$ProducerBlob" }
    if ($TestBlob -ne $ExpectedTestBlob) { throw "TEST_BLOB_PIN_MISMATCH=$TestBlob" }
    if ($ConfigBlob -ne $ExpectedConfigBlob) { throw "CONFIG_BLOB_PIN_MISMATCH=$ConfigBlob" }
    Write-Host 'SourceBlobPins=PASS'

    $ConfigPath = Join-Path $Target '10_Ops\config\ops_config_v0.1.json'
    $Config = Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json
    if ($Config.consumer.market_capture.enabled -ne $false -or $Config.consumer.market_capture.database_relative_path -ne '' -or $Config.safety.execution_enabled -ne $false -or $Config.safety.orders_authorized -ne $false) {
        throw 'OFFICIAL_CONFIG_SAFETY_GATE_FAILED'
    }
    Write-Host 'SafetyGate=PASS'
    Write-Host 'ProductionRunnerInvoked=NONE'
    Write-Host 'ProductionRequests=NONE'
    Write-Host 'ConsumerAdapterLifecycle=NONE'
    Write-Host 'OfficialConfigChanged=NO'
    Write-Host 'GitHubActions=NOT_USED'

    $DiffLog = Join-Path $Logs 'diff-check.log'
    Invoke-GitCapture -Arguments @('-C',$Target,'diff','--check',"$Base...$Head") -LogPath $DiffLog | Out-Null
    Write-Host 'DiffCheck=PASS'

    $SourceRoot = Join-Path $Target '04_Core\src'
    if ([string]::IsNullOrWhiteSpace($OldPythonPath)) { $env:PYTHONPATH = $SourceRoot }
    else { $env:PYTHONPATH = $SourceRoot + [IO.Path]::PathSeparator + $OldPythonPath }
    Push-Location $Target
    try {
        $TestLog = Join-Path $Logs 'focused-tests.log'
        $global:LASTEXITCODE = 0
        & $Python -m pytest -q '08_Tests/unit/consumer/test_issue22_bounded_market_capture_feed.py' '08_Tests/unit/consumer/test_issue22_shared_writer_poller.py' '08_Tests/unit/consumer/test_market_rest_bridge.py' *> $TestLog
        $TestExit = [int]$global:LASTEXITCODE
        if (Test-Path -LiteralPath $TestLog) { Get-Content -LiteralPath $TestLog }
        Write-Host "FocusedTestsExit=$TestExit"
        if ($TestExit -ne 0) { throw 'FOCUSED_SYNTHETIC_TESTS_FAILED' }
    } finally { Pop-Location }

    $Overall = 'LOCAL_OFFLINE_TESTS_PASS'
} catch {
    Write-Host ('STOP_REASON=' + $_.Exception.GetType().Name)
    Write-Host ('DETAIL=' + $_.Exception.Message)
    Write-Host ('ERROR_LINE=' + $_.InvocationInfo.ScriptLineNumber)
    if (-not [string]::IsNullOrWhiteSpace([string]$_.InvocationInfo.PositionMessage)) { Write-Host ('ERROR_POSITION=' + $_.InvocationInfo.PositionMessage) }
    $Overall = 'FAIL_CLOSED'
} finally {
    if ($HadPythonPath) { $env:PYTHONPATH = $OldPythonPath } else { Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue }
    Write-Host "STATUS=$Overall"
    Write-Host "IsolationRepo=$Target"
    Write-Host "LogRoot=$Logs"
    if ($TranscriptStarted) { Stop-Transcript | Out-Null }
}
