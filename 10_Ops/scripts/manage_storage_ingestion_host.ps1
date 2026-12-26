[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$ExpectedHead,
    [switch]$Apply,
    [switch]$StartAfterApply,
    [switch]$StopExisting,
    [string]$OwnerApprovalReference = 'issue-229-comment-7980958244'
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$serviceName = 'AIKiwoomStorageHost'
$serviceIdentity = 'NT AUTHORITY\LocalService'
$python = 'D:\chatgpr\GatewayRuntime\AI-Kiwoom-Gateway\v0.1\python313\python.exe'
$storageRoot = 'D:\chatgpr\GatewayStorage\AI-Kiwoom-Gateway\v0.1'
$database = Join-Path $storageRoot 'storage_raw.sqlite3'
$runtimeRoot = Join-Path $env:ProgramData 'AIKG-StorageHost-v0.1'
$activationFile = Join-Path $runtimeRoot 'activation.json'
$entrypoint = Join-Path $repo '04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py'
$metadataHelper = Join-Path $repo '10_Ops\scripts\g5_readonly_db_metadata.py'
$snapshotHelper = Join-Path $repo '10_Ops\scripts\g5_readonly_db_file_bundle.py'
$schema = Join-Path $repo '04_Core\storage\schema_v0.2.sql'
$schemaBlob = 'b3875222347ad71d43ffc62a5744a1719940655b'
$volumeIdentity = '\\?\volume{3dd8b79b-0000-0000-0000-100000000000}'
$collectorId = 'kiwoom-openapi-windows-futures'
$script:createdService = $false

function Get-OptionalSha256([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $null }
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Test-Administrator {
    $principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Quote-CommandArgument([string]$Value) {
    if ($Value.Contains('"')) { throw 'SCM command path contains a quote and cannot be pinned safely.' }
    return '"' + $Value + '"'
}

function Assert-NoReparsePath([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    $root = [IO.Path]::GetPathRoot($full)
    $relative = $full.Substring($root.Length)
    $cursor = $root
    foreach ($segment in $relative.Split([IO.Path]::DirectorySeparatorChar, [StringSplitOptions]::RemoveEmptyEntries)) {
        $cursor = Join-Path $cursor $segment
        if (Test-Path -LiteralPath $cursor) {
            $item = Get-Item -LiteralPath $cursor -Force
            if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw "Reparse point is forbidden in the approved path: $cursor"
            }
        }
    }
}

function Set-ServiceImagePath([string]$ImagePath, [bool]$IsNew) {
    if ($IsNew) {
        & sc.exe create $serviceName 'binPath=' $ImagePath 'obj=' $serviceIdentity 'start=' 'demand' | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "SCM service creation failed: $LASTEXITCODE" }
        $script:createdService = $true
    } else {
        & sc.exe config $serviceName 'binPath=' $ImagePath 'start=' 'demand' | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "SCM service configuration failed: $LASTEXITCODE" }
    }
}

if (-not $Apply -and ($StartAfterApply -or $StopExisting)) {
    throw 'StartAfterApply and StopExisting require -Apply.'
}
if ($Apply -and [string]::IsNullOrWhiteSpace($OwnerApprovalReference)) {
    throw '-Apply requires the owner approval reference recorded for persistent read-only operation.'
}
if ($Apply -and -not (Test-Administrator)) {
    throw 'Applying SCM activation requires an elevated Administrator PowerShell.'
}

$gitArgs = @('-c', "safe.directory=$repo", '-C', $repo)
$head = (& git @gitArgs rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $head -cne $ExpectedHead) { throw "Repository HEAD mismatch: $head" }
$branch = (& git @gitArgs branch --show-current).Trim()
if ($branch -cne 'feat/g1-personal-minimum-20261223') { throw "Unexpected branch: $branch" }
$dirty = & git @gitArgs status --porcelain --untracked-files=all
if ($LASTEXITCODE -ne 0 -or $dirty) { throw 'Repository worktree must be clean at ExpectedHead.' }

foreach ($path in @($python, $database, $entrypoint, $metadataHelper, $snapshotHelper, $schema)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Required reviewed input is missing: $path" }
}
Assert-NoReparsePath -Path $python
$pythonVersion = (& $python --version 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $pythonVersion -cne 'Python 3.13.15') { throw "Unreviewed Python runtime: $pythonVersion" }
$runtimeVersions = & $python -c 'import apsw,httpx; print(apsw.apswversion(),httpx.__version__,sep=chr(47))'
if ($LASTEXITCODE -ne 0 -or $runtimeVersions.Trim() -cne '3.54.1.0/0.29.0') { throw "Unreviewed service dependencies: $runtimeVersions" }
if ($database -cne (Join-Path $storageRoot 'storage_raw.sqlite3')) { throw 'Database path is not the dedicated G2 target.' }
Assert-NoReparsePath -Path $storageRoot
Assert-NoReparsePath -Path $database

if ($Apply) {
    $entrypointText = Get-Content -LiteralPath $entrypoint -Raw -Encoding UTF8
    $ownerPin = [regex]::Match($entrypointText, 'PERSISTENT_OWNER_APPROVAL_REFERENCE\s*=\s*"(?<ref>[^"]+)"')
    if (-not $ownerPin.Success -or $OwnerApprovalReference -cne $ownerPin.Groups['ref'].Value) {
        throw 'Persistent activation is blocked: the exact owner approval reference is not pinned in the service entrypoint.'
    }
    }

# A new epoch without an existing exact cursor is never bootstrapped here.
$adapter = Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18765/status' -TimeoutSec 5
if ($adapter.State -cne 'READY' -or $adapter.Connected -ne $true -or
    $adapter.RealtimeRegistered -ne $true -or $adapter.ExecutionEnabled -ne $false) {
    throw 'Adapter must be READY, connected, realtime-registered, and execution-disabled.'
}
$identityPath = Join-Path $env:LOCALAPPDATA 'AI-Kiwoom-Gateway\operator-identity\source-installation-id.json'
if (-not (Test-Path -LiteralPath $identityPath -PathType Leaf)) {
    throw 'Existing Owner IdentityFile is missing; Storage Host admission is refused.'
}
$ownerIdentity = Get-Content -LiteralPath $identityPath -Raw | ConvertFrom-Json
if ([string]$ownerIdentity.schema_version -cne '1.0' -or
    [string]$ownerIdentity.purpose -cne 'AI-Kiwoom-Gateway Adapter SourceInstallationId' -or
    [string]$ownerIdentity.fingerprint_algorithm -cne 'SHA-256' -or
    [string]$ownerIdentity.status -cne 'PROVISIONED_NOT_APPLIED') {
    throw 'Owner IdentityFile schema/purpose/algorithm/status is invalid.'
}
$installationId = [string]$ownerIdentity.source_installation_id
$installationGuid = [guid]::Empty
if (-not [guid]::TryParse($installationId, [ref]$installationGuid) -or
    $installationId -cne $installationGuid.ToString('D').ToLowerInvariant() -or
    [string]$adapter.SourceInstallationId -cne $installationId) {
    throw 'Adapter SourceInstallationId does not match the existing Owner IdentityFile.'
}
$epochGuid = [guid]::Empty
if (-not [guid]::TryParse([string]$adapter.StreamEpochId, [ref]$epochGuid) -or
    $adapter.SourceIdentity -cne ($installationId + '/' + $epochGuid.ToString('D').ToLowerInvariant())) {
    throw 'Adapter SourceIdentity does not match its InstallationId/StreamEpochId pair.'
}
$identityHash = [Security.Cryptography.SHA256]::Create()
try {
    $identityFingerprint = ([BitConverter]::ToString(
        $identityHash.ComputeHash([Text.Encoding]::UTF8.GetBytes($installationId))
    )).Replace('-', '')
} finally { $identityHash.Dispose() }
if ($identityFingerprint -cne [string]$ownerIdentity.source_installation_id_sha256) {
    throw 'Owner IdentityFile fingerprint mismatch.'
}
$sourceIdentity = [string]$adapter.SourceIdentity
if ($sourceIdentity -notmatch '^[0-9a-fA-F-]{36}/[0-9a-fA-F-]{36}$') { throw 'Adapter SourceIdentity is not an exact InstallationId/StreamEpochId pair.' }
function Get-ReadOnlyDatabaseMetadata([string]$Identity) {
    $output = & $python $metadataHelper $database $Identity $collectorId
    if ($LASTEXITCODE -ne 0) { throw "Read-only DB metadata inspection failed: $LASTEXITCODE" }
    return ($output | ConvertFrom-Json)
}

$metadata = Get-ReadOnlyDatabaseMetadata -Identity $sourceIdentity
if ($metadata.integrity -cne 'ok' -or $metadata.schema -cne '0.2') {
    throw 'DB integrity/schema is not proven; no bootstrap or cursor reset is performed.'
}
if ([int]$metadata.cursor_count -gt 1) {
    throw 'Ambiguous exact SourceIdentity cursor; refusing.'
}
# A new Epoch is routed to the dedicated Bootstrap procedure and exits before
# any SCM query or service action. The exact existing Cursor is never changed.
if ([int]$metadata.cursor_count -eq 0) {
    if ($metadata.cursor -ne $null) { throw 'Cursor metadata is inconsistent.' }
    if ([long]$adapter.AdapterSequence -gt 4096) {
        throw 'New Epoch has exceeded the retained event window; Bootstrap is required.'
    }
    [ordered]@{
        decision='BOOTSTRAP_REQUIRED_NO_CHANGE'
        head=$head
        source_identity=$sourceIdentity
        adapter_sequence=[long]$adapter.AdapterSequence
        cursor_required=0
        integrity=$metadata.integrity
        schema=$metadata.schema
        raw_count=[int]$metadata.raw_count
        database_read_only_metadata_only=$true
        raw_payload_read=$false
        writes_performed=$false
        scm_action_performed=$false
        next_step='Run bootstrap_storage_source_cursor.ps1 in Preflight mode; after Owner review, execute its -Apply separately, then rerun this Manager Preflight.'
    } | ConvertTo-Json -Depth 5
    return
}
if ($null -eq $metadata.cursor) {
    throw 'Exact SourceIdentity cursor value is missing.'
}

$service = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
$serviceDetails = Get-CimInstance -ClassName Win32_Service -Filter "Name='$serviceName'" -ErrorAction SilentlyContinue
if ($service -and $service.Status -eq [System.ServiceProcess.ServiceControllerStatus]::Running) {
    if (-not $StopExisting) { throw 'Storage Host is running. Use -StopExisting to request a graceful stop before refreshing its DB baseline.' }
    if (-not $Apply) { throw 'Stopping an existing service requires -Apply.' }
}
if ($serviceDetails -and [string]$serviceDetails.StartName -ne $serviceIdentity) {
    throw 'Existing SCM service account differs from the reviewed LocalService identity.'
}
if ($serviceDetails -and [string]$serviceDetails.PathName -notmatch '(?i)storage_host_service_entrypoint\.py') {
    throw 'Existing SCM service does not use the reviewed Storage Host entrypoint; refusing to replace it.'
}
if ($serviceDetails -and [string]$serviceDetails.StartMode -cne 'Manual') {
    throw 'Existing SCM service must be demand-start; automatic startup is forbidden.'
}

# Do all non-mutating admission checks before stopping an existing writer.
# After the graceful stop, resample the source and DB so the manifest pins a
# stable baseline. If the StreamEpoch changes at any point, refuse refresh.
if ($service -and $service.Status -eq [System.ServiceProcess.ServiceControllerStatus]::Running) {
    if (-not $PSCmdlet.ShouldProcess($serviceName, 'Gracefully stop Storage Host before activation refresh')) { return }
    $oldPid = [int]$serviceDetails.ProcessId
    $oldProcess = if ($oldPid -gt 0) { Get-Process -Id $oldPid -ErrorAction SilentlyContinue } else { $null }
    Stop-Service -Name $serviceName -ErrorAction Stop
    $service.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Stopped, [TimeSpan]::FromSeconds(45))
    if ($oldProcess) {
        $goneBy = (Get-Date).AddSeconds(15)
        do {
            $oldProcess.Refresh()
            if ($oldProcess.HasExited) { break }
            Start-Sleep -Milliseconds 250
        } while ((Get-Date) -lt $goneBy)
        $oldProcess.Refresh()
        if (-not $oldProcess.HasExited) { throw 'Service process did not exit; activation was not refreshed.' }
    }
    $service = Get-Service -Name $serviceName -ErrorAction Stop
    $serviceDetails = Get-CimInstance -ClassName Win32_Service -Filter "Name='$serviceName'" -ErrorAction Stop
    if ($service.Status -ne [System.ServiceProcess.ServiceControllerStatus]::Stopped -or [int]$serviceDetails.ProcessId -ne 0) {
        throw 'SCM stopped state and process exit were not both confirmed; activation was not refreshed.'
    }
    $adapterAfterStop = Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18765/status' -TimeoutSec 5
    if ($adapterAfterStop.State -cne 'READY' -or $adapterAfterStop.Connected -ne $true -or
        $adapterAfterStop.RealtimeRegistered -ne $true -or $adapterAfterStop.ExecutionEnabled -ne $false -or
        [string]$adapterAfterStop.SourceIdentity -cne $sourceIdentity) {
        throw 'Adapter identity/read-only state changed while Storage Host was being stopped; activation was not refreshed.'
    }
    $metadata = Get-ReadOnlyDatabaseMetadata -Identity $sourceIdentity
    if ($metadata.integrity -cne 'ok' -or $metadata.schema -cne '0.2' -or
        [int]$metadata.cursor_count -ne 1 -or $null -eq $metadata.cursor) {
        throw 'Stopped DB no longer has the validated schema/cursor; activation was not refreshed.'
    }
    $adapter = $adapterAfterStop
}
$cursor = [int64]$metadata.cursor
if ($null -eq $adapter.AdapterSequence) { throw 'Adapter status omitted AdapterSequence.' }
$adapterSequence = [int64]$adapter.AdapterSequence
if ($adapterSequence -lt 0) { throw 'AdapterSequence must be non-negative.' }
if ($adapterSequence -lt $cursor -or ($adapterSequence - $cursor) -gt 4096) {
    throw 'Adapter sequence is behind the durable cursor or outside the bounded event buffer; fail closed.'
}

