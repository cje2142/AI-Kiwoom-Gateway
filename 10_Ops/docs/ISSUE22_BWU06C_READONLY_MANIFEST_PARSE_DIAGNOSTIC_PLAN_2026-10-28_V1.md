# Issue #22 — BWU-06C Read-only Manifest Parse Diagnostic Plan V1

Date: 2026-10-28 KST  
Repository: cje2142/AI-Kiwoom-Gateway  
Tracking branch: docs/issue22-stepwise-plan-20261026  
Canonical local path: D:\chatgpr\AI-Kiwoom-Gateway  
Issue #22: **OPEN**  
Stage: **DESIGN PREPARED; LOCAL EXECUTION NOT AUTHORIZED; E1 BLOCKED / UNKNOWN**

## 1. Purpose and decision boundary

Identify the exact local character context around the already reported ConvertFrom-Json failure positions in only the five manifest files listed below. This is diagnostic-only. Do not repair, reformat, rewrite, regenerate, or delete any file. Do not retry the previously consumed HTTP observation, access database contents, inspect or manipulate processes/services, or alter runtime settings.

This plan records the user's read-only diagnostic output from the earlier stage, but the new context-inspection command below has **not** been run and requires explicit approval for this exact scope before execution. A general instruction to continue does not authorize a new local command.

## 2. Exact bounded input set

Repository root: D:\chatgpr\AI-Kiwoom-Gateway

| Relative path | Prior reported parser position | Bytes | SHA-256 |
|---|---:|---:|---|
| runtime_data\validation\issue22_market_capture_20261020_012941\manifest.json | 1115 | 5666 | EEBFABF901CAB9E5969C694A6C714D9AE1835408223FC5CCE1FE764E9DAD3C9E |
| runtime_data\validation\issue22_market_capture_20261020_014324\manifest.json | 1115 | 5666 | 42FDAFAA3D57E0C6D9297CA58E77584A1AB37403FBB09DF39A6029EE26199DA1 |
| runtime_data\validation\issue22_market_capture_20261020_014925\manifest.json | 1115 | 5666 | 60BFCAB229B35F69509E9D9BFEB8D31AB43160470D392A10C522470B4BF840ED |
| runtime_data\validation\market_snapshot_production_20260928T032259Z\manifest.json | 1120 | 5669 | F332465970F5E4447B4599F1A9651E55F8E8C1E791304F5B011DB2FC099473F1 |
| runtime_data\validation\sector_snapshot_production_20260928T063249Z\manifest.json | 1616 | 12621 | 47100EA1C7DED462C3CD3B1C4D76AD5559B93826D4945C7904C1C2C9BB850080 |

If a file is missing or its current size/hash differs from the listed values, record the mismatch and stop interpreting its previous offset as bound to the current file. Do not silently substitute another file.

## 3. One grouped PowerShell command — DESIGN ONLY / NOT RUN

The single run reads only the five paths above, calculates SHA-256, reruns JSON parsing in memory, and emits bounded escaped character windows around the prior parser position and any newly reported position. It uses both zero-based and one-based indexing interpretations because the existing message does not establish the exact indexing convention. It does not print entire files or write output to disk.

~~~powershell
$ErrorActionPreference = 'Stop'

$RepoRoot = 'D:\chatgpr\AI-Kiwoom-Gateway'
$Targets = @(
    [pscustomobject]@{ RelativePath = 'runtime_data\validation\issue22_market_capture_20261020_012941\manifest.json'; PriorOffset = 1115; ExpectedSize = 5666; ExpectedSha256 = 'EEBFABF901CAB9E5969C694A6C714D9AE1835408223FC5CCE1FE764E9DAD3C9E' },
    [pscustomobject]@{ RelativePath = 'runtime_data\validation\issue22_market_capture_20261020_014324\manifest.json'; PriorOffset = 1115; ExpectedSize = 5666; ExpectedSha256 = '42FDAFAA3D57E0C6D9297CA58E77584A1AB37403FBB09DF39A6029EE26199DA1' },
    [pscustomobject]@{ RelativePath = 'runtime_data\validation\issue22_market_capture_20261020_014925\manifest.json'; PriorOffset = 1115; ExpectedSize = 5666; ExpectedSha256 = '60BFCAB229B35F69509E9D9BFEB8D31AB43160470D392A10C522470B4BF840ED' },
    [pscustomobject]@{ RelativePath = 'runtime_data\validation\market_snapshot_production_20260928T032259Z\manifest.json'; PriorOffset = 1120; ExpectedSize = 5669; ExpectedSha256 = 'F332465970F5E4447B4599F1A9651E55F8E8C1E791304F5B011DB2FC099473F1' },
    [pscustomobject]@{ RelativePath = 'runtime_data\validation\sector_snapshot_production_20260928T063249Z\manifest.json'; PriorOffset = 1616; ExpectedSize = 12621; ExpectedSha256 = '47100EA1C7DED462C3CD3B1C4D76AD5559B93826D4945C7904C1C2C9BB850080' }
)

