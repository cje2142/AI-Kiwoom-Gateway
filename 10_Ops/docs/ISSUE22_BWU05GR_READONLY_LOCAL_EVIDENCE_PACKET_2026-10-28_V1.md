# Issue #22 — BWU-05G-R Read-only Local Evidence Packet (2026-10-28 KST)

Status: **DESIGN COMPLETE / NOT EXECUTED / SEPARATE LOCAL APPROVAL REQUIRED**  
Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Issue #22 remains OPEN.

## Why this revision exists

The preceding BWU-05G run stopped at `Get-FileHash` for the retained startup stdout log because another process held that file open. The script then wrote a report containing only the PID record. This revision places each file operation inside its own failure boundary and continues to subsequent files after a per-file failure.

It does **not** bypass a file lock, change file-sharing modes, stop or restart a process, inspect process memory, query live listeners, issue HTTP, inspect database contents, call providers/OAuth, enable capture, modify configuration, trade, or write into the repository.

## Fixed input set

The packet checks only these nine known paths. It does not discover substitute files elsewhere:

- `runtime_data\\ops\\pids\\consumer.json`
- `runtime_data\\ops\\logs\\consumer_manual_20261028_173728_stdout.log`
- `runtime_data\\ops\\logs\\consumer_manual_20261028_173728_stderr.log`
- `10_Ops\\config\\ops_config_v0.1.json`
- `09_Validation\\tools\\run_consumer_api.py`
- `04_Core\\src\\ai_kiwoom_gateway\\consumer\\app.py`
- `04_Core\\src\\ai_kiwoom_gateway\\consumer\\market_rest_bridge.py`
- `10_Ops\\scripts\\start_gateway.ps1`
- `10_Ops\\scripts\\controlled_gateway_action.ps1`

## Grouped PowerShell batch

Execute only after separate explicit approval for this exact revision. Paste the complete block into PowerShell from any working directory; it uses only the canonical project path. A failure to hash or scan one file must be recorded in that file's row and must not abort processing of the other listed files.

