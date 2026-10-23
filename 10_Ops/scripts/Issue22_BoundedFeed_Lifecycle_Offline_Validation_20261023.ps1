# Issue #22: one-shot isolated OFFLINE validation for bounded persistent feed + lifecycle gate
# Never runs the Production feed runner and never contacts Kiwoom or live local endpoints.
[CmdletBinding()]
param(
  [switch]$ConfirmFullScanCompletedNoThreats
)
if (-not $ConfirmFullScanCompletedNoThreats) {
  Write-Output 'STATUS=BLOCKED_SECURITY_GATE'
  Write-Output 'Run only after Windows Defender full scan finishes with no active threats and Protection History has been reviewed.'
  Write-Output 'This acknowledgement does not prove a prior detection was a false positive; do not run if the current file is detected again.'
  exit 4
}
$ErrorActionPreference = 'Stop'
$Repo = 'cje2142/AI-Kiwoom-Gateway'
$SafetyBase = 'ef438f7d939c1b1e7271ffc9342fa736c8b2789f'
$DiffBase = 'de6a2fde10f8ac52101d9db2a46e693c6fcecfcd'
$Head = 'd21f626b17c5e6ffa765e75c39be285001491c8d'
$ExpectedConfig = 'b285cd9077bd4435a627eb8cdad07ad77c58c061'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$Root = Join-Path $env:USERPROFILE ('AIKG-Issue22-feed-offline-' + $Stamp)
$LogRoot = Join-Path $env:TEMP ('AIKG-Issue22-feed-offline-' + $Stamp)
New-Item -ItemType Directory -Path $LogRoot -Force | Out-Null
$Transcript = Join-Path $LogRoot 'offline-validation.txt'
Start-Transcript -Path $Transcript -Force | Out-Null
function Quote-WindowsArgument {
  param([string]$Value)
  if ($Value -match '\s|"') { return '"' + $Value.Replace('"','\"') + '"' }
  return $Value
}
function Invoke-Git {
  param([string[]]$GitArgs, [string]$LogPath)
  $StdoutPath = $LogPath + '.stdout'
  $StderrPath = $LogPath + '.stderr'
  $GitExe = (Get-Command git.exe -ErrorAction Stop).Source
  $ArgumentLine = [string]::Join(' ', @($GitArgs | ForEach-Object { Quote-WindowsArgument $_ }))
  $Process = Start-Process -FilePath $GitExe -ArgumentList $ArgumentLine -NoNewWindow -Wait -PassThru -RedirectStandardOutput $StdoutPath -RedirectStandardError $StderrPath
  $Stdout = if (Test-Path -LiteralPath $StdoutPath) { Get-Content -LiteralPath $StdoutPath -Raw } else { '' }
  $Stderr = if (Test-Path -LiteralPath $StderrPath) { Get-Content -LiteralPath $StderrPath -Raw } else { '' }
  Set-Content -LiteralPath $LogPath -Value ("EXIT=$($Process.ExitCode)`r`n--- STDOUT ---`r`n$Stdout`r`n--- STDERR ---`r`n$Stderr") -Encoding UTF8
  if ([int]$Process.ExitCode -ne 0) { throw "GIT_FAILED exit=$($Process.ExitCode); see $LogPath" }
  return $Stdout
}
try {
  Write-Host '=== ISSUE22 BOUNDED FEED OFFLINE VALIDATION ==='
  Write-Host 'SecurityGate=OPERATOR_CONFIRMED_FULL_SCAN_COMPLETED_WITH_NO_ACTIVE_THREATS'
  Write-Host "SafetyBase=$SafetyBase"
  Write-Host "DiffBase=$DiffBase"
  Write-Host "Head=$Head"
  Write-Host "ConfigBlobExpected=$ExpectedConfig"
  if (Test-Path -LiteralPath $Root) { throw "Target already exists; refusing reuse: $Root" }
  $CloneLog = Join-Path $LogRoot 'clone.log'
  Invoke-Git -GitArgs @('clone', '--filter=blob:none', '--no-checkout', '--single-branch', '--branch', 'main', ('https://github.com/' + $Repo + '.git'), $Root) -LogPath $CloneLog | Out-Null
  Invoke-Git -GitArgs @('-C', $Root, 'fetch', '--no-tags', 'origin', $SafetyBase, $DiffBase, $Head) -LogPath (Join-Path $LogRoot 'fetch.log') | Out-Null
  Invoke-Git -GitArgs @('-C', $Root, 'merge-base', '--is-ancestor', $SafetyBase, $Head) -LogPath (Join-Path $LogRoot 'safety-ancestry.log') | Out-Null
  Write-Host 'SafetyBaseAncestry=PASS'
  Invoke-Git -GitArgs @('-C', $Root, 'merge-base', '--is-ancestor', $DiffBase, $Head) -LogPath (Join-Path $LogRoot 'pr-base-ancestry.log') | Out-Null
  Write-Host 'PRBaseAncestry=PASS'
  Invoke-Git -GitArgs @('-C', $Root, 'checkout', '-b', 'validation/issue22-offline-pinned', $Head) -LogPath (Join-Path $LogRoot 'checkout.log') | Out-Null
  $ActualHeadOutput = Invoke-Git -GitArgs @('-C', $Root, 'rev-parse', 'HEAD') -LogPath (Join-Path $LogRoot 'head.log')
  $ActualHead = if ($null -eq $ActualHeadOutput) { '' } else { ([string]$ActualHeadOutput).Trim() }
  if ($ActualHead -ne $Head) { throw "HEAD mismatch: $ActualHead" }
  $CleanOutput = Invoke-Git -GitArgs @('-C', $Root, 'status', '--porcelain') -LogPath (Join-Path $LogRoot 'status.log')
  # A clean git status legitimately produces zero bytes; PowerShell maps that to $null.
  $Clean = if ($null -eq $CleanOutput) { '' } else { ([string]$CleanOutput).Trim() }
  if (-not [string]::IsNullOrWhiteSpace($Clean)) { throw "Isolated target checkout is not clean: $Clean" }
  Write-Host 'IsolatedCloneClean=PASS'
  $ConfigBlobOutput = Invoke-Git -GitArgs @('-C', $Root, 'rev-parse', ($SafetyBase + ':10_Ops/config/ops_config_v0.1.json')) -LogPath (Join-Path $LogRoot 'config-blob.log')
  $ConfigBlob = if ($null -eq $ConfigBlobOutput) { '' } else { ([string]$ConfigBlobOutput).Trim() }
  if ($ConfigBlob -ne $ExpectedConfig) { throw "Canonical config blob mismatch: $ConfigBlob" }
  $ConfigPath = Join-Path $Root '10_Ops/config/ops_config_v0.1.json'
  $Config = Get-Content -LiteralPath $ConfigPath -Raw | ConvertFrom-Json
  if ($Config.consumer.market_capture.enabled -ne $false -or
      $Config.consumer.market_capture.database_relative_path -ne '' -or
      $Config.safety.execution_enabled -ne $false -or
      $Config.safety.orders_authorized -ne $false) { throw 'Official config safety invariants violated' }
  Write-Host 'SafetyGate=PASS'
  $ExpectedPaths = @(
    '04_Core/src/ai_kiwoom_gateway/consumer/bounded_market_capture_feed.py'
    '08_Tests/unit/consumer/test_issue22_bounded_market_capture_feed.py'
    '08_Tests/unit/consumer/test_issue22_shared_writer_poller.py'
    '08_Tests/unit/consumer/test_market_rest_bridge.py'
    '09_Validation/tools/run_market_capture_feed_bounded.py'
    '10_Ops/config/ops_config_v0.1.json'
    '10_Ops/scripts/validate_local.ps1'
  )
  $ExpectedBlobs = @(
    'eecd4ddaeec1431c8bb8da2e69bd0351a310807d'
    'f7ae30712b2f888ed5e34a29c12bc7d1be93b540'
    '1a8eef4316ffbf4fa16fcaea0a2437d50cfc53b3'
    '8d3c439f9de1127955f414d45e1692b759182d60'
    '7122f11577baaf31127bf3dc65b8f3a31d8f026d'
    'b285cd9077bd4435a627eb8cdad07ad77c58c061'
    '2d84b4246f31312b2a225cb08a5099daec629fa7'
  )
  for ($i = 0; $i -lt $ExpectedPaths.Count; $i++) {
    $BlobOutput = Invoke-Git -GitArgs @('-C', $Root, 'rev-parse', ($Head + ':' + $ExpectedPaths[$i])) -LogPath (Join-Path $LogRoot ('blob-' + $i + '.log'))
    $Blob = if ($null -eq $BlobOutput) { '' } else { ([string]$BlobOutput).Trim() }
    if ($Blob -ne $ExpectedBlobs[$i]) { throw "Source blob mismatch for $($ExpectedPaths[$i]): $Blob" }
  }
  Write-Host 'SourcePins=PASS'
  Invoke-Git -GitArgs @('-c', 'core.whitespace=cr-at-eol', '-C', $Root, 'diff', '--check', $DiffBase, $Head) -LogPath (Join-Path $LogRoot 'pr-diff-check.log') | Out-Null
  Write-Host 'PRDiffCheck=PASS'
  $SourceRoot = Join-Path $Root '04_Core/src'
  $HadPy = Test-Path Env:PYTHONPATH
  $OldPy = $env:PYTHONPATH
  try {
    if ([string]::IsNullOrWhiteSpace($OldPy)) { $env:PYTHONPATH = $SourceRoot } else { $env:PYTHONPATH = $SourceRoot + [IO.Path]::PathSeparator + $OldPy }
    $FocusedLog = Join-Path $LogRoot 'focused-tests.log'
    Push-Location $Root
    try {
      $global:LASTEXITCODE = 0
      & python -m pytest -q '08_Tests/unit/consumer/test_issue22_bounded_market_capture_feed.py' '08_Tests/unit/consumer/test_issue22_shared_writer_poller.py' '08_Tests/unit/consumer/test_market_rest_bridge.py' *> $FocusedLog
      $FocusedExit = [int]$global:LASTEXITCODE
      Get-Content -LiteralPath $FocusedLog
      Write-Host "FocusedTestsExit=$FocusedExit"
      if ($FocusedExit -ne 0) { throw 'Focused tests failed; SafeOffline not run' }
      $OfflineLog = Join-Path $LogRoot 'safeoffline.log'
      $global:LASTEXITCODE = 0
      & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Root '10_Ops/scripts/validate_local.ps1') -Profile SafeOffline *> $OfflineLog
      $OfflineExit = [int]$global:LASTEXITCODE
      Get-Content -LiteralPath $OfflineLog
      Write-Host "SafeOfflineExit=$OfflineExit"
      if ($OfflineExit -ne 0 -or -not (Select-String -LiteralPath $OfflineLog -Pattern '^OVERALL: PASS$' -Quiet)) { throw 'SafeOffline did not report OVERALL: PASS' }
    } finally { Pop-Location }
  } finally {
    if ($HadPy) { $env:PYTHONPATH = $OldPy } else { Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue }
  }
  Write-Host 'ProductionRunnerInvoked=NONE'
  Write-Host 'ProductionNetworkCalls=NONE'
  Write-Host 'LivePortsTouched=NONE'
  Write-Host 'ConfigWrites=NONE'
  Write-Host 'GatewayLifecycleActions=NONE'
  Write-Host 'GitHubActionsOrMerge=NONE'
  Write-Host 'STATUS=PASS'
  Write-Host "IsolatedClone=$Root"
  Write-Host "LogRoot=$LogRoot"
} catch {
  Write-Host ('STATUS=FAIL_CLOSED: ' + $_.Exception.Message)
  Write-Host "IsolatedClone=$Root"
  Write-Host "LogRoot=$LogRoot"
  throw
} finally {
  Stop-Transcript | Out-Null
}