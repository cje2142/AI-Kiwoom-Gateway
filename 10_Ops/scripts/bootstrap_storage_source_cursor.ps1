[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9a-f]{40}$')]
    [string]$ExpectedHead,
    [switch]$Apply
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Bootstrap-only. Default mode is read-only.
# No Raw payload insertion, history recovery, cursor reset, other identity changes,
# Adapter/Consumer restart, Storage Host/SCM action, activation, or live capture.

$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$expectedBranch = 'feat/g1-personal-minimum-20261223'
$python = 'D:\chatgpr\GatewayRuntime\AI-Kiwoom-Gateway\v0.1\python313\python.exe'
$database = 'D:\chatgpr\GatewayStorage\AI-Kiwoom-Gateway\v0.1\storage_raw.sqlite3'
$metadataHelper = Join-Path $PSScriptRoot 'g5_readonly_db_metadata.py'

$collectorId = 'kiwoom-openapi-windows-futures'
$identityPath = Join-Path $env:LOCALAPPDATA 'AI-Kiwoom-Gateway\operator-identity\source-installation-id.json'
$serviceName = 'AIKiwoomStorageHost'
$maxRetainedWindow = [int64]4096

# Reuse existing G2 evidence by reference; this script does not recreate or re-attest it.
$g2IntegrityEvidence = 'https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-7545820519'
$g2BackupRestoreEvidence = 'https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-7506185694'
$g2BackupSha256 = 'cd2d1678851fdf0dbf37852a86f0880f6e85f7e2b0536620fc432229c5a34818'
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

function Get-OperatorInstallationId {
    if (-not (Test-Path -LiteralPath $identityPath -PathType Leaf)) {
        throw 'Existing Owner IdentityFile is missing; refusing Bootstrap.'
    }
    try {
        $identity = Get-Content -LiteralPath $identityPath -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
    } catch {
        throw 'Existing Owner IdentityFile is invalid JSON; refusing Bootstrap.'
    }
    if ([string]$identity.schema_version -cne '1.0' -or
        [string]$identity.purpose -cne 'AI-Kiwoom-Gateway Adapter SourceInstallationId' -or
        [string]$identity.fingerprint_algorithm -cne 'SHA-256' -or
        [string]$identity.status -cne 'PROVISIONED_NOT_APPLIED') {
        throw 'Owner IdentityFile schema/purpose/algorithm/status is invalid.'
    }
    $value = [string]$identity.source_installation_id
    $guid = [guid]::Empty
    if (-not [guid]::TryParse($value, [ref]$guid) -or
        $guid -eq [guid]::Empty -or
        $value -cne $guid.ToString('D').ToLowerInvariant()) {
        throw 'Owner IdentityFile SourceInstallationId is not a canonical GUID.'
    }
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $fingerprint = ([BitConverter]::ToString(
            $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($value))
        )).Replace('-', '')
    } finally { $sha.Dispose() }
    if ($fingerprint -cne [string]$identity.source_installation_id_sha256) {
        throw 'Owner IdentityFile fingerprint mismatch.'
    }
    return $guid.ToString('D').ToLowerInvariant()
}

function Get-ApprovedAdapterStatus {
    $s = Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18765/status' -TimeoutSec 5
    if ($s.State -cne 'READY' -or $s.Connected -ne $true -or
        $s.RealtimeRegistered -ne $true -or $s.ExecutionEnabled -ne $false) {
        throw 'Adapter is not in the approved READY/read-only state.'
    }
    $installationId = Get-OperatorInstallationId
    if ([string]$s.SourceInstallationId -cne $installationId) {
        throw 'Adapter SourceInstallationId does not match the Owner IdentityFile.'
    }
    $epoch = [guid]::Empty
    if (-not [guid]::TryParse([string]$s.StreamEpochId, [ref]$epoch) -or $epoch -eq [guid]::Empty) {
        throw 'Adapter StreamEpochId is missing or invalid.'
    }
    $expectedIdentity = $installationId + '/' + $epoch.ToString('D').ToLowerInvariant()
    if ([string]$s.SourceIdentity -cne $expectedIdentity) {
        throw 'Adapter SourceIdentity does not match its InstallationId/StreamEpochId pair.'
    }
    if ($null -eq $s.AdapterSequence) { throw 'AdapterSequence is missing.' }
    $seq = [int64]$s.AdapterSequence
    if ($seq -lt 0) {
        throw 'AdapterSequence must be non-negative.'
    }
    return $s
}

function Assert-HostServiceStopped {
    $service = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
    if ($service -and $service.Status -ne [System.ServiceProcess.ServiceControllerStatus]::Stopped) {
        throw "Storage Host must be Stopped before Bootstrap (state=$($service.Status))."
    }
}