```powershell
$ErrorActionPreference = 'Stop'
$Root = 'D:\chatgpr\AI-Kiwoom-Gateway'

if (-not (Test-Path -LiteralPath $Root -PathType Container)) {
    throw 'Canonical project path not found; stopped without fallback.'
}

$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$OutDir = Join-Path $env:TEMP "AI-Kiwoom-Gateway-BWU05GR-$Stamp"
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

function Get-ErrorType {
    param($ErrorRecord)
    if ($null -ne $ErrorRecord.Exception) {
        return $ErrorRecord.Exception.GetType().Name
    }
    return 'UnknownError'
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
    $Entry = [ordered]@{
        role = $Spec.Role
        relative_path = $Spec.RelativePath
        exists = 'UNKNOWN'
        metadata_status = 'NOT_ATTEMPTED'
        metadata_error_type = $null
        length_bytes = $null
        creation_time_utc = $null
        last_write_time_utc = $null
        hash_status = 'NOT_ATTEMPTED'
        sha256 = $null
        hash_error_type = $null
        safe_json_parse = 'NOT_APPLICABLE'
        parse_error_type = $null
        log_scan_status = 'NOT_APPLICABLE'
        log_scan_error_type = $null
    }

    # Metadata failures are per-file outcomes, not packet-wide terminating errors.
    try {
        if (-not (Test-Path -LiteralPath $FullPath -PathType Leaf -ErrorAction Stop)) {
            $Entry['exists'] = 'NOT_FOUND_OR_NOT_VISIBLE'
            $Entry['metadata_status'] = 'NOT_FOUND_OR_NOT_VISIBLE'
            $Entry['hash_status'] = 'NOT_ATTEMPTED'
        } else {
            $Info = Get-Item -LiteralPath $FullPath -ErrorAction Stop
            $Entry['exists'] = $true
            $Entry['metadata_status'] = 'PASS'
            $Entry['length_bytes'] = $Info.Length
            $Entry['creation_time_utc'] = $Info.CreationTimeUtc.ToString('o')
            $Entry['last_write_time_utc'] = $Info.LastWriteTimeUtc.ToString('o')

            # Hash independently: a locked log must not stop later operations/files.
            try {
                $Entry['sha256'] = (Get-FileHash -LiteralPath $FullPath -Algorithm SHA256 -ErrorAction Stop).Hash
                $Entry['hash_status'] = 'PASS'
            } catch {
                $Entry['hash_status'] = 'FAILED'
                $Entry['hash_error_type'] = Get-ErrorType $_
            }

            if ($Spec.Role -eq 'PID_RECORD') {
                try {
                    $PidJson = Get-Content -LiteralPath $FullPath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
                    $PidValue = Get-FieldValue -Object $PidJson -Names @('pid','process_id','ProcessId')
                    $StartValue = Get-FieldValue -Object $PidJson -Names @(
                        'start_time','start_time_utc','started_at','started_at_utc',
                        'start_timestamp','start_timestamp_utc','process_start_utc',
                        'process_start_time','created_at','startTime','startedAt','startedAtUtc'
                    )
                    if ($null -ne $PidValue -and "$PidValue" -match '^\d{1,10}$') {
                        $Entry['allowlisted_pid'] = [int]$PidValue
                    }
                    if ($StartValue -is [string] -and $StartValue -match '^\d{4}-\d{2}-\d{2}T') {
                        $Entry['allowlisted_start_time'] = $StartValue
                    }
                    $Entry['safe_json_parse'] = 'PASS'
                } catch {
                    $Entry['safe_json_parse'] = 'FAILED'
                    $Entry['parse_error_type'] = Get-ErrorType $_
                }
            }

            if ($Spec.Role -eq 'OPS_CONFIG') {
                try {
                    $Cfg = Get-Content -LiteralPath $FullPath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
                    $Consumer = Get-FieldValue -Object $Cfg -Names @('consumer')
                    $Adapter = Get-FieldValue -Object $Cfg -Names @('adapter')
                    $Capture = Get-FieldValue -Object $Consumer -Names @('market_capture','marketCapture')
                    $DbPath = Get-FieldValue -Object $Capture -Names @(
                        'database_relative_path','databaseRelativePath','DatabaseRelativePath'
                    )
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
                    $Entry['safe_json_parse'] = 'FAILED'
                    $Entry['parse_error_type'] = Get-ErrorType $_
                }
            }

            # Scanning is separate from hashing; failure here is also per-file only.
            if ($Spec.Role -in @('STARTUP_STDOUT','STARTUP_STDERR')) {
                if ($Info.Length -gt 10485760) {
                    $Entry['log_scan_status'] = 'SKIPPED_OVER_10MB'
                } else {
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
                        $Entry['log_scan_status'] = 'PASS'
                    } catch {
                        $Entry['log_scan_status'] = 'FAILED'
                        $Entry['log_scan_error_type'] = Get-ErrorType $_
                        $IdentityMarkers += [pscustomobject]@{
                            relative_path = $Spec.RelativePath
                            scan_status = 'FAILED; content withheld'
                            error_type = Get-ErrorType $_
                        }
                    }
                }
            }
        }
    } catch {
        $Entry['metadata_status'] = 'FAILED'
        $Entry['metadata_error_type'] = Get-ErrorType $_
    }

    $Inventory += [pscustomobject]$Entry
}

# Git metadata is independently best-effort; no Git command writes repository state.
$Git = [ordered]@{
    repo_root = $null
    branch = $null
    head = $null
    metadata_status = 'NOT_AVAILABLE'
    error_type = $null
}
try {
    $GitCommand = Get-Command git -ErrorAction SilentlyContinue
    if ($null -ne $GitCommand) {
        $GitRootResult = @(& git -C $Root rev-parse --show-toplevel 2>$null)
        if ($LASTEXITCODE -eq 0 -and $GitRootResult.Count -gt 0) {
            $Git['repo_root'] = [string]$GitRootResult[0]
            $BranchResult = @(& git -C $Root branch --show-current 2>$null)
            $BranchExit = $LASTEXITCODE
            $HeadResult = @(& git -C $Root rev-parse HEAD 2>$null)
            $HeadExit = $LASTEXITCODE
            if ($BranchExit -eq 0 -and $HeadExit -eq 0) {
                $Git['branch'] = [string]($BranchResult | Select-Object -First 1)
                $Git['head'] = [string]($HeadResult | Select-Object -First 1)
                $Git['metadata_status'] = 'PASS'
            } else {
                $Git['metadata_status'] = 'PARTIAL'
            }
        }
    }
} catch {
    $Git['metadata_status'] = 'FAILED'
    $Git['error_type'] = Get-ErrorType $_
}

$IssueCount = 0
foreach ($Item in $Inventory) {
    if ($Item.metadata_status -ne 'PASS') { $IssueCount++ }
    if ($Item.hash_status -ne 'PASS') { $IssueCount++ }
    if ($Item.safe_json_parse -eq 'FAILED') { $IssueCount++ }
    if ($Item.log_scan_status -eq 'FAILED' -or $Item.log_scan_status -eq 'SKIPPED_OVER_10MB') { $IssueCount++ }
}
if ($Git.metadata_status -ne 'PASS') { $IssueCount++ }
$CollectionStatus = if ($IssueCount -eq 0) { 'COMPLETE_NO_RECORDED_ERRORS' } else { 'PARTIAL_WITH_RECORDED_ERRORS' }

$Report = [ordered]@{
    packet = 'AI-Kiwoom-Gateway-BWU05GR'
    captured_at_local = (Get-Date).ToString('o')
    canonical_root = $Root
    scope = 'read-only fixed-path file metadata, per-file hashes, allowlisted PID/config fields, bounded identity-marker scan, and Git metadata'
    collection_status = $CollectionStatus
    recorded_issue_count = $IssueCount
    git_metadata = $Git
    file_inventory = $Inventory
    identity_markers = $IdentityMarkers
    interpretation_limit = 'Disk files, retained logs and Git HEAD do not by themselves prove which module bytes or configuration values were loaded in memory by PID 4116.'
}
$ReportPath = Join-Path $OutDir 'evidence.json'
$Report | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $ReportPath -Encoding UTF8
$ReportHash = (Get-FileHash -LiteralPath $ReportPath -Algorithm SHA256 -ErrorAction Stop).Hash

Write-Output "BWU05GR_OUTCOME=REPORT_WRITTEN"
Write-Output "BWU05GR_COLLECTION_STATUS=$CollectionStatus"
Write-Output "BWU05GR_RECORDED_ISSUE_COUNT=$IssueCount"
Write-Output "BWU05GR_FILE_COUNT=$(@($Inventory).Count)"
Write-Output "BWU05GR_IDENTITY_MARKER_COUNT=$(@($IdentityMarkers).Count)"
Write-Output "BWU05GR_REPORT=$ReportPath"
Write-Output "BWU05GR_REPORT_SHA256=$ReportHash"
Write-Output "BWU05GR_REPOSITORY_WRITES=NONE"
Write-Output "BWU05GR_HTTP_DB_PROCESS_LIFECYCLE=NONE"
```

