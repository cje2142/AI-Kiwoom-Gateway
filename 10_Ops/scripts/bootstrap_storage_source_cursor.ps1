[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9a-f]{40}$')]
    [string]$ExpectedHead,
    [switch]$Apply,
    [string]$OwnerApprovalReference
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Bootstrap-only. Default mode is read-only.
# No Raw payload insertion, history recovery, cursor reset, other identity changes,
# Adapter/Consumer restart, Storage Host/SCM action, activation, or live capture.

$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$expectedBranch = 'feat/g1-scm-storage-host-20261208'
$python = 'D:\chatgpr\GatewayRuntime\AI-Kiwoom-Gateway\v0.1\python313\python.exe'
$database = 'D:\chatgpr\GatewayStorage\AI-Kiwoom-Gateway\v0.1\storage_raw.sqlite3'
$metadataHelper = Join-Path $PSScriptRoot 'g5_readonly_db_metadata.py'

$sourceIdentity = '27ed88ff-089b-4a8a-bb0f-0d33c559bfcf/0258505e-c4cf-4e45-92cc-3c7d061bf0a6'
$collectorId = 'kiwoom-openapi-windows-futures'
$initialCursor = [int64]13128
$maxRetainedWindow = [int64]4096
$expectedDatabaseSha256 = '3ac5ca2c9817aca339b7f9e7be7c7ff11749050ff74331312a4e57c6c3fc0a87'
$expectedRawCount = 1153

# Reuse existing G2 evidence by reference; this script does not recreate or re-attest it.
$g2IntegrityEvidence = 'https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-7545820519'
$g2BackupRestoreEvidence = 'https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-7506185694'
$g2BackupSha256 = 'cd2d1678851fdf0dbf37852a86f0880f6e85f7e2b0536620fc432229c5a34818'
$cursorOnlyApproval = 'https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-7801652852'

if ($Apply) {
    if ($OwnerApprovalReference -notmatch '^https://github\.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-[0-9]+$' -or
        $OwnerApprovalReference -ceq $cursorOnlyApproval) {
        throw '-Apply requires a NEW, separately recorded Bootstrap execution approval; cursor-baseline approval is not execution approval.'
    }
}

$gitArgs = @('-c', "safe.directory=$repo", '-C', $repo)
$head = (& git @gitArgs rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $head -cne $ExpectedHead) { throw "Repository HEAD mismatch: $head" }
$branch = (& git @gitArgs branch --show-current).Trim()
if ($LASTEXITCODE -ne 0 -or $branch -cne $expectedBranch) { throw "Unexpected branch: $branch" }
$dirty = & git @gitArgs status --porcelain --untracked-files=all
if ($LASTEXITCODE -ne 0 -or $dirty) { throw 'Repository worktree must be clean at ExpectedHead.' }

foreach ($path in @($python, $database, $metadataHelper)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Required input is missing: $path" }
}
$pythonVersion = (& $python --version 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $pythonVersion -cne 'Python 3.13.15') { throw "Unreviewed Python runtime: $pythonVersion" }
$apswVersion = (& $python -c 'import apsw; print(apsw.apswversion())').Trim()
if ($LASTEXITCODE -ne 0 -or $apswVersion -cne '3.54.1.0') { throw "Unreviewed APSW runtime: $apswVersion" }

function Get-ApprovedAdapterStatus {
    $s = Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18765/status' -TimeoutSec 5
    if ($s.State -cne 'READY' -or $s.Connected -ne $true -or
        $s.RealtimeRegistered -ne $true -or $s.ExecutionEnabled -ne $false) {
        throw 'Adapter is not in the approved READY/read-only state.'
    }
    if ([string]$s.SourceIdentity -cne $sourceIdentity) { throw 'Live Adapter SourceIdentity changed; stop.' }
    if ($null -eq $s.AdapterSequence) { throw 'AdapterSequence is missing.' }
    $seq = [int64]$s.AdapterSequence
    if ($seq -lt $initialCursor -or ($seq - $initialCursor) -gt $maxRetainedWindow) {
        throw 'AdapterSequence is outside the approved cursor/retained-buffer window.'
    }
    return $s
}

function Get-ReadOnlyMetadata {
    $output = & $python $metadataHelper $database $sourceIdentity $collectorId
    if ($LASTEXITCODE -ne 0) { throw "Read-only metadata inspection failed: $LASTEXITCODE" }
    return ($output | ConvertFrom-Json)
}

$adapter = Get-ApprovedAdapterStatus
$metadata = Get-ReadOnlyMetadata
if ($metadata.integrity -cne 'ok' -or $metadata.schema -cne '0.2') {
    throw 'Existing G2 database integrity/schema checks failed.'
}
if ([int]$metadata.raw_count -ne $expectedRawCount) {
    throw "Raw count differs from reviewed G2 baseline: $($metadata.raw_count)"
}
if ([int]$metadata.cursor_count -gt 1) { throw 'Ambiguous exact-identity cursor; refusing.' }