function Assert-CompleteRetainedEpoch([long]$ExpectedSequence, [string]$SourceIdentity) {
    $after = [long]0
    $observed = [long]0
    while ($after -lt $ExpectedSequence) {
        $remaining = $ExpectedSequence - $after
        $limit = [int][Math]::Min([long]1000, $remaining)
        $uri = "http://127.0.0.1:18765/futures/realtime/events?after_sequence=$after&limit=$limit"
        $batch = Invoke-RestMethod -Method Get -Uri $uri -TimeoutSec 5
        if ([string]$batch.source_identity -cne $SourceIdentity -or $batch.overflow_detected -ne $false) {
            throw 'Adapter event source changed or overflow was detected; Bootstrap refused.'
        }
        $events = @($batch.events)
        if ([int]$batch.after_sequence -ne $after -or
            [int]$batch.event_count -ne $events.Count -or
            $events.Count -eq 0 -or $events.Count -gt $limit) {
            throw 'Adapter retained event page is inconsistent; Bootstrap refused.'
        }
        foreach ($event in $events) {
            $sequence = [long]$event.AdapterSequence
            if ($sequence -ne ($after + 1) -or $sequence -gt $ExpectedSequence) {
                throw 'Adapter retained event sequence does not start at zero or is not contiguous.'
            }
            if ([string]$event.SourceIdentity -cne $SourceIdentity -or $event.ExecutionEnabled -ne $false) {
                throw 'Retained event identity or execution flag mismatch; Bootstrap refused.'
            }
            $after = $sequence
            $observed++
            if ($observed -gt $maxRetainedWindow) {
                throw 'Adapter retained event count exceeds 4096; Bootstrap refused.'
            }
        }
    }
    if ($after -ne $ExpectedSequence -or $observed -ne $ExpectedSequence) {
        throw 'Adapter event buffer does not prove a complete epoch starting at sequence zero.'
    }
}

function Get-ReadOnlyMetadata {
    $output = & $python $metadataHelper $database $sourceIdentity $collectorId
    if ($LASTEXITCODE -ne 0) { throw "Read-only metadata inspection failed: $LASTEXITCODE" }
    return ($output | ConvertFrom-Json)
}

function Assert-AdapterEpochCurrent([string]$ExpectedSourceIdentity) {
    $current = Get-ApprovedAdapterStatus
    if ([string]$current.SourceIdentity -cne $ExpectedSourceIdentity) {
        throw 'Adapter StreamEpoch changed during Bootstrap; refusing to continue.'
    }
    if ([long]$current.AdapterSequence -gt $maxRetainedWindow) {
        throw 'Adapter sequence exceeded the 4096 retained-event limit; refusing Bootstrap.'
    }
    return $current
}

Assert-HostServiceStopped
$adapter = Get-ApprovedAdapterStatus
$sourceIdentity = [string]$adapter.SourceIdentity
$initialCursor = [int64]0
$metadata = Get-ReadOnlyMetadata
if ($metadata.integrity -cne 'ok' -or $metadata.schema -cne '0.2') {
    throw 'Existing G2 database integrity/schema checks failed.'
}
if ([int]$metadata.cursor_count -gt 1) { throw 'Ambiguous exact-identity cursor; refusing.' }

# An exact SourceIdentity/CollectorId cursor is authoritative, whatever its
# current non-negative value. Preserve it and do not require the old epoch
# event buffer to remain available once durable progress already exists.
if ([int]$metadata.cursor_count -eq 1) {
    if ($null -eq $metadata.cursor -or [int64]$metadata.cursor -lt 0) {
        throw 'Existing exact-identity cursor is missing or invalid; refusing.'
    }
    if ([long]$adapter.AdapterSequence -lt [int64]$metadata.cursor) {
        throw 'AdapterSequence is behind the existing durable cursor; refusing Bootstrap.'
    }
    [ordered]@{
        decision='ALREADY_BOOTSTRAPPED_NO_CHANGE'
        source_identity_verified=$true; collector_id=$collectorId
        cursor=[int64]$metadata.cursor
        live_adapter_sequence=[long]$adapter.AdapterSequence
        raw_count_before=[int]$metadata.raw_count; integrity=$metadata.integrity
        writes_performed=$false; database_path=$database
    } | ConvertTo-Json -Depth 4
    return
}

if ([long]$adapter.AdapterSequence -gt $maxRetainedWindow) {
    throw 'New Epoch has exceeded the 4096 retained event window; Bootstrap refused.'
}
if ([long]$adapter.AdapterSequence -gt 0) {
    Assert-CompleteRetainedEpoch -ExpectedSequence ([long]$adapter.AdapterSequence) -SourceIdentity $sourceIdentity
}

