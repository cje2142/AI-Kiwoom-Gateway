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

# Bootstrap-only boundary:
# - No Raw payload insertion or historical quote retrieval.
# - No cursor reset/overwrite, other identity changes, service/SCM action,
#   Adapter/Consumer restart, activation, or live-capture start.
# - Default mode is read-only. -Apply is a separate, explicit DB-write step.

$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$expectedBranch = 'feat/g1-scm-storage-host-20261208'
$python = 'D:\chatgpr\GatewayRuntime\AI-Kiwoom-Gateway\v0.1\python313\python.exe'
$database = 'D:\chatgpr\GatewayStorage\AI-Kiwoom-Gateway\v0.1\storage_raw.sqlite3'
$metadataHelper = Join-Path $PSScriptRoot 'g5_readonly_db_metadata.py'

$sourceInstallationId = '27ed88ff-089b-4a8a-bb0f-0d33c559bfcf'
$streamEpochId = '0258505e-c4cf-4e45-92cc-3c7d061bf0a6'
$sourceIdentity = "$sourceInstallationId/$streamEpochId"
$collectorId = 'kiwoom-openapi-windows-futures'
$initialCursor = [int64]13128
$maxRetainedSequenceWindow = [int64]4096

# Reused G2 evidence references. These are references, not fresh attestations.
$g2IntegrityEvidence = 'https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-7545820519'
$g2BackupRestoreEvidence = 'https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-7506185694'
$g2BackupSha256 = 'cd2d1678851fdf0dbf37852a86f0880f6e85f7e2b0536620fc432229c5a34818'
$expectedPreBootstrapDatabaseSha256 = '3ac5ca2c9817aca339b7f9e7be7c7ff11749050ff74331312a4e57c6c3fc0a87'
$expectedRawCount = 1153

