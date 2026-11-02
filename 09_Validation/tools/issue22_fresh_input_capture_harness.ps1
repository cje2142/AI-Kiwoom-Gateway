[CmdletBinding()]
param(
    [switch]$OfflineSelfTest,
    [switch]$RunCapture,
    [switch]$ConfirmRegularSession
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RequiredBaseline = '448a83c698b6a4da117aee67a7e5f867aaf7c2ee'
$CanonicalCheckout = 'D:\chatgpr\AI-Kiwoom-Gateway'
$CaptureScriptRelative = '09_Validation\tools\capture_market_snapshot_production_readonly.py'

function ConvertTo-WindowsArgument {
    param([Parameter(Mandatory = $true)][AllowEmptyString()][string]$Value)
    if ($Value.Length -gt 0 -and $Value -notmatch '[\s"]') { return $Value }
    $sb = New-Object System.Text.StringBuilder
    $quote = [char]34
    $slash = [char]92
    [void]$sb.Append($quote)
    $slashes = 0
    foreach ($ch in $Value.ToCharArray()) {
        if ($ch -eq $slash) { $slashes++; continue }
        if ($ch -eq $quote) {
            for ($i = 0; $i -lt (($slashes * 2) + 1); $i++) { [void]$sb.Append($slash) }
            [void]$sb.Append($quote)
            $slashes = 0
            continue
        }
        for ($i = 0; $i -lt $slashes; $i++) { [void]$sb.Append($slash) }
        [void]$sb.Append($ch)
        $slashes = 0
    }
    for ($i = 0; $i -lt ($slashes * 2); $i++) { [void]$sb.Append($slash) }
    [void]$sb.Append($quote)
    return $sb.ToString()
}

function Resolve-PythonExecutable {
    $command = Get-Command -Name 'python.exe' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -eq $command) {
        $command = Get-Command -Name 'python' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    }
    if ($null -eq $command -or [string]::IsNullOrWhiteSpace($command.Source)) {
        throw 'Python executable not found. Install/select Python before running this harness.'
    }
    return $command.Source
}

function Invoke-ChildProcess {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [Parameter(Mandatory = $true)][string]$WorkingDirectory,
        [Parameter(Mandatory = $true)][string]$StdOutPath,
        [Parameter(Mandatory = $true)][string]$StdErrPath
    )
    $outParent = Split-Path -Parent $StdOutPath
    $errParent = Split-Path -Parent $StdErrPath
    $parents = @($outParent, $errParent) | Select-Object -Unique
    foreach ($parent in $parents) {
        if (-not [string]::IsNullOrWhiteSpace($parent) -and -not (Test-Path -LiteralPath $parent)) {
            New-Item -ItemType Directory -Path $parent -Force | Out-Null
        }
    }
    if ((Test-Path -LiteralPath $StdOutPath) -or (Test-Path -LiteralPath $StdErrPath)) {
        throw 'Refusing to overwrite an existing child-process log.'
    }
    $argumentLine = (($Arguments | ForEach-Object { ConvertTo-WindowsArgument -Value ([string]$_) }) -join ' ')
    $process = Start-Process -FilePath $FilePath -ArgumentList $argumentLine -WorkingDirectory $WorkingDirectory -RedirectStandardOutput $StdOutPath -RedirectStandardError $StdErrPath -NoNewWindow -Wait -PassThru
    return [pscustomobject]@{
        ExitCode = [int]$process.ExitCode
        StdOutPath = $StdOutPath
        StdErrPath = $StdErrPath
    }
}

function Get-KoreaNow {
    try { $zone = [TimeZoneInfo]::FindSystemTimeZoneById('Korea Standard Time') }
    catch { $zone = [TimeZoneInfo]::FindSystemTimeZoneById('Asia/Seoul') }
    return [TimeZoneInfo]::ConvertTime([DateTimeOffset]::Now, $zone)
}

