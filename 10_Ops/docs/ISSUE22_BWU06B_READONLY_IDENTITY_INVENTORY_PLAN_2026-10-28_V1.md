# Issue #22 — BWU-06B Read-only Runtime Identity Inventory Plan V1

Date: 2026-10-28 KST  
Repository: cje2142/AI-Kiwoom-Gateway  
Tracking branch: docs/issue22-stepwise-plan-20261026  
Canonical local path: D:\chatgpr\AI-Kiwoom-Gateway  
Issue #22: **OPEN**  
Stage status: **DESIGN PREPARED; EXECUTION APPROVED BUT BLOCKED BY OFFLINE DEVICE; E1 BLOCKED / UNKNOWN**

## 1. Purpose and decision boundary

Prepare one bounded, read-only local inventory for already-retained startup/deployment identity artifacts relevant to recorded PID 4116 and start time 2026-10-28T08:37:30.5997923+00:00. The goal is to determine whether existing artifacts bind the same runtime start to immutable source/release identity, module identity, effective configuration hash and safety flags.

This is a command/design artifact only. It does not authorize or perform local execution, runtime observation, code changes, process lifecycle actions, HTTP requests or database access. The existing five-GET authorization remains consumed. Do not repeat BWU-05G-R collection or re-inspect its saved report directory.

## 2. Approved scope for the proposed one-shot command

- Repository root: D:\chatgpr\AI-Kiwoom-Gateway.
- Search roots: 10_Ops, runtime_data\validation, and existing temporary directories named AI-Kiwoom-Gateway-*, excluding the prior AI-Kiwoom-Gateway-BWU05GR-20261028-195218 packet directory.
- Search is limited to depth 6, candidate filenames matching startup/launcher/deployment/release/attestation/manifest/PID/identity/provenance/runtime/Consumer/bridge/config/capture terms, and JSON/JSONL/text/log/YAML/TOML/XML extensions.
- Safety bounds: at most 120 candidates; hash files no larger than 10 MiB; parse only JSON files no larger than 2 MiB; JSON extraction emits only allowlisted identity/safety fields and bounded values.
- Output is console JSON only. No report file is created. No source, log, settings or evidence file is edited.
- If the candidate count exceeds the limit, stop without hashing any candidate. If access/parse/hash errors occur, report counts/status without emitting raw exception text or file contents.
- Search does not query live processes, inspect memory/handles, attach a debugger, send requests, access database contents or start/stop/restart services.

## 3. Proposed single grouped PowerShell command — NOT RUN

Explicit operator approval for this exact bounded run was received on 2026-10-28. Execution was blocked before launch because the authorized Desktop Commander device DESKTOP-OP59I5G was Offline (last seen 338 hours earlier). The command below has NOT RUN. Once connectivity is restored, run this same approved command from an ordinary PowerShell session on the designated machine, with no elevated privileges; do not alter its scope without a new review.

~~~powershell
$ErrorActionPreference = 'Stop'
$RepoRoot = 'D:\chatgpr\AI-Kiwoom-Gateway'
$TargetPid = 4116
$TargetStartUtc = '2026-10-28T08:37:30.5997923+00:00'
$MaxCandidates = 120
$MaxFileBytes = 10MB
$MaxJsonBytes = 2MB
$MaxDepth = 6
$NamePattern = '(?i)(startup|stdout|stderr|launcher|deploy|release|attest|manifest|pid|identity|provenance|runtime|consumer|bridge|effective.?config|process|ops.?config|capture)'
$Extensions = @('.json','.jsonl','.txt','.log','.yaml','.yml','.toml','.xml')
$AllowedFields = @('pid','process_id','started_at','started_at_utc','start_time','start_time_utc','process_start_time','process_start_utc','source_sha','source_commit','commit_sha','git_sha','release_sha','release_id','module_path','module_paths','effective_config_sha256','effective_config_hash','config_sha256','config_hash','read_only','execution_enabled','orders_authorized','capture_enabled','app_identity','runner_identity','bridge_identity')
$FieldRows = @()
$MetaRows = @()
$EnumerationErrors = @()
$ParseErrors = 0
$HashErrors = 0

$Roots = @((Join-Path $RepoRoot '10_Ops'), (Join-Path $RepoRoot 'runtime_data\validation'))
$TempRoots = @(Get-ChildItem -LiteralPath $env:TEMP -Directory -Filter 'AI-Kiwoom-Gateway-*' -ErrorAction SilentlyContinue -ErrorVariable +EnumerationErrors | Where-Object { $_.FullName -notmatch 'AI-Kiwoom-Gateway-BWU05GR-20261028-195218' })
$Roots += @($TempRoots | ForEach-Object { $_.FullName })
$Candidates = @()