$schemaGitBlob = (& git @gitArgs hash-object --path=04_Core/storage/schema_v0.2.sql -- $schema).Trim()
if ($LASTEXITCODE -ne 0 -or $schemaGitBlob -cne $schemaBlob) { throw 'Reviewed schema Git blob pin mismatch.' }
$entrypointHash = (Get-FileHash -LiteralPath $entrypoint -Algorithm SHA256).Hash.ToLowerInvariant()

# Capture the complete DB/WAL/SHM file bundle under Win32 FILE_SHARE_NONE
# handles, read the SQLite metadata once more, then require a second identical
# exclusive bundle sample before pinning the manifest.
$snapshotBeforeText = & $python $snapshotHelper $database
if ($LASTEXITCODE -ne 0) {
    throw "Stable DB/WAL/SHM snapshot preflight failed: $snapshotBeforeText"
}
$snapshotBefore = $snapshotBeforeText | ConvertFrom-Json
$metadataBeforeSnapshot = $metadata
$metadataAfterSnapshot = Get-ReadOnlyDatabaseMetadata -Identity $sourceIdentity
if ($metadataAfterSnapshot.integrity -cne 'ok' -or $metadataAfterSnapshot.schema -cne '0.2' -or
    [int]$metadataAfterSnapshot.cursor_count -ne 1 -or $null -eq $metadataAfterSnapshot.cursor -or
    [int64]$metadataAfterSnapshot.cursor -ne [int64]$metadataBeforeSnapshot.cursor -or
    [int]$metadataAfterSnapshot.raw_count -ne [int]$metadataBeforeSnapshot.raw_count) {
    throw 'DB metadata/cursor changed while establishing the stable activation baseline.'
}
$snapshotAfterText = & $python $snapshotHelper $database
if ($LASTEXITCODE -ne 0) {
    throw "Stable DB/WAL/SHM snapshot recheck failed: $snapshotAfterText"
}
$snapshotAfter = $snapshotAfterText | ConvertFrom-Json
foreach ($field in @('database_sha256', 'database_wal_sha256', 'database_shm_sha256')) {
    if ($snapshotBefore.$field -cne $snapshotAfter.$field) {
        throw "DB/WAL/SHM file bundle changed during activation preflight: $field"
    }
}
$databaseHash = [string]$snapshotAfter.database_sha256
$walHash = $snapshotAfter.database_wal_sha256
$shmHash = $snapshotAfter.database_shm_sha256
$metadata = $metadataAfterSnapshot
$volumeRoot = [IO.Path]::GetPathRoot($database)
if (-not ([IO.DriveInfo]::new($volumeRoot)).IsReady) { throw 'Approved Storage volume is not ready.' }
$driveLetter = $volumeRoot.TrimEnd('\')
$volume = Get-CimInstance -ClassName Win32_Volume -Filter "DriveLetter='$driveLetter'" -ErrorAction Stop
$actualVolumeIdentity = ([string]$volume.DeviceID).TrimEnd('\')
if (-not $actualVolumeIdentity -or -not [string]::Equals($actualVolumeIdentity, $volumeIdentity, [StringComparison]::OrdinalIgnoreCase)) {
    throw "Storage volume identity mismatch: $actualVolumeIdentity"
}

$instanceId = [guid]::NewGuid().ToString('N')
$manifest = [ordered]@{
    version='0.1'; enabled=$true; activation_authorized=$true; mode='OPENAPI_FUTURES_READ_ONLY'
    service_name=$serviceName; service_identity='NT AUTHORITY\LOCAL SERVICE'; repository_root=$repo
    storage_root=$storageRoot; volume_identity=$volumeIdentity; database_sha256=$databaseHash
    database_wal_sha256=$walHash; database_shm_sha256=$shmHash; entrypoint_sha256=$entrypointHash
    schema_relative_path='04_Core/storage/schema_v0.2.sql'; schema_version='0.2'; schema_git_blob_sha=$schemaBlob
    source_identity=$sourceIdentity; collector_id=$collectorId
    host_instance_id="host-$instanceId"; session_id="session-$instanceId"; config_hash="config-$instanceId"
    storage_target_id='g2-dedicated-db-2026-12-09'; store_factory_capability_id='g2-dedicated-existing-db-read-only-v1'
    release_evidence_id="PR-249@$head"
    database_open_authorization_id='issue-229-comment-7536194526'
    integrity_evidence_id='issue-229-comment-7545820519'
    backup_restore_evidence_id='issue-229-comment-7506185694'
    acl_write_probe_evidence_id='issue-229-comment-7536194526'
    owner_approval_reference=$OwnerApprovalReference; g2_target_evidence_reference='issue-229-comment-7536194526'
    read_only=$true; execution_enabled=$false; orders_authorized=$false; market_capture_enabled=$false
    auto_start=$false; network_start_allowed=$true; live_subscription_allowed=$true
    initial_cursor=$cursor; initial_raw_count=[int]$metadata.raw_count; queue_maxsize=1024; sequence_range_size=10000
    realtime_max_events=$null; poll_interval_sec=1.0; batch_limit=500
}
$manifestJson = $manifest | ConvertTo-Json -Compress -Depth 4
$manifestBytes = [Text.UTF8Encoding]::new($false).GetBytes($manifestJson)
$sha = [Security.Cryptography.SHA256]::Create()
try { $manifestHash = ([BitConverter]::ToString($sha.ComputeHash($manifestBytes))).Replace('-', '').ToLowerInvariant() }
finally { $sha.Dispose() }
$imagePath = '{0} {1} --activation-file {2} --activation-sha256 {3} --repository-root {4}' -f `
    (Quote-CommandArgument $python), (Quote-CommandArgument $entrypoint),
    (Quote-CommandArgument $activationFile), $manifestHash, (Quote-CommandArgument $repo)

$preview = [ordered]@{
    decision = if ($Apply) { 'READY_TO_APPLY' } else { 'PREFLIGHT_ONLY' }
    head = $head; source_identity = $sourceIdentity; adapter_sequence = $adapterSequence
    durable_cursor = $cursor; raw_count = [int]$metadata.raw_count; integrity = $metadata.integrity
    activation_sha256 = $manifestHash
    volume_identity = $actualVolumeIdentity
    activation_realtime_max_events = $null; execution_enabled = $false; orders_authorized = $false
    market_capture_enabled = $false; auto_start = $false; scm_start = [bool]$StartAfterApply
    existing_service_state = if ($service) { [string]$service.Status } else { 'NOT_INSTALLED' }
    writes_performed = $false; db_read_only_metadata_only = $true; raw_payload_read = $false
}
if (-not $Apply) { $preview | ConvertTo-Json -Depth 5; return }

if (-not $PSCmdlet.ShouldProcess($serviceName, 'Write pinned activation and install/update demand-start SCM service')) { return }
if (-not (Test-Path -LiteralPath $runtimeRoot -PathType Container)) {
    New-Item -ItemType Directory -Path $runtimeRoot | Out-Null
}
$runtimeItem = Get-Item -LiteralPath $runtimeRoot -Force
if (($runtimeItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Runtime activation root cannot be a reparse point.' }
Assert-NoReparsePath -Path $activationFile
Assert-NoReparsePath -Path (Join-Path $runtimeRoot 'service_failure.json')
Assert-NoReparsePath -Path (Join-Path $runtimeRoot 'runner_failure.json')
if (Test-Path -LiteralPath $activationFile) {
    $existingActivationItem = Get-Item -LiteralPath $activationFile -Force
    if ($existingActivationItem.PSIsContainer -or ($existingActivationItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Existing activation path is not a regular file; refusing to replace it.'
    }
}
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$acl = [Security.AccessControl.DirectorySecurity]::new()
$acl.SetAccessRuleProtection($true, $false)
$acl.SetOwner($identity.User)
foreach ($rule in @(
    [Security.AccessControl.FileSystemAccessRule]::new($identity.User, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-18'), 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'), 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-19'), 'ReadAndExecute', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
)) { $acl.AddAccessRule($rule) }
Set-Acl -LiteralPath $runtimeRoot -AclObject $acl

$failureFile = Join-Path $runtimeRoot 'service_failure.json'
if (Test-Path -LiteralPath $failureFile) {
    $existingFailureItem = Get-Item -LiteralPath $failureFile -Force
    if ($existingFailureItem.PSIsContainer -or ($existingFailureItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Existing service failure path is not a regular file.'
    }
}
if (-not (Test-Path -LiteralPath $failureFile -PathType Leaf)) {
    [IO.File]::WriteAllText($failureFile, '', [Text.UTF8Encoding]::new($false))
}
$failureAcl = [Security.AccessControl.FileSecurity]::new()
$failureAcl.SetAccessRuleProtection($true, $false)
$failureAcl.SetOwner($identity.User)
foreach ($rule in @(
    [Security.AccessControl.FileSystemAccessRule]::new($identity.User, 'FullControl', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-18'), 'FullControl', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'), 'FullControl', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-19'), 'Modify', 'Allow')
)) { $failureAcl.AddAccessRule($rule) }
Set-Acl -LiteralPath $failureFile -AclObject $failureAcl

$runnerFailureFile = Join-Path $runtimeRoot 'runner_failure.json'
if (Test-Path -LiteralPath $runnerFailureFile) {
    $existingRunnerFailureItem = Get-Item -LiteralPath $runnerFailureFile -Force
    if ($existingRunnerFailureItem.PSIsContainer -or ($existingRunnerFailureItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'Existing runner failure path is not a regular file.'
    }
}
if (-not (Test-Path -LiteralPath $runnerFailureFile -PathType Leaf)) {
    [IO.File]::WriteAllText($runnerFailureFile, '', [Text.UTF8Encoding]::new($false))
}
$runnerFailureAcl = [Security.AccessControl.FileSecurity]::new()
$runnerFailureAcl.SetAccessRuleProtection($true, $false)
$runnerFailureAcl.SetOwner($identity.User)
foreach ($rule in @(
    [Security.AccessControl.FileSystemAccessRule]::new($identity.User, 'FullControl', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-18'), 'FullControl', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'), 'FullControl', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-19'), 'Modify', 'Allow')
)) { $runnerFailureAcl.AddAccessRule($rule) }
Set-Acl -LiteralPath $runnerFailureFile -AclObject $runnerFailureAcl
$activationAcl = [Security.AccessControl.FileSecurity]::new()
$activationAcl.SetAccessRuleProtection($true, $false)
$activationAcl.SetOwner($identity.User)
foreach ($rule in @(
    [Security.AccessControl.FileSystemAccessRule]::new($identity.User, 'FullControl', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-18'), 'FullControl', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'), 'FullControl', 'Allow'),
    [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-19'), 'Read', 'Allow')
)) { $activationAcl.AddAccessRule($rule) }

$isNewService = -not [bool]$service
if ($isNewService -and (Test-Path -LiteralPath $activationFile)) {
    throw 'An activation file already exists without its SCM service; inspect it manually before installation.'
}

$tempActivation = Join-Path $runtimeRoot ('.activation-' + [guid]::NewGuid().ToString('N') + '.tmp')
[IO.File]::WriteAllBytes($tempActivation, $manifestBytes)
$oldActivation = $null
if (Test-Path -LiteralPath $activationFile -PathType Leaf) {
    $oldActivation = [IO.File]::ReadAllBytes($activationFile)
}
try {
    if (Test-Path -LiteralPath $activationFile) { Remove-Item -LiteralPath $activationFile -Force }
    Move-Item -LiteralPath $tempActivation -Destination $activationFile
    Set-Acl -LiteralPath $activationFile -AclObject $activationAcl
    Set-ServiceImagePath -ImagePath $imagePath -IsNew $isNewService
    $serviceDetails = Get-CimInstance -ClassName Win32_Service -Filter "Name='$serviceName'" -ErrorAction Stop
    if ([string]$serviceDetails.StartName -ne $serviceIdentity -or [string]$serviceDetails.StartMode -cne 'Manual') {
        throw 'SCM account or demand-start mode did not match the activation contract.'
    }
} catch {
    if ($oldActivation) {
        [IO.File]::WriteAllBytes($activationFile, $oldActivation)
    } elseif (Test-Path -LiteralPath $activationFile) {
        Remove-Item -LiteralPath $activationFile -Force
    }
    if ($script:createdService) {
        & sc.exe delete $serviceName | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Activation failed and new SCM service cleanup failed: $LASTEXITCODE" }
    }
    throw
} finally {
    Remove-Item -LiteralPath $tempActivation -Force -ErrorAction SilentlyContinue
}

$started = $false
if ($StartAfterApply) {
    Start-Service -Name $serviceName
    $service = Get-Service -Name $serviceName -ErrorAction Stop
    $service.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Running, [TimeSpan]::FromSeconds(60))
    $started = $true
}
$preview.decision = if ($started) { 'STARTED_READY' } else { 'INSTALLED_OR_REFRESHED_STOPPED' }
$preview.writes_performed = $true
$preview | ConvertTo-Json -Depth 5
