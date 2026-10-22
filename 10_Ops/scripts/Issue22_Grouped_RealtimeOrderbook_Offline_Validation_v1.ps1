#requires -Version 5.1
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
# OFFLINE ONLY: no Kiwoom HTTP/WebSocket, token requests, or process lifecycle commands.

$RepoUrl = 'https://github.com/cje2142/AI-Kiwoom-Gateway.git'
$ExpectedTargetCommit = '664ca21bc98b43fb73e867e04fcba32fd327e579'
$ExpectedBaseCommit = '92af7240cc62441e0736c9c3da59c19a9e6cac8b'
$ExpectedProposalBlob = '882fd76a18198ab13d7e4eb8d64bd1fcd59531a1'
$ExpectedOfficialConfigBlob = 'b285cd9077bd4435a627eb8cdad07ad77c58c061'
$Pins = @(
 @{ Path='09_Validation/tools/realtime_0b0d_validation_common.py'; Blob='a55ec4cc74481cee1e5e78f69b2b9455cc42d6c1' },
 @{ Path='04_Core/src/ai_kiwoom_gateway/collectors/realtime/models.py'; Blob='ea06fc55efc1a4a0bd385437e37da749203ffb90' },
 @{ Path='04_Core/src/ai_kiwoom_gateway/collectors/realtime/packets.py'; Blob='560559fc6cde44bbaefdeb7f5a8ec67b690df456' },
 @{ Path='04_Core/src/ai_kiwoom_gateway/collectors/realtime/runner.py'; Blob='ee6104bf8eddabf2b3f366a6191022a3b2a211f2' },
 @{ Path='04_Core/src/ai_kiwoom_gateway/normalizer/realtime_0d.py'; Blob='046b9670f9dffe540ef5c52f4c8dc928038010dd' },
 @{ Path='08_Tests/unit/collectors/test_realtime_base.py'; Blob='cd142ccc6308f3c3503721ef77989154213dd906' },
 @{ Path='08_Tests/unit/collectors/test_realtime_runner.py'; Blob='8c893bf390140245a0156129e508aa91cadf0849' },
 @{ Path='08_Tests/unit/transport/test_realtime_websocket.py'; Blob='2ee5a6ec5d4b688d8d475f40c45f0746936b9a65' },
 @{ Path='08_Tests/unit/normalizer/test_realtime_0d_normalizer.py'; Blob='aaf11d4b2a1363a93d30e025126bf5754eb63ba2' },
 @{ Path='04_Core/src/ai_kiwoom_gateway/transport/fake_realtime.py'; Blob='83b321a6f114f7466afe61d2fa1ac6a9d2a4e890' }
)
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$Target = Join-Path $env:USERPROFILE ("AIKG-Issue22-realtime-orderbook-offline-" + $Stamp)
$LogPath = Join-Path $env:USERPROFILE ("AIKG-Issue22-realtime-orderbook-offline-" + $Stamp + ".txt")
$PriorPythonPath = [Environment]::GetEnvironmentVariable('PYTHONPATH','Process')
$Status = 'BLOCKED'
$ExitCode = 1
$Lines = New-Object System.Collections.Generic.List[string]
function Log([string]$Text) { $Lines.Add($Text); Write-Host $Text }
try {
 if (Test-Path -LiteralPath $Target) { throw "Refusing to reuse target: $Target" }
 if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'git unavailable' }
 if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'python unavailable' }
 Log 'STEP=FRESH_ISOLATED_CLONE'
 git clone --quiet --no-checkout --branch 'feat/issue22-realtime-orderbook-shadow-design-20261022' $RepoUrl $Target
 if ($LASTEXITCODE -ne 0) { throw "clone exit $LASTEXITCODE" }
 Push-Location $Target
 try {
  git checkout --quiet --detach $ExpectedTargetCommit
  if ($LASTEXITCODE -ne 0) { throw "checkout exit $LASTEXITCODE" }
  $Head=(git rev-parse HEAD).Trim()
  if ($Head -ne $ExpectedTargetCommit) { throw "HEAD mismatch $Head" }
  git cat-file -e ($ExpectedBaseCommit + '^{commit}')
  if ($LASTEXITCODE -ne 0) { throw 'expected base commit unavailable' }
  git merge-base --is-ancestor $ExpectedBaseCommit $ExpectedTargetCommit
  if ($LASTEXITCODE -ne 0) { throw 'expected base is not an ancestor' }
  Log ("HEAD_PIN=PASS " + $Head)
  Log ("BASE_ANCESTOR=PASS " + $ExpectedBaseCommit)
  $Proposal=(git rev-parse 'HEAD:10_Ops/docs/ISSUE22_REALTIME_STOCK_ORDERBOOK_SHADOW_PROPOSAL_2026-10-22.md').Trim()
  if ($Proposal -ne $ExpectedProposalBlob) { throw "proposal blob mismatch $Proposal" }
  Log ("PROPOSAL_BLOB=PASS " + $Proposal)
  foreach ($Pin in $Pins) {
   $Actual=(git rev-parse ("HEAD:" + $Pin.Path)).Trim()
   if ($Actual -ne $Pin.Blob) { throw ("source pin mismatch " + $Pin.Path + " actual=" + $Actual) }
   Log ("PIN=PASS " + $Pin.Path + "=" + $Actual)
  }
  $ConfigBlob=(git rev-parse 'HEAD:10_Ops/config/ops_config_v0.1.json').Trim()
  if ($ConfigBlob -ne $ExpectedOfficialConfigBlob) { throw "official config pin mismatch $ConfigBlob" }
  $Config=Get-Content -LiteralPath (Join-Path $Target '10_Ops/config/ops_config_v0.1.json') -Raw | ConvertFrom-Json
  if ([bool]$Config.consumer.market_capture.enabled) { throw 'market capture unexpectedly enabled' }
  if ([bool]$Config.safety.execution_enabled) { throw 'execution unexpectedly enabled' }
  if ([bool]$Config.safety.orders_authorized) { throw 'orders unexpectedly authorized' }
  Log 'OFFICIAL_CONFIG_SAFETY=PASS'
  $null=git diff --check $ExpectedBaseCommit $ExpectedTargetCommit
  if ($LASTEXITCODE -ne 0) { throw 'git diff --check failed' }
  Log 'DIFF_CHECK=PASS'
  $env:PYTHONPATH=Join-Path $Target '04_Core/src'
  Log 'STEP=FOCUSED_SYNTHETIC_TESTS_ONLY'
  $TestOutput=& python -m pytest -q '08_Tests/unit/collectors/test_realtime_base.py' '08_Tests/unit/collectors/test_realtime_runner.py' '08_Tests/unit/transport/test_realtime_websocket.py' '08_Tests/unit/normalizer/test_realtime_0d_normalizer.py' 2>&1
  $TestCode=$LASTEXITCODE
  foreach ($Line in ($TestOutput | ForEach-Object { "$_" } | Where-Object { $_ -match 'passed|failed|error|warning|ERROR|FAILED|no tests ran| in [0-9.]+s' } | Select-Object -Last 15)) { Log ("PYTEST> " + $Line) }
  if ($TestCode -ne 0) { throw "pytest failed exit $TestCode" }
  $Worktree=@(git status --porcelain)
  if ($LASTEXITCODE -ne 0) { throw 'git status failed' }
  if ($Worktree.Count -ne 0) { throw 'isolated tree dirty after tests; no cleanup performed' }
  $Status='OFFLINE_VALIDATION_PASS'; $ExitCode=0
  Log 'WORKTREE=CLEAN'
  Log 'PROVIDER_HTTP_OR_WEBSOCKET_CALLS=NONE'
  Log 'TOKEN_CALLS=NONE'
  Log 'RUNTIME_PROCESS_ACTIONS=NONE'
  Log 'GITHUB_ACTIONS=NONE'
 }
 finally { Pop-Location }
}
catch { Log ("VALIDATION_ERROR=" + $_.Exception.Message) }
finally {
 [Environment]::SetEnvironmentVariable('PYTHONPATH',$PriorPythonPath,'Process')
 Log ('PYTHONPATH_RESTORED=' + [string]($env:PYTHONPATH -eq $PriorPythonPath))
 Log ("TARGET=" + $Target); Log ("FINAL_STATUS=" + $Status); Log ("EXIT_CODE=" + $ExitCode)
 $Lines | Set-Content -LiteralPath $LogPath -Encoding UTF8
 Write-Host ("SANITIZED_LOG=" + $LogPath)
}
if ($ExitCode -ne 0) { throw "Offline realtime orderbook validation failed or blocked. Preserve log: $LogPath" }