foreach ($Root in ($Roots | Sort-Object -Unique)) {
  if (Test-Path -LiteralPath $Root -PathType Container) {
    $Items = Get-ChildItem -LiteralPath $Root -File -Recurse -Depth $MaxDepth -ErrorAction SilentlyContinue -ErrorVariable +EnumerationErrors
    foreach ($Item in $Items) {
      if ($Item.FullName -match 'AI-Kiwoom-Gateway-BWU05GR-20261028-195218') { continue }
      if (($Extensions -contains $Item.Extension.ToLowerInvariant()) -and ($Item.Name -match $NamePattern)) { $Candidates += $Item.FullName }
    }
  }
}
$Candidates = @($Candidates | Sort-Object -Unique)

if ($Candidates.Count -gt $MaxCandidates) {
  [pscustomobject]@{ status = 'STOP_CANDIDATE_LIMIT_EXCEEDED'; target_pid = $TargetPid; target_start_utc = $TargetStartUtc; candidate_count = $Candidates.Count; candidate_limit = $MaxCandidates; hashing_performed = $false; file_content_written = $false; http_requests = 0; database_content_access = $false; process_inspection = $false; service_lifecycle_actions = 0; enumeration_warning_count = $EnumerationErrors.Count } | ConvertTo-Json -Depth 4
  return
}

function Add-AllowlistedFields {
  param([object]$Node, [string]$FilePath, [int]$Depth = 0)
  if ($null -eq $Node -or $Depth -gt 8) { return }
  if ($Node -is [System.Management.Automation.PSCustomObject]) {
    foreach ($Property in $Node.PSObject.Properties) {
      $Value = $Property.Value
      if ($script:AllowedFields -contains $Property.Name) {
        if ($null -eq $Value) { $ValueText = '<null>' }
        elseif ($Value -is [string] -or $Value -is [ValueType]) { $ValueText = [string]$Value }
        elseif ($Value -is [array]) { $ValueText = (@($Value | ForEach-Object { if ($null -eq $_) { '<null>' } elseif ($_ -is [string] -or $_ -is [ValueType]) { [string]$_ } else { '<item-omitted>' } }) -join ';') }
        else { $ValueText = '<complex-value-omitted>' }
        if ($ValueText.Length -gt 512) { $ValueText = $ValueText.Substring(0,512) + '...[truncated]' }
        $script:FieldRows += [pscustomobject]@{ type = 'allowlisted_identity_field'; file = $FilePath; field = $Property.Name; value = $ValueText }
      }
      if ($Value -is [System.Management.Automation.PSCustomObject] -or $Value -is [array]) { Add-AllowlistedFields -Node $Value -FilePath $FilePath -Depth ($Depth + 1) }
    }
  } elseif ($Node -is [array]) {
    foreach ($Child in $Node) {
      if ($Child -is [System.Management.Automation.PSCustomObject] -or $Child -is [array]) { Add-AllowlistedFields -Node $Child -FilePath $FilePath -Depth ($Depth + 1) }
    }
  }
}

foreach ($Candidate in $Candidates) {
  $Item = Get-Item -LiteralPath $Candidate -ErrorAction SilentlyContinue
  if ($null -eq $Item) { $HashErrors++; continue }
  $HashText = '<skipped_over_10MiB>'
  $HashStatus = 'SKIPPED_SIZE_LIMIT'
  if ($Item.Length -le $MaxFileBytes) {
    try {
      $HashText = (Get-FileHash -LiteralPath $Item.FullName -Algorithm SHA256 -ErrorAction Stop).Hash
      $HashStatus = 'PASS'
    } catch { $HashText = '<hash_error>'; $HashStatus = 'ERROR'; $HashErrors++ }
  }
  $MetaRows += [pscustomobject]@{ type = 'candidate_file'; path = $Item.FullName; size_bytes = $Item.Length; last_write_utc = $Item.LastWriteTimeUtc.ToString('o'); sha256 = $HashText; hash_status = $HashStatus }
  if (($Item.Extension.ToLowerInvariant() -eq '.json') -and ($Item.Length -le $MaxJsonBytes)) {
    try {
      $JsonObject = Get-Content -LiteralPath $Item.FullName -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
      Add-AllowlistedFields -Node $JsonObject -FilePath $Item.FullName
    } catch { $ParseErrors++ }
  }
}