if ($Apply) {
    if ($OwnerApprovalReference -notmatch '^https://github\\.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-[0-9]+

$gitArgs = @('-c', "safe.directory=$repo", '-C', $repo)
$head = (& git @gitArgs rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $head -cne $ExpectedHead) {
    throw "Repository HEAD mismatch: $head"
}
$branch = (& git @gitArgs branch --show-current).Trim()
if ($LASTEXITCODE -ne 0 -or $branch -cne $expectedBranch) {
    throw "Unexpected branch: $branch"
}
$dirty = & git @gitArgs status --porcelain --untracked-files=all
if ($LASTEXITCODE -ne 0 -or $dirty) {
    throw 'Repository worktree must be clean at ExpectedHead.'
}

foreach ($path in @($python, $database, $metadataHelper)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required reviewed input is missing: $path"
    }
}
$pythonVersion = (& $python --version 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $pythonVersion -cne 'Python 3.13.15') {
    throw "Unreviewed Python runtime: $pythonVersion"
}
$runtimeVersions = (& $python -c 'import apsw; print(apsw.apswversion())').Trim()
if ($LASTEXITCODE -ne 0 -or $runtimeVersions -cne '3.54.1.0') {
    throw "Unreviewed APSW runtime: $runtimeVersions"
}

function Get-AdapterStatus {
    $status = Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18765/status' -TimeoutSec 5
    if ($status.State -cne 'READY' -or $status.Connected -ne $true -or
        $status.RealtimeRegistered -ne $true -or $status.ExecutionEnabled -ne $false) {
        throw 'Adapter must remain READY, connected, realtime-registered, and execution-disabled.'
    }
    if ([string]$status.SourceIdentity -cne $sourceIdentity) {
        throw 'Live Adapter SourceIdentity differs from the specifically approved identity.'
    }
    if ($null -eq $status.AdapterSequence) {
        throw 'Adapter status omitted AdapterSequence.'
    }
    $sequence = [int64]$status.AdapterSequence
    if ($sequence -lt $initialCursor -or
        ($sequence - $initialCursor) -gt $maxRetainedSequenceWindow) {
        throw 'AdapterSequence is outside the approved 13128-to-4096-retained-window admission range.'
    }
    return $status
}

function Get-DatabaseMetadata {
    $output = & $python $metadataHelper $database $sourceIdentity $collectorId
    if ($LASTEXITCODE -ne 0) {
        throw "Read-only database metadata inspection failed: $LASTEXITCODE"
    }
    return ($output | ConvertFrom-Json)
}

$adapter = Get-AdapterStatus
$metadata = Get-DatabaseMetadata

if ($metadata.integrity -cne 'ok' -or $metadata.schema -cne '0.2') {
    throw 'Existing G2 database integrity/schema evidence does not pass.'
}
if ([int]$metadata.raw_count -ne $expectedRawCount) {
    throw "Raw row count differs from the reviewed G2 baseline: $($metadata.raw_count)"
}
if ([int]$metadata.cursor_count -gt 1) {
    throw 'Ambiguous exact-identity cursor rows; refusing to continue.'
}
if ([int]$metadata.cursor_count -eq 1) {
    if ([int64]$metadata.cursor -ne $initialCursor) {
        throw 'An exact-identity cursor already exists with a different value; it will not be changed.'
    }
    [ordered]@{
        decision = 'ALREADY_BOOTSTRAPPED_NO_CHANGE'
        source_identity = $sourceIdentity
        collector_id = $collectorId
        cursor = [int64]$metadata.cursor
        raw_count = [int]$metadata.raw_count
        integrity = $metadata.integrity
        writes_performed = $false
        database_path = $database
        g2_integrity_evidence_reused = $g2IntegrityEvidence
        g2_backup_restore_evidence_reused = $g2BackupRestoreEvidence
        g2_backup_sha256_reference = $g2BackupSha256
    } | ConvertTo-Json -Depth 4
    return
}

if ((Get-FileHash -LiteralPath $database -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expectedPreBootstrapDatabaseSha256) {
    throw 'Database SHA-256 differs from the reviewed pre-Bootstrap G2 baseline.'
}

if (-not $Apply) {
    [ordered]@{
        decision = 'PREFLIGHT_ONLY_BOOTSTRAP_ELIGIBLE'
        source_identity = $sourceIdentity
        collector_id = $collectorId
        approved_initial_cursor = $initialCursor
        live_adapter_sequence = [int64]$adapter.AdapterSequence
        raw_count = [int]$metadata.raw_count
        integrity = $metadata.integrity
        database_sha256 = $expectedPreBootstrapDatabaseSha256
        writes_performed = $false
        database_read_only = $true
        raw_payload_read = $false
        database_path = $database
        g2_integrity_evidence_reused = $g2IntegrityEvidence
        g2_backup_restore_evidence_reused = $g2BackupRestoreEvidence
        g2_backup_sha256_reference = $g2BackupSha256
        next_step = 'A separate owner approval is required before rerunning this script with -Apply.'
    } | ConvertTo-Json -Depth 4
    return
}

if (-not $PSCmdlet.ShouldProcess($database, "Create only cursor $initialCursor for the approved SourceIdentity")) {
    return
}

# Re-sample immediately before the write; do not proceed if identity/window moved.
$adapterBeforeWrite = Get-AdapterStatus
if ([int64]$adapterBeforeWrite.AdapterSequence -lt $initialCursor) {
    throw 'AdapterSequence moved behind the approved initial cursor.'
}
if ((Get-FileHash -LiteralPath $database -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expectedPreBootstrapDatabaseSha256) {
    throw 'Database changed after preflight; refusing the Bootstrap write.'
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
    existing = list(connection.execute(
        "SELECT last_adapter_sequence FROM source_cursor_checkpoint "
        "WHERE source_identity=? AND collector_id=?",
        (source_identity, collector_id),
    ))
    if existing:
        if len(existing) != 1 or int(existing[0][0]) != initial_sequence:
            raise RuntimeError("cursor exists with a different or ambiguous value; no overwrite")
        connection.execute("ROLLBACK")
        print("ALREADY_BOOTSTRAPPED_NO_CHANGE")
    else:
        connection.execute(
            "INSERT INTO source_cursor_checkpoint "
            "(source_identity, collector_id, last_adapter_sequence, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (
                source_identity,
                collector_id,
                initial_sequence,
                datetime.datetime.now(datetime.timezone.utc).isoformat(),
            ),
        )
        readback = list(connection.execute(
            "SELECT last_adapter_sequence FROM source_cursor_checkpoint "
            "WHERE source_identity=? AND collector_id=?",
            (source_identity, collector_id),
        ))
        if len(readback) != 1 or int(readback[0][0]) != initial_sequence:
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
if ($LASTEXITCODE -ne 0) {
    throw "Bootstrap write failed: $writeResult"
}
$verified = Get-DatabaseMetadata
if ($verified.integrity -cne 'ok' -or $verified.schema -cne '0.2' -or
    [int]$verified.raw_count -ne $expectedRawCount -or
    [int]$verified.cursor_count -ne 1 -or
    [int64]$verified.cursor -ne $initialCursor) {
    throw 'Post-write read-only verification failed.'
}

[ordered]@{
    decision = $writeResult.Trim()
    source_identity = $sourceIdentity
    collector_id = $collectorId
    cursor = [int64]$verified.cursor
    raw_count_before_and_after = [int]$verified.raw_count
    integrity_after_write = $verified.integrity
    writes_performed = ($writeResult.Trim() -eq 'BOOTSTRAP_INSERTED_AND_READ_BACK')
    database_path = $database
    next_step = 'Rerun the existing manage_storage_ingestion_host.ps1 PREFLIGHT only; do not use -Apply.'
} | ConvertTo-Json -Depth 4
 -or
        $OwnerApprovalReference -ceq 'https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-7801652852') {
        throw '-Apply requires a NEW, separately recorded Bootstrap execution approval comment; the cursor-baseline approval is not execution approval.'
    }
}

$gitArgs = @('-c', "safe.directory=$repo", '-C', $repo)
$head = (& git @gitArgs rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $head -cne $ExpectedHead) {
    throw "Repository HEAD mismatch: $head"
}
$branch = (& git @gitArgs branch --show-current).Trim()
if ($LASTEXITCODE -ne 0 -or $branch -cne $expectedBranch) {
    throw "Unexpected branch: $branch"
}
$dirty = & git @gitArgs status --porcelain --untracked-files=all
if ($LASTEXITCODE -ne 0 -or $dirty) {
    throw 'Repository worktree must be clean at ExpectedHead.'
}

foreach ($path in @($python, $database, $metadataHelper)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required reviewed input is missing: $path"
    }
}
$pythonVersion = (& $python --version 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $pythonVersion -cne 'Python 3.13.15') {
    throw "Unreviewed Python runtime: $pythonVersion"
}
$runtimeVersions = (& $python -c 'import apsw; print(apsw.apswversion())').Trim()
if ($LASTEXITCODE -ne 0 -or $runtimeVersions -cne '3.54.1.0') {
    throw "Unreviewed APSW runtime: $runtimeVersions"
}

