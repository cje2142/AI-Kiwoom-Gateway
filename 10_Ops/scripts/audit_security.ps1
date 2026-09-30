param(
    [switch]$Json,
    [switch]$NoPersist
)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

function Test-PlaceholderSecret {
    param([string]$Value)
    if ([string]::IsNullOrWhiteSpace($Value)) { return $true }
    $v = $Value.Trim().Trim('"').Trim("'")
    $lower = $v.ToLowerInvariant()
    if ($lower -match '<(redacted|secret|token|placeholder)>') { return $true }
    if ($lower -match '^(redacted|placeholder|example|dummy|mock)$') { return $true }
    if ($lower -in @(
        "secret-token",
        "token-value",
        "app-secret",
        "secret-value",
        "test-token",
        "mock-token"
    )) { return $true }
    return $false
}

function Add-Finding {
    param(
        [System.Collections.Generic.List[object]]$List,
        [string]$Scope,
        [string]$Path,
        [string]$Rule
    )
    $List.Add([pscustomobject]@{
        scope = $Scope
        path = $Path
        rule = $Rule
    })
}

function Scan-TextFile {
    param(
        [string]$FullPath,
        [string]$DisplayPath,
        [string]$Scope,
        [System.Collections.Generic.List[object]]$Findings
    )
    try {
        $text = [IO.File]::ReadAllText($FullPath)
    } catch {
        return
    }

    $rules = @(
        [pscustomobject]@{
            Name = "KIWOOM_ENV_LITERAL"
            Regex = [regex]'(?im)(?:KIWOOM_APP_KEY|KIWOOM_APP_SECRET)s*=s*(?<value>"[^"
]+"|''[^''
]+''|[A-Za-z0-9._~+/=-]{12,})'
        },
        [pscustomobject]@{
            Name = "CREDENTIAL_LITERAL"
            Regex = [regex]'(?im)["'']?(?:appkey|app_key|secretkey|app_secret|access_token|refresh_token)["'']?s*[:=]s*(?<value>"[^"
]+"|''[^''
]+'')'
        },
        [pscustomobject]@{
            Name = "AUTHORIZATION_BEARER_LITERAL"
            Regex = [regex]'(?im)authorizations*[:=]s*["'']?bearers+(?<value>[A-Za-z0-9._~+/=-]{12,})'
        },
        [pscustomobject]@{
            Name = "PASSWORD_LITERAL"
            Regex = [regex]'(?im)(?:password|certificate_password)s*[:=]s*(?<value>"[^"
]{4,}"|''[^''
]{4,}'')'
        }
    )

    foreach ($rule in $rules) {
        foreach ($match in $rule.Regex.Matches($text)) {
            $value = [string]$match.Groups["value"].Value
            if (Test-PlaceholderSecret $value) { continue }
            Add-Finding -List $Findings -Scope $Scope -Path $DisplayPath -Rule $rule.Name
            break
        }
    }
}