function ConvertTo-BoundedEscapedContext {
    param([string]$Text)

    $Builder = New-Object System.Text.StringBuilder
    foreach ($Character in $Text.ToCharArray()) {
        $Code = [int][char]$Character
        if ($Code -eq 13) { [void]$Builder.Append('<CR>') }
        elseif ($Code -eq 10) { [void]$Builder.Append('<LF>') }
        elseif ($Code -eq 9) { [void]$Builder.Append('<TAB>') }
        elseif ($Code -eq 0) { [void]$Builder.Append('<NUL>') }
        elseif ($Code -lt 32 -or $Code -eq 127) { [void]$Builder.Append(('<U+{0:X4}>' -f $Code)) }
        else { [void]$Builder.Append($Character) }
    }
    return $Builder.ToString()
}

$Results = foreach ($Target in $Targets) {
    $Path = Join-Path $RepoRoot $Target.RelativePath

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        [pscustomobject]@{
            path = $Target.RelativePath
            status = 'FILE_NOT_FOUND'
            expected_size_bytes = $Target.ExpectedSize
            expected_sha256 = $Target.ExpectedSha256
            actual_size_bytes = $null
            actual_sha256 = $null
            prior_offset = $Target.PriorOffset
            observed_offset = $null
            error_summary = $null
            context_windows = @()
        }
        continue
    }

    $Item = Get-Item -LiteralPath $Path
    $ActualHash = (Get-FileHash -LiteralPath $Path -Algorithm SHA256 -ErrorAction Stop).Hash

    if ($Item.Length -ne $Target.ExpectedSize -or $ActualHash -ne $Target.ExpectedSha256) {
        [pscustomobject]@{
            path = $Target.RelativePath
            status = 'STOP_CURRENT_FILE_IDENTITY_MISMATCH'
            expected_size_bytes = $Target.ExpectedSize
            expected_sha256 = $Target.ExpectedSha256
            actual_size_bytes = $Item.Length
            actual_sha256 = $ActualHash
            prior_offset = $Target.PriorOffset
            observed_offset = $null
            error_summary = $null
            context_windows = @()
        }
        continue
    }

    if ($Item.Length -gt 65536) {
        [pscustomobject]@{
            path = $Target.RelativePath
            status = 'STOP_FILE_SIZE_LIMIT'
            expected_size_bytes = $Target.ExpectedSize
            expected_sha256 = $Target.ExpectedSha256
            actual_size_bytes = $Item.Length
            actual_sha256 = $ActualHash
            prior_offset = $Target.PriorOffset
            observed_offset = $null
            error_summary = $null
            context_windows = @()
        }
        continue
    }

    # Use the same PowerShell read mode as the original parser check.
    $Raw = Get-Content -LiteralPath $Path -Raw -ErrorAction Stop
    $PostReadHash = (Get-FileHash -LiteralPath $Path -Algorithm SHA256 -ErrorAction Stop).Hash

    if ($PostReadHash -ne $ActualHash) {
        [pscustomobject]@{
            path = $Target.RelativePath
            status = 'STOP_FILE_CHANGED_DURING_READ'
            expected_size_bytes = $Target.ExpectedSize
            actual_size_bytes = $Item.Length
            expected_sha256 = $Target.ExpectedSha256
            initial_sha256 = $ActualHash
            post_read_sha256 = $PostReadHash
            prior_offset = $Target.PriorOffset
            observed_offset = $null
            error_summary = $null
            context_windows = @()
        }
        continue
    }

    $ObservedOffset = $null
    $ErrorSummary = $null
    $ParseStatus = 'JSON_PARSE_PASS'

    try {
        $null = ConvertFrom-Json -InputObject $Raw -ErrorAction Stop
    } catch {
        $ParseStatus = 'JSON_PARSE_FAIL'
        $Message = $_.Exception.Message
        $OffsetMatch = [regex]::Match($Message, '\((\d+)\)')
        if ($OffsetMatch.Success) {
            $ObservedOffset = [int]$OffsetMatch.Groups[1].Value
        }

        $ErrorSummary = [regex]::Replace($Message, ':\s*\{[\s\S]*$', '')
        if ($ErrorSummary.Length -gt 240) {
            $ErrorSummary = $ErrorSummary.Substring(0, 240)
        }
    }

    $Positions = @($Target.PriorOffset)
    if ($null -ne $ObservedOffset -and $ObservedOffset -notin $Positions) {
        $Positions += $ObservedOffset
    }

    $Windows = foreach ($Position in $Positions) {
        foreach ($Mode in @('reported_position_as_zero_based', 'reported_position_as_one_based')) {
            if ($Mode -eq 'reported_position_as_zero_based') {
                $Center = $Position
            } else {
                $Center = $Position - 1
            }
            $Center = [Math]::Max(0, [Math]::Min($Center, $Raw.Length))
            $Start = [Math]::Max(0, $Center - 40)
            $End = [Math]::Min($Raw.Length, $Center + 41)
            $Segment = $Raw.Substring($Start, $End - $Start)
            $Prefix = if ($Center -gt 0) { $Raw.Substring(0, $Center) } else { '' }
            $LineNumber = ([regex]::Matches($Prefix, [string][char]10)).Count + 1
            $LastNewline = $Prefix.LastIndexOf([char]10)
            $ColumnNumber = $Prefix.Length - $LastNewline

            [pscustomobject]@{
                reported_position = $Position
                indexing_assumption = $Mode
                center_index_zero_based = $Center
                line_number_1_based = $LineNumber
                column_number_1_based = $ColumnNumber
                context_start_index_zero_based = $Start
                escaped_context_max_approx_chars = 81
                escaped_context = ConvertTo-BoundedEscapedContext -Text $Segment
            }
        }
    }

    [pscustomobject]@{
        path = $Target.RelativePath
        status = $ParseStatus
        expected_size_bytes = $Target.ExpectedSize
        actual_size_bytes = $Item.Length
        expected_sha256 = $Target.ExpectedSha256
        actual_sha256 = $ActualHash
        post_read_sha256 = $PostReadHash
        file_identity_matches_prior_output = $true
        file_stable_during_read = ($PostReadHash -eq $ActualHash)
        prior_offset = $Target.PriorOffset
        observed_offset = $ObservedOffset
        error_summary = $ErrorSummary
        context_windows = @($Windows)
    }
}