function Assert-CapturePreflight {
    param(
        [Parameter(Mandatory = $true)][DateTimeOffset]$NowKst,
        [Parameter(Mandatory = $true)][bool]$CalendarConfirmed,
        [Parameter(Mandatory = $true)][bool]$HasAppKey,
        [Parameter(Mandatory = $true)][bool]$HasAppSecret
    )
    if (-not $CalendarConfirmed) {
        throw 'Capture blocked: verify the official KRX calendar and regular session, then explicitly pass -ConfirmRegularSession.'
    }
    $localTime = $NowKst.TimeOfDay
    if ($localTime -lt ([TimeSpan]::FromMinutes(9 * 60 + 30)) -or $localTime -gt ([TimeSpan]::FromMinutes(11 * 60))) {
        throw 'Capture blocked: approved window is 09:30-11:00 KST on a confirmed regular trading session.'
    }
    if (-not $HasAppKey) { throw 'Capture blocked: KIWOOM_APP_KEY is absent. Credential values are never printed.' }
    if (-not $HasAppSecret) { throw 'Capture blocked: KIWOOM_APP_SECRET is absent. Credential values are never printed.' }
}

function Get-ManifestValidation {
    param([Parameter(Mandatory = $true)]$Manifest)
    $problems = New-Object 'System.Collections.Generic.List[string]'
    if ($Manifest.status -ne 'MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS') { $problems.Add('manifest status is not MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS') }
    if ($Manifest.environment -ne 'PRODUCTION') { $problems.Add('manifest environment is not PRODUCTION') }
    if ($Manifest.read_only -isnot [bool] -or -not $Manifest.read_only) { $problems.Add('manifest read_only must be Boolean true') }
    if ($Manifest.execution_enabled -isnot [bool] -or $Manifest.execution_enabled) { $problems.Add('manifest execution_enabled must be Boolean false') }
    if ($Manifest.direct_runtime_auto_promotion -isnot [bool] -or $Manifest.direct_runtime_auto_promotion) { $problems.Add('manifest direct_runtime_auto_promotion must be Boolean false') }
    $expected = @('KOSPI|ka90005', 'KOSPI|ka20001', 'KOSPI|ka10051', 'KOSDAQ|ka90005', 'KOSDAQ|ka20001', 'KOSDAQ|ka10051') | Sort-Object
    $captures = @($Manifest.captures)
    if ($captures.Count -ne 6) { $problems.Add("expected exactly 6 captures; found $($captures.Count)") }
    $actual = @($captures | ForEach-Object { "$($_.market)|$($_.endpoint)" } | Sort-Object)
    if (($actual -join ';') -ne ($expected -join ';')) { $problems.Add('capture market/endpoint set is not the exact six-item allowlist or contains duplicates') }
    foreach ($capture in $captures) {
        if ($capture.status -ne 'PERSISTED') { $problems.Add("capture $($capture.market)/$($capture.endpoint) status is not PERSISTED") }
        $codeOk = $false
        $returnCode = $null
        # StrictMode Latest throws when a JSON object lacks a property. Treat a
        # missing summary/return_code as invalid evidence instead of aborting validation.
        $summaryProperty = $capture.PSObject.Properties['summary']
        if ($null -ne $summaryProperty -and $null -ne $summaryProperty.Value) {
            $returnCodeProperty = $summaryProperty.Value.PSObject.Properties['return_code']
            if ($null -ne $returnCodeProperty) { $returnCode = $returnCodeProperty.Value }
        }
        # Accept only JSON numeric scalar types. Do not coerce strings such as "0"
        # or Boolean values into a successful return code.
        $isNumericReturnCode = (
            $returnCode -is [byte] -or
            $returnCode -is [sbyte] -or
            $returnCode -is [int16] -or
            $returnCode -is [uint16] -or
            $returnCode -is [int32] -or
            $returnCode -is [uint32] -or
            $returnCode -is [int64] -or
            $returnCode -is [uint64] -or
            $returnCode -is [single] -or
            $returnCode -is [double] -or
            $returnCode -is [decimal]
        )
        if ($isNumericReturnCode) {
            try { $codeOk = ([double]$returnCode -eq 0) } catch { $codeOk = $false }
        }
        if (-not $codeOk) { $problems.Add("capture $($capture.market)/$($capture.endpoint) summary return_code is not present numeric zero") }
    }
    return [pscustomobject]@{ Pass = ($problems.Count -eq 0); Problems = @($problems.ToArray()) }
}