$tracked = @(& git -C $repo ls-files)
$trackedFindings = [System.Collections.Generic.List[object]]::new()
$sensitiveExtensions = @(
    $tracked | Where-Object {
        $_ -match '(?i).(pfx|p12|pem|key|jks|p7b|cer|crt)$' -or
        $_ -match '(^|/).env($|.)'
    }
)
foreach ($rel in $tracked) {
    $full = Join-Path $repo ($rel -replace '/', '\')
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { continue }
    try {
        $item = Get-Item -LiteralPath $full
        if ($item.Length -gt 5MB) { continue }
    } catch { continue }
    Scan-TextFile -FullPath $full -DisplayPath $rel -Scope "TRACKED" -Findings $trackedFindings
}

$trackedSyntheticFindings = @(
    $trackedFindings | Where-Object { $_.path -like "08_Tests/*" }
)
$trackedOperationalFindings = @(
    $trackedFindings | Where-Object { $_.path -notlike "08_Tests/*" }
)

$runtimeFindings = [System.Collections.Generic.List[object]]::new()
$dataRoot = Join-Path $repo ([string]$config.runtime.data_root)
if (Test-Path $dataRoot) {
    $runtimeFiles = Get-ChildItem -Path $dataRoot -File -Recurse -ErrorAction SilentlyContinue |
        Where-Object {
            $_.Length -le 10MB -and
            $_.Extension.ToLowerInvariant() -in @(
                ".log", ".json", ".ndjson", ".txt", ".ps1", ".py", ".yaml", ".yml", ".env", ""
            )
        }
    foreach ($file in $runtimeFiles) {
        $display = $file.FullName.Substring($repo.Length).TrimStart("\")
        Scan-TextFile -FullPath $file.FullName -DisplayPath $display -Scope "RUNTIME" -Findings $runtimeFindings
    }
}

$envPresence = [ordered]@{}
foreach ($scope in @("Process", "User", "Machine")) {
    foreach ($name in @("KIWOOM_APP_KEY", "KIWOOM_APP_SECRET")) {
        $present = -not [string]::IsNullOrWhiteSpace(
            [Environment]::GetEnvironmentVariable($name, $scope)
        )
        $envPresence[($scope.ToLowerInvariant() + "_" + $name.ToLowerInvariant())] = $present
    }
}

$trackedRuntimeCount = @(& git -C $repo ls-files -- "runtime_data").Count
$runtimeIgnored = $false
& git -C $repo check-ignore -q "runtime_data/security_probe.tmp"
if ($LASTEXITCODE -eq 0) { $runtimeIgnored = $true }
$envIgnored = $false
& git -C $repo check-ignore -q ".env"
if ($LASTEXITCODE -eq 0) { $envIgnored = $true }

$environmentLeakCount = @(
    $envPresence.GetEnumerator() | Where-Object { [bool]$_.Value }
).Count

$failureCount = @($sensitiveExtensions).Count +
    @($trackedOperationalFindings).Count +
    $runtimeFindings.Count +
    $environmentLeakCount +
    $(if ($trackedRuntimeCount -gt 0) { 1 } else { 0 }) +
    $(if (-not $runtimeIgnored) { 1 } else { 0 }) +
    $(if (-not $envIgnored) { 1 } else { 0 })

$summary = [ordered]@{
    schema_version = "0.1"
    audited_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    values_emitted = $false
    tracked_file_count = $tracked.Count
    tracked_sensitive_extension_count = @($sensitiveExtensions).Count
    tracked_sensitive_extensions = @($sensitiveExtensions)
    tracked_literal_finding_count = @($trackedOperationalFindings).Count
    tracked_literal_findings = @($trackedOperationalFindings)
    tracked_synthetic_literal_count = @($trackedSyntheticFindings).Count
    tracked_synthetic_literal_findings = @($trackedSyntheticFindings)
    runtime_literal_finding_count = $runtimeFindings.Count
    runtime_literal_findings = @($runtimeFindings)
    environment_presence = $envPresence
    environment_presence_count = $environmentLeakCount
    runtime_data_tracked_file_count = $trackedRuntimeCount
    runtime_data_gitignored = $runtimeIgnored
    env_files_gitignored = $envIgnored
    execution_enabled = $false
    orders_authorized = $false
    verdict = $(if ($failureCount -eq 0) { "PASS" } else { "REVIEW_REQUIRED" })
}

if (-not $NoPersist) {
    $auditRoot = Join-Path $paths.Root "security_audits"
    if (-not (Test-Path $auditRoot)) {
        New-Item -ItemType Directory -Path $auditRoot -Force | Out-Null
    }
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $summaryPath = Join-Path $auditRoot ($stamp + "_summary.json")
    $summary | ConvertTo-Json -Depth 8 | Set-Content -Path $summaryPath -Encoding UTF8
    Write-OpsLog $paths ("SECURITY_AUDIT verdict=" + $summary.verdict +
        " tracked_findings=" + $summary.tracked_literal_finding_count +
        " synthetic_test_literals=" + $summary.tracked_synthetic_literal_count +
        " runtime_findings=" + $summary.runtime_literal_finding_count +
        " env_presence=" + $summary.environment_presence_count)
}

if ($Json) {
    $summary | ConvertTo-Json -Depth 8
} else {
    Write-Host "AI-Kiwoom-Gateway Security Audit v0.1"
    Write-Host ("Verdict                     : " + $summary.verdict)
    Write-Host ("Tracked sensitive extensions: " + $summary.tracked_sensitive_extension_count)
    Write-Host ("Tracked literal findings    : " + $summary.tracked_literal_finding_count)
    Write-Host ("Synthetic test literals     : " + $summary.tracked_synthetic_literal_count)
    Write-Host ("Runtime literal findings    : " + $summary.runtime_literal_finding_count)
    Write-Host ("Credential env presence     : " + $summary.environment_presence_count)
    Write-Host ("runtime_data tracked files  : " + $summary.runtime_data_tracked_file_count)
    Write-Host ("runtime_data gitignored     : " + $summary.runtime_data_gitignored)
    Write-Host (".env gitignored             : " + $summary.env_files_gitignored)
    Write-Host "Secret values emitted       : false"
}

if ($summary.verdict -ne "PASS") { exit 1 }
exit 0