## Static review and stop rules

- This revision is intended to prevent a per-file hash/read failure from terminating the remaining inventory loop. Each file receives a row, and hash, PID/config parse, and log scan failures are captured independently after metadata succeeds.
- It does not attempt alternate access/sharing modes, copy the locked log, alter permissions, inspect process handles/memory, or change the running process.
- If metadata cannot be read, that file receives an error status and the loop continues to the next listed file.
- The report is written only under `$env:TEMP`; no repository paths are written.
- The summary distinguishes `REPORT_WRITTEN` from `COMPLETE_NO_RECORDED_ERRORS`. A written report can still have `PARTIAL_WITH_RECORDED_ERRORS`.
- No raw log lines, raw PID JSON, or raw config JSON are emitted. Only allowlisted fields and hash-shaped identity markers may be recorded.
- A marker count of zero only means this bounded scan captured no matching marker; it is not proof of loaded runtime identity.
- Disk source hashes and local Git HEAD do not prove which modules were loaded by PID 4116 or which configuration was active at startup.
- Do not run the script until separately approved. It has **not** been executed or parsed by Windows PowerShell. No runtime pass is claimed.
- Preserve existing files and logs. Do not repeat the five HTTP requests; that authorization remains consumed.
- E1 remains **BLOCKED / UNKNOWN** unless contemporaneous evidence links loaded source and active config to PID 4116's recorded start. Issue #22 remains OPEN.

## Current disposition

- BWU-05G original run: **PARTIAL / NOT PASS**.
- BWU-05H evidence adjudication: **COMPLETE; E1 still BLOCKED / UNKNOWN**.
- BWU-05G-R revised packet design: **DESIGN COMPLETE; NOT EXECUTED**.
- BWU-06 root-cause/minimum-recovery adjudication: **BLOCKED / NOT PROVEN**.
- Issue #22: **OPEN**.
- No Actions, `main` mutation, PR state changes, merges/retargets, HTTP, DB, provider/OAuth, capture activation, or process/service lifecycle actions.