function Get-AdapterStatus {
    $status = Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18765/status' -TimeoutSec 5
    if ($status.State -cne 'READY' -or $status.Connected -ne $true -or
        $status.RealtimeRegistered -ne $true -or $status.ExecutionEnabled -ne $false) {
        throw 'Adapter must remain READY, connected, realtime-registered, and execution-disabled.'
    }
    if ([string]$status.SourceIdentity -cne $sourceIdentity) {
        throw 'Live Adapter SourceIdentity differs from the specifically approved identity.'
    }
    if ($null -eq $status.AdapterSequence) {
        throw 'Adapter status omitted AdapterSequence.'
    }
    $sequence = [int64]$status.AdapterSequence
    if ($sequence -lt $initialCursor -or
        ($sequence - $initialCursor) -gt $maxRetainedSequenceWindow) {
        throw 'AdapterSequence is outside the approved 13128-to-4096-retained-window admission range.'
    }
    return $status
}

function Get-DatabaseMetadata {
    $output = & $python $metadataHelper $database $sourceIdentity $collectorId
    if ($LASTEXITCODE -ne 0) {
        throw "Read-only database metadata inspection failed: $LASTEXITCODE"
    }
    return ($output | ConvertFrom-Json)
}

$adapter = Get-AdapterStatus
$metadata = Get-DatabaseMetadata

if ($metadata.integrity -cne 'ok' -or $metadata.schema -cne '0.2') {
    throw 'Existing G2 database integrity/schema evidence does not pass.'
}
if ([int]$metadata.raw_count -ne $expectedRawCount) {
    throw "Raw row count differs from the reviewed G2 baseline: $($metadata.raw_count)"
}
if ([int]$metadata.cursor_count -gt 1) {
    throw 'Ambiguous exact-identity cursor rows; refusing to continue.'
}
if ([int]$metadata.cursor_count -eq 1) {
    if ([int64]$metadata.cursor -ne $initialCursor) {
        throw 'An exact-identity cursor already exists with a different value; it will not be changed.'
    }
    [ordered]@{
        decision = 'ALREADY_BOOTSTRAPPED_NO_CHANGE'
        source_identity = $sourceIdentity
        collector_id = $collectorId
        cursor = [int64]$metadata.cursor
        raw_count = [int]$metadata.raw_count
        integrity = $metadata.integrity
        writes_performed = $false
        database_path = $database
        g2_integrity_evidence_reused = $g2IntegrityEvidence
        g2_backup_restore_evidence_reused = $g2BackupRestoreEvidence
        g2_backup_sha256_reference = $g2BackupSha256
    } | ConvertTo-Json -Depth 4
    return
}