if (-not $Apply) {
    [ordered]@{
        decision='PREFLIGHT_ONLY_BOOTSTRAP_ELIGIBLE'
        source_identity_verified=$true; collector_id=$collectorId
        approved_initial_cursor=0; live_adapter_sequence=[long]$adapter.AdapterSequence
        retained_epoch_verified=$true; raw_count_before=[int]$metadata.raw_count
        integrity=$metadata.integrity; schema=$metadata.schema
        database_read_only=$true; raw_payload_read=$false; writes_performed=$false
        database_path=$database
        g2_integrity_evidence_reused=$g2IntegrityEvidence
        g2_backup_restore_evidence_reused=$g2BackupRestoreEvidence
        g2_backup_sha256_reference=$g2BackupSha256
        next_step='Review this Preflight. Owner may then run the same command with -Apply.'
    } | ConvertTo-Json -Depth 4
    return
}

# Require the pinned interpreter to resolve the reviewed Core package without
# mutating PYTHONPATH, site configuration, or the shared embedded runtime.
$leaseImportCheck = & $python -c 'from ai_kiwoom_gateway.storage.writer_admission_lease import WindowsStorageWriterAdmissionLease; print("WRITER_LEASE_IMPORT_OK")' 2>&1
if ($LASTEXITCODE -ne 0 -or ($leaseImportCheck | Out-String).Trim() -cne 'WRITER_LEASE_IMPORT_OK') {
    throw 'Pinned Python runtime cannot import the reviewed Writer Admission Lease; refusing Bootstrap before any DB write.'
}

if (-not $PSCmdlet.ShouldProcess($database, "Insert only cursor 0 for the verified current StreamEpoch")) { return }
Assert-HostServiceStopped
$adapterBeforeWrite = Assert-AdapterEpochCurrent -ExpectedSourceIdentity $sourceIdentity
Assert-CompleteRetainedEpoch -ExpectedSequence ([long]$adapterBeforeWrite.AdapterSequence) -SourceIdentity $sourceIdentity
$metadataBefore = Get-ReadOnlyMetadata
if ($metadataBefore.integrity -cne 'ok' -or $metadataBefore.schema -cne '0.2' -or
    [int]$metadataBefore.cursor_count -ne 0 -or
    [int]$metadataBefore.raw_count -ne [int]$metadata.raw_count) {
    throw 'DB integrity/schema/cursor or Raw metadata changed after Preflight; refusing Bootstrap.'
}
$adapterImmediatelyBeforeWrite = Assert-AdapterEpochCurrent -ExpectedSourceIdentity $sourceIdentity
if ([long]$adapterImmediatelyBeforeWrite.AdapterSequence -gt [long]$adapterBeforeWrite.AdapterSequence) {
    Assert-CompleteRetainedEpoch -ExpectedSequence ([long]$adapterImmediatelyBeforeWrite.AdapterSequence) -SourceIdentity $sourceIdentity
}

$pythonWrite = @'
import datetime
import sys
import apsw

from ai_kiwoom_gateway.storage.writer_admission_lease import WindowsStorageWriterAdmissionLease

database, source_identity, collector_id, initial_text = sys.argv[1:]
initial_sequence = int(initial_text)
lease = WindowsStorageWriterAdmissionLease(database).acquire()
connection = None
connection_closed = False
try:
    connection = apsw.Connection(database, flags=apsw.SQLITE_OPEN_READWRITE)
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
    if connection is not None:
        try:
            connection.execute("ROLLBACK")
        except Exception:
            pass
    raise
finally:
    close_succeeded = connection is None
    if connection is not None:
        try:
            connection.close()
            close_succeeded = True
        except Exception as close_error:
            # Keep the admission handle alive until process exit. Never release
            # it while a possibly-open SQLite connection remains.
            raise RuntimeError(
                "SQLite connection close failed; writer admission lease retained"
            ) from close_error
    if close_succeeded:
        lease.release()
'@@

$writeResult = & $python -c $pythonWrite $database $sourceIdentity $collectorId '0'
if ($LASTEXITCODE -ne 0) { throw "Bootstrap write failed: $writeResult" }

$verified = Get-ReadOnlyMetadata
if ($verified.integrity -cne 'ok' -or $verified.schema -cne '0.2' -or
    [int]$verified.raw_count -ne [int]$metadata.raw_count -or
    [int]$verified.cursor_count -ne 1 -or [int64]$verified.cursor -ne $initialCursor) {
    throw 'Post-write read-only verification failed.'
}
[ordered]@{
    decision=$writeResult.Trim(); source_identity=$sourceIdentity; collector_id=$collectorId
    cursor=[int64]$verified.cursor; raw_count=[int]$verified.raw_count
    integrity=$verified.integrity; writes_performed=($writeResult.Trim() -eq 'BOOTSTRAP_INSERTED_AND_READ_BACK')
    database_path=$database
    next_step='Rerun manage_storage_ingestion_host.ps1 in Preflight mode.'
} | ConvertTo-Json -Depth 4
