# Issue #22 — BWU-05G Read-only Local Evidence Packet (2026-10-28 KST)

Status: **Packet design complete; local execution NOT RUN / NOT AUTHORIZED by this document.**
Repository: \`cje2142/AI-Kiwoom-Gateway\`
Tracking branch: \`docs/issue22-stepwise-plan-20261026\`
Canonical local path: \`D:\chatgpr\AI-Kiwoom-Gateway\`
Issue #22 remains OPEN.

## Purpose

Prepare one grouped, read-only inventory of existing evidence to determine whether a retained startup/deployment artifact already binds Consumer PID 4116's recorded start to source/build identity and active configuration metadata.

This step is deliberately limited to already-existing files and Git metadata. It does not inspect process memory, query live processes/listeners, issue HTTP, access database content, call Kiwoom/OAuth, activate capture, change configuration, or start/stop/restart any service.

## Sources and exact paths

Previously recorded Issue #22 evidence identifies:
- PID record: \`runtime_data/ops/pids/consumer.json\`
- Startup/request stdout: \`runtime_data/ops/logs/consumer_manual_20261028_173728_stdout.log\`
- Prior process record: PID 4116, start timestamp \`2026-10-28T08:37:30.5997923+00:00\`
- Launcher: \`09_Validation/tools/run_consumer_api.py\`
- Ops config candidate: \`10_Ops/config/ops_config_v0.1.json\`
- Relevant source candidates: Consumer app and market REST bridge.

The script below checks only those fixed paths plus the related stderr log and Ops launch scripts. Missing files are reported as missing; it does not discover or search for replacements elsewhere.

## Grouped PowerShell batch — execute only after separate approval

The batch reads files and Git metadata, then writes a JSON report **only under the current user's TEMP directory**. It prints only the output folder and report hash. It does not write under the repository. It does not print raw PID JSON, config JSON, or log lines. Config output is allowlisted, with the DB path represented only as a Boolean. Log content is scanned only for explicitly named source/config identity fields whose values look like hexadecimal revision/hash tokens.

\`\`\`powershell
$ErrorActionPreference = 'Stop'
$Root = 'D:\chatgpr\AI-Kiwoom-Gateway'
if (-not (Test-Path -LiteralPath $Root -PathType Container)) {
    throw "Canonical project path not found; stopped without fallback."
}

$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$OutDir = Join-Path $env:TEMP "AI-Kiwoom-Gateway-BWU05G-$Stamp"
New-Item -ItemType Directory -Path $OutDir -ErrorAction Stop | Out-Null

function Get-FieldValue {
    param($Object, [string[]]$Names)
    if ($null -eq $Object) { return $null }
    foreach ($Name in $Names) {
        $Property = $Object.PSObject.Properties[$Name]
        if ($null -ne $Property) { return $Property.Value }
    }
    return $null
}

$Files = @(
    @{ Role = 'PID_RECORD'; RelativePath = 'runtime_data\ops\pids\consumer.json' },
    @{ Role = 'STARTUP_STDOUT'; RelativePath = 'runtime_data\ops\logs\consumer_manual_20261028_173728_stdout.log' },
    @{ Role = 'STARTUP_STDERR'; RelativePath = 'runtime_data\ops\logs\consumer_manual_20261028_173728_stderr.log' },
    @{ Role = 'OPS_CONFIG'; RelativePath = '10_Ops\config\ops_config_v0.1.json' },
    @{ Role = 'CONSUMER_RUNNER'; RelativePath = '09_Validation\tools\run_consumer_api.py' },
    @{ Role = 'CONSUMER_APP'; RelativePath = '04_Core\src\ai_kiwoom_gateway\consumer\app.py' },
    @{ Role = 'MARKET_REST_BRIDGE'; RelativePath = '04_Core\src\ai_kiwoom_gateway\consumer\market_rest_bridge.py' },
    @{ Role = 'OPS_START_SCRIPT'; RelativePath = '10_Ops\scripts\start_gateway.ps1' },
    @{ Role = 'OPS_CONTROLLED_ACTION'; RelativePath = '10_Ops\scripts\controlled_gateway_action.ps1' }
)

$Inventory = @()
$IdentityMarkers = @()
$IdentityPattern = '(?i)\b(?<key>BUILD_SHA|BUILD_COMMIT|SOURCE_SHA|SOURCE_REVISION|GIT_SHA|GIT_COMMIT|COMMIT_SHA|CONFIG_SHA256|CONFIG_HASH|RUNTIME_IDENTITY)\b\s*[:=]\s*["'']?(?<value>[0-9a-f]{7,64})'

foreach ($Spec in $Files) {
    $FullPath = Join-Path $Root $Spec.RelativePath
    if (-not (Test-Path -LiteralPath $FullPath -PathType Leaf)) {
        $Inventory += [pscustomobject]@{
            role = $Spec.Role
            relative_path = $Spec.RelativePath
            exists = $false
        }
        continue
    }

    $Info = Get-Item -LiteralPath $FullPath -ErrorAction Stop
    $Digest = (Get-FileHash -LiteralPath $FullPath -Algorithm SHA256 -ErrorAction Stop).Hash
    $Entry = [ordered]@{
        role = $Spec.Role
        relative_path = $Spec.RelativePath
        exists = $true
        length_bytes = $Info.Length
        creation_time_utc = $Info.CreationTimeUtc.ToString('o')
        last_write_time_utc = $Info.LastWriteTimeUtc.ToString('o')
        sha256 = $Digest
    }

    if ($Spec.Role -eq 'PID_RECORD') {
        try {
            $PidJson = Get-Content -LiteralPath $FullPath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
            $PidValue = Get-FieldValue -Object $PidJson -Names @('pid','process_id','ProcessId')
            $StartValue = Get-FieldValue -Object $PidJson -Names @('start_time','start_time_utc','started_at','started_at_utc','start_timestamp','start_timestamp_utc','process_start_utc','process_start_time','created_at','startTime','startedAt','startedAtUtc')
            if ($null -ne $PidValue -and "$PidValue" -match '^\d{1,10}$') {
                $Entry['allowlisted_pid'] = [int]$PidValue
            }
            if ($StartValue -is [string] -and $StartValue -match '^\d{4}-\d{2}-\d{2}T') {
                $Entry['allowlisted_start_time'] = $StartValue
            }
            $Entry['safe_json_parse'] = 'PASS'
        } catch {
            $Entry['safe_json_parse'] = 'FAILED; raw content withheld'
        }
    }

    if ($Spec.Role -eq 'OPS_CONFIG') {
        try {
            $Cfg = Get-Content -LiteralPath $FullPath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
            $Consumer = Get-FieldValue -Object $Cfg -Names @('consumer')
            $Adapter = Get-FieldValue -Object $Cfg -Names @('adapter')
            $Capture = Get-FieldValue -Object $Consumer -Names @('market_capture','marketCapture')
            $DbPath = Get-FieldValue -Object $Capture -Names @('database_relative_path','databaseRelativePath','DatabaseRelativePath')
            $Entry['allowlisted_config_summary'] = [ordered]@{
                mode = (Get-FieldValue -Object $Cfg -Names @('mode'))
                auto_start = (Get-FieldValue -Object $Cfg -Names @('auto_start','AutoStart'))
                openapi_login = (Get-FieldValue -Object $Cfg -Names @('openapi_login','OpenApiLogin'))
                execution_enabled = (Get-FieldValue -Object $Cfg -Names @('execution_enabled','ExecutionEnabled'))
                orders_authorized = (Get-FieldValue -Object $Cfg -Names @('orders_authorized','OrdersAuthorized'))
                consumer_enabled = (Get-FieldValue -Object $Consumer -Names @('enabled'))
                consumer_bind = (Get-FieldValue -Object $Consumer -Names @('bind','host'))
                consumer_port = (Get-FieldValue -Object $Consumer -Names @('port'))
                consumer_runner = (Get-FieldValue -Object $Consumer -Names @('runner','runner_path','RunnerPath'))
                market_capture_enabled = (Get-FieldValue -Object $Capture -Names @('enabled'))
                market_capture_db_path_configured = [bool](-not [string]::IsNullOrWhiteSpace([string]$DbPath))
                market_capture_max_age_sec = (Get-FieldValue -Object $Capture -Names @('max_age_sec','maxAgeSec','MaxAgeSec'))
                market_capture_start_after_sequence = (Get-FieldValue -Object $Capture -Names @('start_after_sequence','startAfterSequence','StartAfterSequence'))
                adapter_enabled = (Get-FieldValue -Object $Adapter -Names @('enabled'))
                adapter_bind = (Get-FieldValue -Object $Adapter -Names @('bind','host'))
                adapter_port = (Get-FieldValue -Object $Adapter -Names @('port'))
            }
            $Entry['safe_json_parse'] = 'PASS'
        } catch {
            $Entry['safe_json_parse'] = 'FAILED; raw content withheld'
        }
    }

    $Inventory += [pscustomobject]$Entry

    if ($Spec.Role -in @('STARTUP_STDOUT','STARTUP_STDERR')) {
        if ($Info.Length -le 10485760) {
            try {
                foreach ($Line in (Get-Content -LiteralPath $FullPath -Tail 5000 -ErrorAction Stop)) {
                    if ($Line -match $IdentityPattern) {
                        $IdentityMarkers += [pscustomobject]@{
                            relative_path = $Spec.RelativePath
                            key = $Matches['key']
                            value = $Matches['value']
                        }
                    }
                }
            } catch {
                $IdentityMarkers += [pscustomobject]@{
                    relative_path = $Spec.RelativePath
                    scan_status = 'FAILED; line content withheld'
                }
            }
        } else {
            $IdentityMarkers += [pscustomobject]@{
                relative_path = $Spec.RelativePath
                scan_status = 'SKIPPED_OVER_10MB'
            }
        }
    }
}

$Git = [ordered]@{
    repo_root = $null
    branch = $null
    head = $null
    metadata_status = 'NOT_AVAILABLE'
}
try {
    $GitRoot = (& git -C $Root rev-parse --show-toplevel 2>$null | Select-Object -First 1)
    if ($LASTEXITCODE -eq 0) {
        $Git['repo_root'] = [string]$GitRoot
        $Git['branch'] = [string]((& git -C $Root branch --show-current 2>$null | Select-Object -First 1))
        $Git['head'] = [string]((& git -C $Root rev-parse HEAD 2>$null | Select-Object -First 1))
        $Git['metadata_status'] = 'PASS'
    }
} catch {
    $Git['metadata_status'] = 'FAILED'
}

$Report = [ordered]@{
    packet = 'AI-Kiwoom-Gateway-BWU05G'
    captured_at_local = (Get-Date).ToString('o')
    canonical_root = $Root
    scope = 'read-only existing-file metadata and hashes; no HTTP, DB contents, process queries, provider/OAuth, or lifecycle actions'
    git_metadata = $Git
    file_inventory = $Inventory
    identity_markers = $IdentityMarkers
    interpretation_limit = 'Disk files, logs and Git HEAD do not by themselves prove which module bytes or config values were loaded by an already-running process.'
}
$ReportPath = Join-Path $OutDir 'evidence.json'
$ReportJson = $Report | ConvertTo-Json -Depth 8
Set-Content -LiteralPath $ReportPath -Value $ReportJson -Encoding UTF8
$ReportHash = (Get-FileHash -LiteralPath $ReportPath -Algorithm SHA256).Hash
Write-Output "BWU05G_OUTCOME=READ_ONLY_PACKET_WRITTEN"
Write-Output "BWU05G_REPORT=$ReportPath"
Write-Output "BWU05G_REPORT_SHA256=$ReportHash"
Write-Output "BWU05G_REPOSITORY_WRITES=NONE"
Write-Output "BWU05G_HTTP_DB_PROCESS_LIFECYCLE=NONE"
\`\`\`

## Acceptance / stop rules

- Report directory must be beneath \`$env:TEMP\`; no report file is written under the repository.
- No raw PID/config/log content is emitted. Only explicitly allowlisted PID/time/config fields and hash-looking identity marker values are eligible for output.
- If the canonical path is missing, script stops without falling back to another checkout.
- If any listed file is missing or unreadable, record that result; do not search broad folders or substitute an alternate file.
- The packet can establish disk-file hashes, selected retained identity markers, and the local Git HEAD/branch at collection time. It **cannot** independently prove loaded in-memory Python module contents or actual active config for PID 4116.
- If no matching source/config identity is explicitly present in contemporaneous retained evidence, E1 stays **BLOCKED / UNKNOWN**; do not infer identity from the launcher hash.
- Preserve all existing files and prior evidence. Do not run HTTP, inspect DB contents, access credentials, query live processes/listeners, or start/restart services.

## Current stage disposition

- BWU-05G packet design: **COMPLETE**.
- Local execution: **NOT RUN; separate explicit authorization remains required**.
- E1: **BLOCKED / UNKNOWN**.
- BWU-06 integrated recovery: **BLOCKED / NOT PROVEN**.
- Issue #22: **OPEN**.
- No GitHub Actions, \`main\` mutation, PR state change, merge, or retarget.