if ([int]$metadata.cursor_count -eq 1) {
    if ([int64]$metadata.cursor -ne $initialCursor) {
        throw 'An exact-identity cursor exists with a different value; no overwrite/reset is allowed.'
    }
    [ordered]@{
        decision='ALREADY_BOOTSTRAPPED_NO_CHANGE'
        source_identity=$sourceIdentity; collector_id=$collectorId; cursor=[int64]$metadata.cursor
        raw_count=[int]$metadata.raw_count; integrity=$metadata.integrity
        writes_performed=$false; database_path=$database
    } | ConvertTo-Json -Depth 4
    return
}

$databaseHash = (Get-FileHash -LiteralPath $database -Algorithm SHA256).Hash.ToLowerInvariant()
if ($databaseHash -cne $expectedDatabaseSha256) { throw 'Pre-Bootstrap DB SHA-256 differs from reviewed G2 baseline.' }

if (-not $Apply) {
    [ordered]@{
        decision='PREFLIGHT_ONLY_BOOTSTRAP_ELIGIBLE'
        source_identity=$sourceIdentity; collector_id=$collectorId
        approved_initial_cursor=$initialCursor; live_adapter_sequence=[int64]$adapter.AdapterSequence
        raw_count=[int]$metadata.raw_count; integrity=$metadata.integrity
        database_sha256=$databaseHash; database_read_only=$true
        raw_payload_read=$false; writes_performed=$false; database_path=$database
        g2_integrity_evidence_reused=$g2IntegrityEvidence
        g2_backup_restore_evidence_reused=$g2BackupRestoreEvidence
        g2_backup_sha256_reference=$g2BackupSha256
        next_step='Separate Bootstrap execution approval is required before -Apply.'
    } | ConvertTo-Json -Depth 4
    return
}

if (-not $PSCmdlet.ShouldProcess($database, "Insert only cursor $initialCursor for the approved SourceIdentity")) { return }
$null = Get-ApprovedAdapterStatus
if ((Get-FileHash -LiteralPath $database -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expectedDatabaseSha256) {
    throw 'Database changed after preflight; refusing Bootstrap.'
}

$pythonWrite = @'
import datetime
import sys
import apsw

database, source_identity, collector_id, initial_text = sys.argv[1:]
initial_sequence = int(initial_text)
connection = apsw.Connection(database, flags=apsw.SQLITE_OPEN_READWRITE)
try:
    connection.execute("BEGIN IMMEDIATE")
    rows = list(connection.execute(
        "SELECT last_adapter_sequence FROM source_cursor_checkpoint "
        "WHERE source_identity=? AND collector_id=?",
        (source_identity, collector_id),
    ))
    if rows:
        if len(rows) != 1 or int(rows[0][0]) != initial_sequence:
            raise RuntimeError("existing cursor differs; refusing overwrite")
        connection.execute("ROLLBACK")
        print("ALREADY_BOOTSTRAPPED_NO_CHANGE")
    else:
        connection.execute(
            "INSERT INTO source_cursor_checkpoint "
            "(source_identity, collector_id, last_adapter_sequence, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (source_identity, collector_id, initial_sequence,
             datetime.datetime.now(datetime.timezone.utc).isoformat()),
        )
        check = list(connection.execute(
            "SELECT last_adapter_sequence FROM source_cursor_checkpoint "
            "WHERE source_identity=? AND collector_id=?",
            (source_identity, collector_id),
        ))
        if len(check) != 1 or int(check[0][0]) != initial_sequence:
            raise RuntimeError("cursor read-back mismatch")
        connection.execute("COMMIT")
        print("BOOTSTRAP_INSERTED_AND_READ_BACK")
except Exception:
    try:
        connection.execute("ROLLBACK")
    except Exception:
        pass
    raise
finally:
    connection.close()
'@

$writeResult = & $python -c $pythonWrite $database $sourceIdentity $collectorId ([string]$initialCursor)
if ($LASTEXITCODE -ne 0) { throw "Bootstrap write failed: $writeResult" }

$verified = Get-ReadOnlyMetadata
if ($verified.integrity -cne 'ok' -or $verified.schema -cne '0.2' -or
    [int]$verified.raw_count -ne $expectedRawCount -or
    [int]$verified.cursor_count -ne 1 -or [int64]$verified.cursor -ne $initialCursor) {
    throw 'Post-write read-only verification failed.'
}
[ordered]@{
    decision=$writeResult.Trim(); source_identity=$sourceIdentity; collector_id=$collectorId
    cursor=[int64]$verified.cursor; raw_count=[int]$verified.raw_count
    integrity=$verified.integrity; writes_performed=($writeResult.Trim() -eq 'BOOTSTRAP_INSERTED_AND_READ_BACK')
    database_path=$database
    next_step='Rerun existing manage_storage_ingestion_host.ps1 PREFLIGHT only; do not use -Apply.'
} | ConvertTo-Json -Depth 4