[pscustomobject]@{
    status = 'FIVE_MANIFEST_CONTEXT_DIAGNOSTIC_COMPLETED'
    result_count = @($Results).Count
    results = @($Results)
    files_written = 0
    http_requests = 0
    database_content_access = $false
    process_inspection = $false
    service_lifecycle_actions = 0
    automatic_repair_attempted = $false
} | ConvertTo-Json -Depth 8
~~~

## 4. Output handling and stop conditions

1. Run only after explicit approval of this exact bounded command; use an ordinary PowerShell session, not elevated.
2. Review only the status, sizes/hashes, parser error summary, line/column and escaped context windows. Do not paste entire manifests.
3. If any file is missing, the size/hash differs, a file exceeds 64 KiB, or the command encounters an unexpected error, stop and report that condition. Do not look for substitute files.
4. Do not modify the manifests even if a likely syntax issue is found. Any repair or regeneration requires a separate design/approval.
5. Report whether the issue is a malformed escape, control character, missing delimiter, encoding/parsing incompatibility, or another finding only when the emitted context supports that conclusion. Otherwise report cause unresolved.
6. This command does not establish the old process's loaded module identity or effective runtime config. Even a fully explained JSON syntax error does **not** pass E1 or establish recovery.

## 5. Guardrails

- No HTTP/provider/OAuth calls; the earlier five-GET authorization remains consumed.
- No database content read/copy/dump.
- No process, memory, handle or debugger inspection.
- No settings changes, process manipulation, service start/stop/restart, or local file writes.
- No GitHub Actions; no main change; no PR merge/retarget/state change; no Issue closure.
- Preserve P1–P10, READ_ONLY, execution_enabled=false, orders_authorized=false, capture disabled, and the 300-second freshness ceiling. 600-second cadence remains incompatible; 240 seconds remains unapproved.

## 6. Current adjudication and next stage