if ((Get-FileHash -LiteralPath $database -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expectedPreBootstrapDatabaseSha256) {
    throw 'Database SHA-256 differs from the reviewed pre-Bootstrap G2 baseline.'
}

if (-not $Apply) {
    [ordered]@{
        decision = 'PREFLIGHT_ONLY_BOOTSTRAP_ELIGIBLE'
        source_identity = $sourceIdentity
        collector_id = $collectorId
        approved_initial_cursor = $initialCursor
        live_adapter_sequence = [int64]$adapter.AdapterSequence
        raw_count = [int]$metadata.raw_count
        integrity = $metadata.integrity
        database_sha256 = $expectedPreBootstrapDatabaseSha256
        writes_performed = $false
        database_read_only = $true
        raw_payload_read = $false
        database_path = $database
        g2_integrity_evidence_reused = $g2IntegrityEvidence
        g2_backup_restore_evidence_reused = $g2BackupRestoreEvidence
        g2_backup_sha256_reference = $g2BackupSha256
        next_step = 'A separate owner approval is required before rerunning this script with -Apply.'
    } | ConvertTo-Json -Depth 4
    return
}

if (-not $PSCmdlet.ShouldProcess($database, "Create only cursor $initialCursor for the approved SourceIdentity")) {
    return
}

# Re-sample immediately before the write; do not proceed if identity/window moved.
$adapterBeforeWrite = Get-AdapterStatus
if ([int64]$adapterBeforeWrite.AdapterSequence -lt $initialCursor) {
    throw 'AdapterSequence moved behind the approved initial cursor.'
}
if ((Get-FileHash -LiteralPath $database -Algorithm SHA256).Hash.ToLowerInvariant() -cne $expectedPreBootstrapDatabaseSha256) {
    throw 'Database changed after preflight; refusing the Bootstrap write.'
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
    existing = list(connection.execute(
        "SELECT last_adapter_sequence FROM source_cursor_checkpoint "
        "WHERE source_identity=? AND collector_id=?",
        (source_identity, collector_id),
    ))
    if existing:
        if len(existing) != 1 or int(existing[0][0]) != initial_sequence:
            raise RuntimeError("cursor exists with a different or ambiguous value; no overwrite")
        connection.execute("ROLLBACK")
        print("ALREADY_BOOTSTRAPPED_NO_CHANGE")
    else:
        connection.execute(
            "INSERT INTO source_cursor_checkpoint "
            "(source_identity, collector_id, last_adapter_sequence, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (
                source_identity,
                collector_id,
                initial_sequence,
                datetime.datetime.now(datetime.timezone.utc).isoformat(),
            ),
        )
        readback = list(connection.execute(
            "SELECT last_adapter_sequence FROM source_cursor_checkpoint "
            "WHERE source_identity=? AND collector_id=?",
            (source_identity, collector_id),
        ))
        if len(readback) != 1 or int(readback[0][0]) != initial_sequence:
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
if ($LASTEXITCODE -ne 0) {
    throw "Bootstrap write failed: $writeResult"
}
$verified = Get-DatabaseMetadata
if ($verified.integrity -cne 'ok' -or $verified.schema -cne '0.2' -or
    [int]$verified.raw_count -ne $expectedRawCount -or
    [int]$verified.cursor_count -ne 1 -or
    [int64]$verified.cursor -ne $initialCursor) {
    throw 'Post-write read-only verification failed.'
}

[ordered]@{
    decision = $writeResult.Trim()
    source_identity = $sourceIdentity
    collector_id = $collectorId
    cursor = [int64]$verified.cursor
    raw_count_before_and_after = [int]$verified.raw_count
    integrity_after_write = $verified.integrity
    writes_performed = ($writeResult.Trim() -eq 'BOOTSTRAP_INSERTED_AND_READ_BACK')
    database_path = $database
    next_step = 'Rerun the existing manage_storage_ingestion_host.ps1 PREFLIGHT only; do not use -Apply.'
} | ConvertTo-Json -Depth 4