function Read-And-ValidateManifest {
    param([Parameter(Mandatory = $true)][string]$Path)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { throw "Capture manifest missing: $Path" }
    $manifest = Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json
    return [pscustomobject]@{ Manifest = $manifest; Validation = (Get-ManifestValidation -Manifest $manifest) }
}

function Invoke-OfflineSelfTest {
    $script:OfflineSelfTestFailed = $false
    $python = Resolve-PythonExecutable
    $stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
    $testRoot = Join-Path $env:TEMP ("AI-KG-Issue22-Harness-SelfTest-$stamp-" + [guid]::NewGuid().ToString('N').Substring(0, 8))
    New-Item -ItemType Directory -Path $testRoot | Out-Null
    try {
        # Synthetic child only; no project capture script is called.
        $outPath = Join-Path $testRoot 'synthetic.stdout.log'
        $errPath = Join-Path $testRoot 'synthetic.stderr.log'
        $pyCode = 'import sys; print("HARNESS_STDOUT_MARKER"); print("HARNESS_STDERR_MARKER", file=sys.stderr); sys.exit(23)'
        $child = Invoke-ChildProcess -FilePath $python -Arguments @('-c', $pyCode) -WorkingDirectory $testRoot -StdOutPath $outPath -StdErrPath $errPath
        if ($child.ExitCode -ne 23) { throw "expected child exit code 23, got $($child.ExitCode)" }
        if ((Get-Content -LiteralPath $outPath -Raw) -notmatch 'HARNESS_STDOUT_MARKER') { throw 'stdout marker not retained in its own log' }
        if ((Get-Content -LiteralPath $errPath -Raw) -notmatch 'HARNESS_STDERR_MARKER') { throw 'stderr marker not retained in its own log' }

        $syntheticCaptures = @()
        foreach ($market in @('KOSPI', 'KOSDAQ')) {
            foreach ($endpoint in @('ka90005', 'ka20001', 'ka10051')) {
                $syntheticCaptures += [pscustomobject]@{ market = $market; endpoint = $endpoint; status = 'PERSISTED'; summary = [pscustomobject]@{ return_code = 0 } }
            }
        }
        $goodManifest = [pscustomobject]@{
            status = 'MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS'
            environment = 'PRODUCTION'
            read_only = $true
            execution_enabled = $false
            direct_runtime_auto_promotion = $false
            captures = $syntheticCaptures
        }
        $goodResult = Get-ManifestValidation -Manifest $goodManifest
        if (-not $goodResult.Pass) { throw ('valid synthetic manifest rejected: ' + ($goodResult.Problems -join '; ')) }
        $badManifest = $goodManifest | ConvertTo-Json -Depth 10 | ConvertFrom-Json
        $badManifest.captures[0].summary.return_code = 17
        $badResult = Get-ManifestValidation -Manifest $badManifest
        if ($badResult.Pass) { throw 'incomplete synthetic manifest was incorrectly accepted' }
        $missingCodeManifest = $goodManifest | ConvertTo-Json -Depth 10 | ConvertFrom-Json
        $missingCodeManifest.captures[0].summary.PSObject.Properties.Remove('return_code')
        $missingCodeResult = Get-ManifestValidation -Manifest $missingCodeManifest
        if ($missingCodeResult.Pass) { throw 'manifest with missing return_code was incorrectly accepted' }
        $stringCodeManifest = $goodManifest | ConvertTo-Json -Depth 10 | ConvertFrom-Json
        $stringCodeManifest.captures[0].summary.return_code = '0'
        $stringCodeResult = Get-ManifestValidation -Manifest $stringCodeManifest
        if ($stringCodeResult.Pass) { throw 'manifest with string return_code "0" was incorrectly accepted' }
        $booleanCodeManifest = $goodManifest | ConvertTo-Json -Depth 10 | ConvertFrom-Json
        $booleanCodeManifest.captures[0].summary.return_code = $true
        $booleanCodeResult = Get-ManifestValidation -Manifest $booleanCodeManifest
        if ($booleanCodeResult.Pass) { throw 'manifest with Boolean return_code was incorrectly accepted' }

        $guardCases = @(
            @{ Name = 'calendar confirmation'; Expected = 'official KRX calendar'; Time = [DateTimeOffset]::Parse('2026-10-29T09:06:00+09:00'); Confirmed = $false; Key = $true; Secret = $true },
            @{ Name = 'before-window guard'; Expected = 'approved window'; Time = [DateTimeOffset]::Parse('2026-10-29T09:29:59+09:00'); Confirmed = $true; Key = $true; Secret = $true },
            @{ Name = 'window lower boundary'; Expected = ''; Time = [DateTimeOffset]::Parse('2026-10-29T09:30:00+09:00'); Confirmed = $true; Key = $true; Secret = $true },
            @{ Name = 'window upper boundary'; Expected = ''; Time = [DateTimeOffset]::Parse('2026-10-29T11:00:00+09:00'); Confirmed = $true; Key = $true; Secret = $true },
            @{ Name = 'after-window guard'; Expected = 'approved window'; Time = [DateTimeOffset]::Parse('2026-10-29T11:00:01+09:00'); Confirmed = $true; Key = $true; Secret = $true },
            @{ Name = 'missing app key'; Expected = 'KIWOOM_APP_KEY is absent'; Time = [DateTimeOffset]::Parse('2026-10-29T09:31:00+09:00'); Confirmed = $true; Key = $false; Secret = $true },
            @{ Name = 'missing app secret'; Expected = 'KIWOOM_APP_SECRET is absent'; Time = [DateTimeOffset]::Parse('2026-10-29T09:31:00+09:00'); Confirmed = $true; Key = $true; Secret = $false }
        )
        foreach ($case in $guardCases) {
            $blockedForExpectedReason = $false
            try {
                Assert-CapturePreflight -NowKst $case.Time -CalendarConfirmed $case.Confirmed -HasAppKey $case.Key -HasAppSecret $case.Secret
                if ([string]::IsNullOrEmpty($case.Expected)) { $blockedForExpectedReason = $true }
            }
            catch {
                if (-not [string]::IsNullOrEmpty($case.Expected) -and $_.Exception.Message -match [regex]::Escape($case.Expected)) { $blockedForExpectedReason = $true }
                else { throw "preflight '$($case.Name)' failed for an unexpected reason: $($_.Exception.Message)" }
            }
            if (-not $blockedForExpectedReason) {
                if ([string]::IsNullOrEmpty($case.Expected)) { throw "preflight did not allow '$($case.Name)'" }
                throw "preflight did not block '$($case.Name)' for the expected reason"
            }
        }
        Write-Output 'OFFLINE_SELF_TEST=PASS'
        Write-Output 'Checks: child exit-code preservation; separate stdout/stderr; valid/incomplete manifest; KRX calendar; 09:30 and 11:00 inclusive boundaries; just-outside time guards; credential guards.'
        Write-Output "EvidenceDirectory=$testRoot"
        Write-Output 'No capture script, provider API, OAuth, Consumer endpoint, DB read, or service/process lifecycle operation was invoked.'
        Write-Output 'This proves harness mechanics only; it does not prove production capture or source-time freshness.'
    }
    catch {
        $script:OfflineSelfTestFailed = $true
        [Console]::Error.WriteLine("OFFLINE_SELF_TEST=FAIL: " + $_.Exception.Message)
        Write-Output "EvidenceDirectory=$testRoot"
    }
}