- BWU-06B inventory: **COMPLETE WITH WARNINGS**.
- BWU-06B bounded token search: **COMPLETE; 0 matches inside its bounded scope**.
- Five-manifest parser diagnostic: earlier parse failures and hashes recorded; exact cause **NOT YET ESTABLISHED**.
- BWU-06C design: **PREPARED AND STATICALLY REVIEWED**; updated command and guardrails fetched back from the tracking branch.
- BWU-06C local command: **EXECUTED; parse cause unresolved**.
- E1 source identity: **BLOCKED / UNKNOWN**.
- Root cause and recovery: **NOT PROVEN**.
- BWU-07 integrated E1–E12 adjudication: **BLOCKED**.
- BWU-08 final acceptance/handoff and Issue disposition: **NOT READY**.
- Issue #22: **OPEN**.

After this single bounded diagnostic, adjudicate its output and record it. If E1 remains unproven, stop runtime-identity adjudication and propose the smallest separately approved startup-attestation/evidence approach; do not infer proof from file hashes or JSON parse success.


## 7. Static review checkpoint — 2026-10-28 KST

The BWU-06C draft was reviewed on GitHub before any local execution.

- **Scope confirmed:** exactly five hard-coded manifest paths, with expected size/SHA-256 checks, file-size ceiling, bounded context windows, no writes, no HTTP, no database content access, and no process/service inspection.
- **Read-mode consistency hardened:** context inspection now uses PowerShell Get-Content -Raw, matching the earlier parser check rather than .NET ReadAllText, to reduce encoding/read-mode differences when reproducing the parser offset.
- **Read-stability guard added:** the script calculates SHA-256 immediately after reading the file. If the post-read hash differs from the initial hash, it emits STOP_FILE_CHANGED_DURING_READ with no context windows and proceeds to no parser interpretation for that file.
- **Remaining limitation:** this is a static script review, not runtime execution. It cannot establish that any parser position reflects malformed source bytes until the approved bounded command runs. It also cannot pass E1 or prove recovery.
- **Decision:** BWU-06C design is **STATICALLY REVIEWED WITH THE ABOVE HARDENING**. Local execution remains **NOT RUN / NOT AUTHORIZED** pending explicit approval for the exact updated command. If the command is run, it must be the current version fetched from this tracking branch, not a prior copied draft.

No local file or runtime operation was performed during this static review. E1 remains BLOCKED / UNKNOWN; root cause/recovery NOT PROVEN; BWU-07 BLOCKED; BWU-08 NOT READY; Issue #22 OPEN.


## 8. Operator execution result — 2026-10-28 KST

The operator ran the approved bounded command and supplied its JSON output.

- Result: `FIVE_MANIFEST_CONTEXT_DIAGNOSTIC_COMPLETED`; 5 results returned.
- All five files matched the expected byte size and SHA-256 from the prior inventory. Each post-read SHA-256 matched its initial hash; `file_identity_matches_prior_output=true` and `file_stable_during_read=true` for all five.
- All five still return `JSON_PARSE_FAIL` using `ConvertFrom-Json`.
- Reported parser positions remain 1115 (three Issue #22 capture manifests), 1120 (market snapshot manifest), and 1616 (sector snapshot manifest). Reported line/column context: line 31, column 10–11 for the first four; line 65, column 10–11 for the sector manifest.
- Bounded context shows text around a `_msg` key/value and a `row_count` field, but the excerpts do not conclusively identify the offending token or establish whether the parser offset is zero- or one-based. Apparent Korean mojibake alone is not proof of invalid JSON. Exact parse cause remains **UNRESOLVED**.
- Safety counters: `files_written=0`, `http_requests=0`, `database_content_access=false`, `process_inspection=false`, `service_lifecycle_actions=0`, `automatic_repair_attempted=false`.

**Adjudication:** BWU-06C bounded context diagnostic **EXECUTED; parse cause NOT PROVEN**. No file repair or runtime action is justified by this output. This result does not bind PID 4116 and its start time to source/release, loaded modules, or effective configuration. E1 remains **BLOCKED / UNKNOWN**; root cause/recovery **NOT PROVEN**; BWU-07 **BLOCKED**; BWU-08 **NOT READY**; Issue #22 **OPEN**.

**Next step:** record this result and plan the smallest separate read-only follow-up only if a specific bounded question can be stated. Do not repair/regenerate manifests without separate approval. Do not widen into process/service inspection, HTTP/provider/OAuth calls, DB content access, lifecycle actions, or writes. Preserve all existing safety constraints.