[pscustomobject]@{
  status = if ($EnumerationErrors.Count -gt 0 -or $ParseErrors -gt 0 -or $HashErrors -gt 0) { 'INVENTORY_COMPLETED_WITH_WARNINGS' } else { 'READ_ONLY_INVENTORY_COMPLETED' }
  target_pid = $TargetPid
  target_start_utc = $TargetStartUtc
  search_roots = @($Roots | Sort-Object -Unique)
  max_depth = $MaxDepth
  candidate_count = $Candidates.Count
  candidate_limit = $MaxCandidates
  file_hash_limit_bytes = $MaxFileBytes
  json_parse_limit_bytes = $MaxJsonBytes
  inventory = $MetaRows
  allowlisted_fields = $FieldRows
  enumeration_warning_count = $EnumerationErrors.Count
  parse_error_count = $ParseErrors
  hash_error_count = $HashErrors
  file_content_written = $false
  http_requests = 0
  database_content_access = $false
  process_inspection = $false
  service_lifecycle_actions = 0
} | ConvertTo-Json -Depth 8
~~~

## 4. Output review and hard stop rules

1. Confirm the report states zero HTTP requests, no database content access, no process inspection, no lifecycle actions and no file writes.
2. Review only emitted file metadata/SHA-256 and allowlisted JSON fields. Do not request or paste full logs, settings, credentials or arbitrary configuration.
3. Treat hashes and current file timestamps as inventory metadata, not proof that PID 4116 loaded that exact source/config at startup.
4. A usable artifact must contemporaneously bind the recorded PID/start time to immutable source/release identity, relevant module identity, effective config hash and safety flags. A loose collection of unlinked files does not pass E1.
5. Any missing candidate, missing identity link, access error, parse error or ambiguous field leaves E1 **BLOCKED / UNKNOWN** and recovery **NOT PROVEN**. Do not infer a pass.
6. Do not run a second collection as part of this stage. If the output hits the candidate limit, stop and return to GitHub-only scope design before any different run.
7. Do not change files, settings, services, PR state, branches, Issue state or official P1–P10 rules. Preserve the 300-second freshness ceiling; 600-second cadence remains incompatible and 240 seconds remains unapproved.

## 5. Stage completion criteria

**Design preparation:** COMPLETE when this bounded command and its stop conditions are committed and fetched back.

**Local evidence inventory:** NOT RUN; exact command/scope approved on 2026-10-28, but blocked before launch because the authorized device was offline.

**E1 and recovery:** remain **BLOCKED / UNKNOWN** and **NOT PROVEN** until contemporaneous, linked evidence is actually reviewed. If no valid artifact exists, stop and separately design/review any new startup-attestation approach; this plan does not approve code changes or a process restart.

## 6. Next actions

1. Record this design checkpoint in the work ledger and Issue #22, then fetch the document back.
2. Authorization for this exact command/scope was received on 2026-10-28. The only current blocker is device connectivity; do not broaden the command or treat this approval as permission for HTTP/DB/process/lifecycle operations.
3. After an authorized single run, adjudicate the output, record the result and keep Issue #22 OPEN unless recovery is genuinely proven.


## 7. Actual bounded inventory run — 2026-10-28 KST

The operator ran the previously approved bounded PowerShell inventory from the canonical Windows environment and supplied the console output for review.

- Result: `INVENTORY_COMPLETED_WITH_WARNINGS`; 67 candidates; candidate limit 120; maximum depth 6.
- Directory enumeration warnings: 0; hash errors: 0; JSON parse errors: 5.
- The output reports HTTP requests 0, database content access false, process inspection false, service lifecycle actions 0, and file content written false.
- Existing config files in repository/temp snapshots contain `execution_enabled=false` and `orders_authorized=false`; these are configuration-file observations only and do not prove the live process's effective settings.
- No reviewed allowlisted output links PID 4116 and start time `2026-10-28T08:37:30.5997923+00:00` to source/release identity, loaded module identity, and effective configuration hash. Current file hashes do not prove which bytes the live process loaded.
- The five JSON parse errors have not yet been attributed to specific files; do not silently treat them as irrelevant.

**Adjudication:** inventory execution COMPLETE WITH WARNINGS; runtime identity proof NOT ESTABLISHED; E1 remains BLOCKED / UNKNOWN; recovery remains NOT PROVEN. Issue #22 must remain OPEN. This result authorizes no additional process inspection, HTTP/DB access, settings changes, or lifecycle actions.