function Invoke-ApprovedCapture {
    $repoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\')).Path.TrimEnd('\')
    $canonicalFull = [System.IO.Path]::GetFullPath($CanonicalCheckout).TrimEnd('\')
    $repoFull = [System.IO.Path]::GetFullPath($repoRoot).TrimEnd('\')
    if ([string]::Equals($repoFull, $canonicalFull, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Capture blocked: run only from an isolated temporary checkout, never $CanonicalCheckout."
    }

    Assert-CapturePreflight -NowKst (Get-KoreaNow) -CalendarConfirmed ([bool]$ConfirmRegularSession) -HasAppKey (-not [string]::IsNullOrWhiteSpace($env:KIWOOM_APP_KEY)) -HasAppSecret (-not [string]::IsNullOrWhiteSpace($env:KIWOOM_APP_SECRET))

    $git = Get-Command -Name 'git.exe' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -eq $git) { $git = Get-Command -Name 'git' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1 }
    if ($null -eq $git) { throw 'Capture blocked: git executable not found.' }

    $head = & $git.Source -C $repoRoot rev-parse HEAD 2>$null
    $gitHeadExit = $LASTEXITCODE
    if ($gitHeadExit -ne 0 -or [string]::IsNullOrWhiteSpace(($head -join '').Trim())) { throw "Capture blocked: cannot resolve isolated checkout HEAD (git exit $gitHeadExit)." }
    $null = & $git.Source -C $repoRoot merge-base --is-ancestor $RequiredBaseline HEAD 2>$null
    $ancestorExit = $LASTEXITCODE
    if ($ancestorExit -ne 0) { throw "Capture blocked: checkout is not descended from required candidate baseline $RequiredBaseline (git exit $ancestorExit)." }
    $changedFiles = & $git.Source -C $repoRoot diff --name-only $RequiredBaseline HEAD 2>$null
    $diffExit = $LASTEXITCODE
    if ($diffExit -ne 0) { throw "Capture blocked: cannot verify candidate diff scope (git exit $diffExit)." }
    $allowedChanges = @(
        '09_Validation/tools/issue22_fresh_input_capture_harness.ps1',
        '10_Ops/docs/ISSUE22_FRESH_INPUT_CAPTURE_HARNESS_2026-10-29_V1.md'
    )
    foreach ($changedFile in @($changedFiles)) {
        if ($changedFile -and $allowedChanges -notcontains [string]$changedFile) {
            throw "Capture blocked: unexpected change since the pinned baseline: $changedFile"
        }
    }
    $status = & $git.Source -C $repoRoot status --porcelain --untracked-files=all 2>$null
    $statusExit = $LASTEXITCODE
    if ($statusExit -ne 0) { throw "Capture blocked: git status failed (git exit $statusExit)." }
    if (@($status).Count -gt 0 -and -not [string]::IsNullOrWhiteSpace(($status -join '').Trim())) { throw 'Capture blocked: checkout must be clean. Preserve working changes; do not reset/clean them automatically.' }

    $captureScript = Join-Path $repoRoot $CaptureScriptRelative
    if (-not (Test-Path -LiteralPath $captureScript -PathType Leaf)) { throw "Capture blocked: required capture script missing: $captureScript" }
    $python = Resolve-PythonExecutable
    $stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
    $runId = $stamp + '-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
    $runRoot = Join-Path $env:TEMP ("AI-KG-Issue22-FreshInput-Harness-$runId")
    if (Test-Path -LiteralPath $runRoot) { throw "Capture blocked: output directory already exists; refusing reuse: $runRoot" }
    New-Item -ItemType Directory -Path $runRoot | Out-Null

    $dbPath = Join-Path $runRoot 'raw.sqlite3'
    $manifestPath = Join-Path $runRoot 'manifest.json'
    $stdoutPath = Join-Path $runRoot 'capture.stdout.log'
    $stderrPath = Join-Path $runRoot 'capture.stderr.log'
    Write-Output "RunRoot=$runRoot"
    Write-Output "CandidateHEAD=$($head -join '')"

    # Confirm every capture-script import before it can request OAuth or provider data.
    $importProbe = 'import httpx; from ai_kiwoom_gateway.auth.kiwoom_issuer import KiwoomTokenIssuer; from ai_kiwoom_gateway.auth.token_manager import TokenManager; from ai_kiwoom_gateway.collectors.rest.base import BaseRestCollector; from ai_kiwoom_gateway.collectors.rest.endpoint_registry import get_endpoint; from ai_kiwoom_gateway.collectors.rest.ka10051 import build_ka10051_request; from ai_kiwoom_gateway.collectors.rest.ka20001 import build_ka20001_request; from ai_kiwoom_gateway.collectors.rest.ka90005 import build_ka90005_request; from ai_kiwoom_gateway.config.secrets import EnvironmentSecretProvider; from ai_kiwoom_gateway.errors import EndpointNotAllowedError; from ai_kiwoom_gateway.storage.sequence_allocator import StoreSequenceAllocator; from ai_kiwoom_gateway.storage.sqlite_store import SQLiteStore; from ai_kiwoom_gateway.storage.writer import StorageWriter; from ai_kiwoom_gateway.transport.httpx_transport import HttpxRestTransport'
    $importProbeResult = Invoke-ChildProcess -FilePath $python -Arguments @('-c', $importProbe) -WorkingDirectory $repoRoot -StdOutPath (Join-Path $runRoot 'package-preflight.stdout.log') -StdErrPath (Join-Path $runRoot 'package-preflight.stderr.log')
    if ($importProbeResult.ExitCode -ne 0) {
        throw "Capture blocked before OAuth/provider calls: Python package/import preflight failed with exit $($importProbeResult.ExitCode). Preserve RunRoot and package-preflight logs; install/verify dependencies in this isolated checkout before a separately approved retry."
    }

    Write-Output "CredentialsPresent=APP_KEY:$(-not [string]::IsNullOrWhiteSpace($env:KIWOOM_APP_KEY));APP_SECRET:$(-not [string]::IsNullOrWhiteSpace($env:KIWOOM_APP_SECRET))"
    Write-Output 'DispatchPolicy=one-shot; no retry; read-only endpoints only; execution disabled'

    $child = Invoke-ChildProcess -FilePath $python -Arguments @('-u', $captureScript, '--ack-read-only-production', '--db', $dbPath, '--manifest', $manifestPath) -WorkingDirectory $repoRoot -StdOutPath $stdoutPath -StdErrPath $stderrPath
    Write-Output "CaptureProcessExitCode=$($child.ExitCode)"
    Write-Output "CaptureStdOut=$stdoutPath"
    Write-Output "CaptureStdErr=$stderrPath"

    $validation = $null
    if (Test-Path -LiteralPath $manifestPath -PathType Leaf) {
        $validation = Read-And-ValidateManifest -Path $manifestPath
        if (-not $validation.Validation.Pass) { Write-Output ('ManifestValidation=FAIL: ' + ($validation.Validation.Problems -join '; ')) }
        else { Write-Output 'ManifestValidation=PASS' }
    } else { Write-Output 'ManifestValidation=FAIL: manifest missing' }

    if ($child.ExitCode -ne 0) { throw "Capture child failed with exit $($child.ExitCode). Preserve RunRoot and logs; do not retry in this run." }
    if ($null -eq $validation -or -not $validation.Validation.Pass) { throw 'Capture child exited zero but manifest validation failed. Preserve RunRoot; do not retry.' }

    Write-Output 'CAPTURE_MANIFEST=PASS'
    Write-Output 'FRESH_INPUT_GATE=NOT_PROVEN'
    Write-Output 'Reason: source timestamps/freshness are not certified by this manifest check and must be reviewed separately against the unchanged 300-second policy.'
    Write-Output 'Do not reuse the Raw SQLite file or infer freshness from received_at/receipt time alone.'
    return 0
}

if (($OfflineSelfTest.IsPresent -and $RunCapture.IsPresent) -or (-not $OfflineSelfTest.IsPresent -and -not $RunCapture.IsPresent)) {
    [Console]::Error.WriteLine('Choose exactly one mode: -OfflineSelfTest or -RunCapture.')
    exit 64
}
if ($OfflineSelfTest) {
    Invoke-OfflineSelfTest
    if ($script:OfflineSelfTestFailed) { exit 1 }
    exit 0
}
try {
    $result = Invoke-ApprovedCapture
    exit $result
}
catch {
    [Console]::Error.WriteLine("CAPTURE_HARNESS=BLOCKED_OR_FAILED: " + $_.Exception.Message)
    exit 1
}