## 8. Next bounded step

Prepare a separate, reviewable, read-only command that only inspects existing candidate log/text files for the exact target PID/start-time tokens and reports matching file paths plus matching lines with strict output limits. Before execution, present the exact command and scope for operator approval. Do not inspect processes, query services, issue HTTP requests, access database contents, or write files. First identify which five JSON files failed parsing using the existing inventory metadata if available; do not broaden the search scope by default.


## 9. Bounded token search result — 2026-10-28 KST

The operator ran the separately bounded read-only token search and supplied the console output.

- Status: `BOUNDED_READ_ONLY_SEARCH_COMPLETED`; 67 candidates, limit 120; 0 files skipped over 1 MiB; read-error count 0.
- Token matches for PID token `4116` or the configured start-time token: **0**.
- Five JSON files were reported as parse failures:
  1. `runtime_data/validation/issue22_market_capture_20261020_012941/manifest.json`
  2. `runtime_data/validation/issue22_market_capture_20261020_014324/manifest.json`
  3. `runtime_data/validation/issue22_market_capture_20261020_014925/manifest.json`
  4. `runtime_data/validation/market_snapshot_production_20260928T032259Z/manifest.json`
  5. `runtime_data/validation/sector_snapshot_production_20260928T063249Z/manifest.json`
- Output reports HTTP requests 0, database content access false, process inspection false, service lifecycle actions 0, and file content writes false.

**Interpretation:** no matching token was found within this bounded filename/extension/size/depth scope. This is not proof that no runtime identity evidence exists outside the scope, and it does not link the target PID/start time to a release, loaded module, or effective configuration. The five parse failures are now attributed to paths but their causes are not yet diagnosed.

**Adjudication:** E1 remains BLOCKED / UNKNOWN; recovery NOT PROVEN; Issue #22 remains OPEN. Next proposed step is a bounded read-only diagnostic of the five named manifests to capture parser error messages and limited structural context, followed by a separate review before any broader search or runtime attestation proposal. No process inspection, HTTP/DB access, lifecycle action, or file write is authorized.


## 10. Five-manifest parse diagnostic result — 2026-10-28 KST

The operator ran a separate read-only diagnostic against only the five named manifests and supplied its console output. The diagnostic output reports zero file writes, zero HTTP requests, no database content access, no process inspection, and zero service lifecycle actions.

- All five files exist and are 5,666; 5,666; 5,666; 5,669; and 12,621 bytes, respectively.
- SHA-256 values match the previously recorded bounded inventory:
  - issue22_market_capture_20261020_012941/manifest.json: EEBFABF901CAB9E5969C694A6C714D9AE1835408223FC5CCE1FE764E9DAD3C9E
  - issue22_market_capture_20261020_014324/manifest.json: 42FDAFAA3D57E0C6D9297CA58E77584A1AB37403FBB09DF39A6029EE26199DA1
  - issue22_market_capture_20261020_014925/manifest.json: 60BFCAB229B35F69509E9D9BFEB8D31AB43160470D392A10C522470B4BF840ED
  - market_snapshot_production_20260928T032259Z/manifest.json: F332465970F5E4447B4599F1A9651E55F8E8C1E791304F5B011DB2FC099473F1
  - sector_snapshot_production_20260928T063249Z/manifest.json: 47100EA1C7DED462C3CD3B1C4D76AD5559B93826D4945C7904C1C2C9BB850080
- ConvertFrom-Json failed for all five; reported parser positions are 1115, 1115, 1115, 1120, and 1616. The emitted excerpts do not reveal the exact offending character or establish whether these reported positions are zero-based or one-based.
- No manifest was modified or repaired.

**Adjudication:** the five manifests are not currently usable as valid JSON through the tested parser. The exact syntax/encoding cause remains unresolved. This result does not establish runtime-loaded source/module identity or effective configuration. E1 remains BLOCKED / UNKNOWN; root cause and recovery remain NOT PROVEN; Issue #22 remains OPEN.

**Next:** BWU-06C is a separately scoped design for a bounded read-only context inspection around the reported offsets in these exact five files. Its command is stored in ISSUE22_BWU06C_READONLY_MANIFEST_PARSE_DIAGNOSTIC_PLAN_2026-10-28_V1.md and remains NOT RUN / NOT AUTHORIZED pending explicit approval. Do not fix or regenerate the manifests or expand the five-file scope.
