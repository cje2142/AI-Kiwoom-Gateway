[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{40}$')][string]$ExpectedHead,
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f-]{36}/[0-9a-f-]{36}$')][string]$ExpectedSourceIdentity,
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9a-f]{64}$')][string]$ExpectedDatabaseSha256
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$serviceName = 'AIKiwoomStorageHost'
$python = 'D:\chatgpr\GatewayRuntime\AI-Kiwoom-Gateway\v0.1\python313\python.exe'
$storageRoot = 'D:\chatgpr\GatewayStorage\AI-Kiwoom-Gateway\v0.1'
$database = Join-Path $storageRoot 'storage_raw.sqlite3'
$sourceIdentity = $ExpectedSourceIdentity
$expectedDatabaseSha256 = $ExpectedDatabaseSha256
$schemaBlob = 'b3875222347ad71d43ffc62a5744a1719940655b'
$volumeIdentity = '\\?\volume{3dd8b79b-0000-0000-0000-100000000000}'
$entrypoint = Join-Path $repo '04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py'
$metadataHelper = Join-Path $repo '10_Ops\scripts\g5_readonly_db_metadata.py'
$schema = Join-Path $repo '04_Core\storage\schema_v0.2.sql'
$result = [ordered]@{
    status = 'BLOCKED'
    head = $null
    source_identity = $sourceIdentity
    initial_cursor = 0
    final_cursor = $null
    raw_count_before = 132
    raw_count_after = $null
    service_started_ready = $false
    service_stopped = $false
    service_process_gone = $false
    service_removed = $false
    diagnostic_path = $null
    service_error = $null
    db_integrity = $null
    payload_read = $false
    execution_enabled = $false
    error = $null
}
$created = $false
$startRequested = $false
$servicePid = $null
$sessionRoot = $null
$keepSession = $false

function Get-ReadOnlyDbMetadata {
    $text = & $python $metadataHelper $database $sourceIdentity 'kiwoom-openapi-windows-futures'
    if ($LASTEXITCODE -ne 0) { throw "Read-only DB metadata check failed: $LASTEXITCODE" }
    return ($text | ConvertFrom-Json)
}

function Get-OptionalSha256([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $null }
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Test-Admin {
    $principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

try {
    if (-not (Test-Admin)) { throw 'Run from an elevated Administrator PowerShell.' }
    $gitArgs = @('-c', "safe.directory=$repo", '-C', $repo)
    $actualHead = (& git @gitArgs rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0 -or $actualHead -cne $ExpectedHead) { throw "HEAD mismatch: $actualHead" }
    $result.head = $actualHead
    $branch = (& git @gitArgs branch --show-current).Trim()
    if ($branch -cne 'feat/g1-scm-storage-host-20261208') { throw "Unexpected branch: $branch" }
    $dirty = & git @gitArgs status --porcelain --untracked-files=all
    if ($LASTEXITCODE -ne 0 -or $dirty) { throw 'Worktree must be clean at the tested exact HEAD.' }
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw "Python runtime missing: $python" }
    if (-not (Test-Path -LiteralPath $database -PathType Leaf)) { throw "Approved G2 DB missing: $database" }
    if (-not (Test-Path -LiteralPath $entrypoint -PathType Leaf)) { throw "Service entrypoint missing: $entrypoint" }
    if (-not (Test-Path -LiteralPath $metadataHelper -PathType Leaf)) { throw "Read-only metadata helper missing: $metadataHelper" }
    if (-not (Test-Path -LiteralPath $schema -PathType Leaf)) { throw "Pinned schema missing: $schema" }
    if (Get-Service -Name $serviceName -ErrorAction SilentlyContinue) { throw 'Refusing to reuse an existing Storage Host service.' }

    $pythonVersion = (& $python --version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or $pythonVersion -ne 'Python 3.13.15') { throw "Unreviewed Python runtime: $pythonVersion" }
    $runtimeVersions = & $python -c 'import apsw,httpx; print(apsw.apswversion(),httpx.__version__,sep=chr(47))'
    if ($LASTEXITCODE -ne 0 -or $runtimeVersions.Trim() -ne '3.54.1.0/0.29.0') { throw "Unreviewed service dependencies: $runtimeVersions" }

    $schemaGitBlob = (& git @gitArgs hash-object --path=04_Core/storage/schema_v0.2.sql -- $schema).Trim()
    if ($LASTEXITCODE -ne 0 -or $schemaGitBlob -cne $schemaBlob) { throw "Schema Git blob mismatch: $schemaGitBlob" }
    $databaseHash = (Get-FileHash -LiteralPath $database -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($databaseHash -cne $expectedDatabaseSha256) { throw "Approved G2 DB hash mismatch: $databaseHash" }
    $adapter = Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18765/status' -TimeoutSec 5
    if ($adapter.State -cne 'READY' -or $adapter.Connected -ne $true -or $adapter.RealtimeRegistered -ne $true) { throw 'Existing Adapter is not READY/connected/realtime registered.' }
    if ($adapter.ExecutionEnabled -ne $false -or $adapter.SourceIdentity -cne $sourceIdentity -or [int64]$adapter.AdapterSequence -le 0 -or [int64]$adapter.AdapterSequence -gt 4096) { throw 'Adapter must remain read-only with the approved new StreamEpoch, have a sequence above cursor zero, and remain within its 4096-event buffer before G5 starts.' }

    $before = Get-ReadOnlyDbMetadata
    if ($before.integrity -cne 'ok' -or $before.schema -cne '0.2' -or $before.raw_count -ne 132 -or $before.raw_min -ne 1 -or $before.raw_max -ne 132 -or $before.cursor_count -ne 1 -or $before.cursor -ne 0) {
        throw "G4 baseline no longer matches: $($before | ConvertTo-Json -Compress)"
    }
    $result.db_integrity = $before.integrity
    $result.raw_count_before = $before.raw_count

    $entrypointHash = (Get-FileHash -LiteralPath $entrypoint -Algorithm SHA256).Hash.ToLowerInvariant()
    $walHash = Get-OptionalSha256 ($database + '-wal')
    $shmHash = Get-OptionalSha256 ($database + '-shm')
    $sid = [guid]::NewGuid().ToString('N')
    $sessionRoot = Join-Path $env:ProgramData "AIKG-G5-$sid"
    New-Item -ItemType Directory -Path $sessionRoot | Out-Null
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetAccessRuleProtection($true, $false)
    $acl.SetOwner($identity.User)
    $sessionRules = @(
        [Security.AccessControl.FileSystemAccessRule]::new($identity.User, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'),
        [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-18'), 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'),
        [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-32-544'), 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'),
        [Security.AccessControl.FileSystemAccessRule]::new([Security.Principal.SecurityIdentifier]::new('S-1-5-19'), 'ReadAndExecute', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
    )
    foreach ($rule in $sessionRules) {
        $acl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $sessionRoot -AclObject $acl

    $manifest = [ordered]@{
        version='0.1'; enabled=$true; activation_authorized=$true; mode='OPENAPI_FUTURES_READ_ONLY'
        service_name=$serviceName; service_identity='NT AUTHORITY\LOCAL SERVICE'; repository_root=$repo
        storage_root=$storageRoot; volume_identity=$volumeIdentity; database_sha256=$databaseHash
        database_wal_sha256=$walHash; database_shm_sha256=$shmHash; entrypoint_sha256=$entrypointHash
        schema_relative_path='04_Core/storage/schema_v0.2.sql'; schema_version='0.2'; schema_git_blob_sha=$schemaBlob
        source_identity=$sourceIdentity; collector_id='kiwoom-openapi-windows-futures'
        host_instance_id="g5-host-$sid"; session_id="g5-session-$sid"; config_hash="g5-config-$sid"
        storage_target_id='g2-dedicated-db-2026-12-09'; store_factory_capability_id='g2-dedicated-existing-db-read-only-v1'
        release_evidence_id="PR-249@$actualHead"
        database_open_authorization_id='issue-229-comment-7536194526'
        integrity_evidence_id='issue-229-comment-7545820519'
        backup_restore_evidence_id='issue-229-comment-7506185694'
        acl_write_probe_evidence_id='issue-229-comment-7536194526'
        owner_approval_reference='issue-229-comment-7546845784'
        g2_target_evidence_reference='issue-229-comment-7536194526'
        read_only=$true; execution_enabled=$false; orders_authorized=$false; market_capture_enabled=$false
        auto_start=$false; network_start_allowed=$true; live_subscription_allowed=$true
        initial_cursor=0; initial_raw_count=132; queue_maxsize=1024; sequence_range_size=10000
        realtime_max_events=500; poll_interval_sec=1.0; batch_limit=500
    }
    $activationFile = Join-Path $sessionRoot 'activation.json'
    $activationJson = $manifest | ConvertTo-Json -Compress -Depth 4
    [IO.File]::WriteAllText($activationFile, $activationJson, [Text.UTF8Encoding]::new($false))
    $failureFile = Join-Path $sessionRoot 'service_failure.json'
    $result.diagnostic_path = $failureFile
    [IO.File]::WriteAllText($failureFile, '', [Text.UTF8Encoding]::new($false))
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
    $activationHash = (Get-FileHash -LiteralPath $activationFile -Algorithm SHA256).Hash.ToLowerInvariant()
    # Every path in this bounded validation is space-free, so the SCM image
    # command needs no nested quoting. SC requires each key and value as
    # separate command-line arguments (for example, binPath= <value>).
    $imagePath = '{0} {1} --activation-file {2} --activation-sha256 {3} --repository-root {4}' -f $python,$entrypoint,$activationFile,$activationHash,$repo
    & sc.exe create $serviceName 'binPath=' $imagePath 'obj=' 'NT AUTHORITY\LocalService' 'start=' 'demand' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "SCM service creation failed: $LASTEXITCODE" }
    $created = $true
    $serviceDetails = Get-CimInstance Win32_Service -Filter "Name='$serviceName'"
    if (-not $serviceDetails -or $serviceDetails.StartName -ine 'NT AUTHORITY\LocalService') { throw 'SCM service account mismatch.' }
    $startRequested = $true
    Start-Service -Name $serviceName
    $deadline = (Get-Date).AddSeconds(45)
    do {
        Start-Sleep -Milliseconds 250
        $svc = Get-Service -Name $serviceName
        if ($svc.Status -eq 'Running') { break }
        if ($svc.Status -eq 'Stopped') { throw 'Storage Host service failed before readiness.' }
    } while ((Get-Date) -lt $deadline)
    if ((Get-Service -Name $serviceName).Status -ne 'Running') { throw 'Storage Host did not reach SCM RUNNING/readiness within 45 seconds.' }
    $serviceDetails = Get-CimInstance Win32_Service -Filter "Name='$serviceName'"
    $servicePid = [int]$serviceDetails.ProcessId
    if ($servicePid -le 0) { throw 'SCM did not report a running service PID.' }
    $result.service_started_ready = $true

    $deadline = (Get-Date).AddSeconds(90)
    $advanced = $false
    while ((Get-Date) -lt $deadline) {
        $adapter = Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:18765/status' -TimeoutSec 5
        if ($adapter.State -cne 'READY' -or $adapter.Connected -ne $true -or $adapter.RealtimeRegistered -ne $true -or $adapter.ExecutionEnabled -ne $false -or $adapter.SourceIdentity -cne $sourceIdentity) {
            throw 'Adapter identity/read-only readiness changed during G5.'
        }
        if ([int64]$adapter.AdapterSequence -gt 4096) { throw 'Adapter event buffer may have overflowed before G5 persisted the cursor; fail-closed stop required.' }
        $current = Get-ReadOnlyDbMetadata
        if ($current.integrity -cne 'ok' -or $current.schema -cne '0.2' -or $current.cursor_count -ne 1) { throw 'Storage metadata failed during G5.' }
        if ($current.cursor -gt 0) { $advanced = $true; break }
        if ((Get-Service -Name $serviceName).Status -ne 'Running') { throw 'Storage Host exited before persisting a new Raw event.' }
        Start-Sleep -Milliseconds 500
    }
    if (-not $advanced) { throw 'No new Adapter sequence was durably stored within the 90-second G5 window.' }

    Stop-Service -Name $serviceName -ErrorAction Stop
    $svc = Get-Service -Name $serviceName
    $svc.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Stopped, [TimeSpan]::FromSeconds(45))
    $result.service_stopped = $true
    $goneBy = (Get-Date).AddSeconds(15)
    do {
        $process = Get-Process -Id $servicePid -ErrorAction SilentlyContinue
        if (-not $process) { $result.service_process_gone = $true; break }
        Start-Sleep -Milliseconds 250
    } while ((Get-Date) -lt $goneBy)
    if (-not $result.service_process_gone) { $keepSession = $true; throw 'SCM reports STOPPED but service process is still alive; preserving the service and evidence directory for reconciliation.' }

    $after = Get-ReadOnlyDbMetadata
    $expectedRawMax = [Math]::Max(132, [int]$after.cursor)
    if ($after.integrity -cne 'ok' -or $after.schema -cne '0.2' -or $after.cursor_count -ne 1 -or $after.cursor -le 0 -or $after.raw_count -ne (132 + $after.cursor) -or $after.raw_min -ne 1 -or $after.raw_max -ne $expectedRawMax) {
        throw "Post-stop Raw/cursor/integrity acceptance failed: $($after | ConvertTo-Json -Compress)"
    }
    $result.final_cursor = $after.cursor
    $result.raw_count_after = $after.raw_count
    $result.db_integrity = $after.integrity
    $result.status = 'PASS'
} catch {
    $result.error = $_.Exception.Message
    if ($sessionRoot) {
        $failureFile = Join-Path $sessionRoot 'service_failure.json'
        if (Test-Path -LiteralPath $failureFile -PathType Leaf) {
            try {
                $failureText = Get-Content -LiteralPath $failureFile -Raw -Encoding UTF8
                if ($failureText) { $result.service_error = $failureText | ConvertFrom-Json }
            } catch { $result.service_error = @{ diagnostic_read_error = $_.Exception.Message } }
        }
    }
} finally {
    if ($created -and -not $keepSession) {
        try {
            if ($startRequested -and -not $servicePid) {
                $failedService = Get-CimInstance Win32_Service -Filter "Name='$serviceName'"
                $expectedImagePath = '{0} {1} --activation-file {2}' -f $python,$entrypoint,(Join-Path $sessionRoot 'activation.json')
                if (-not $failedService -or $failedService.State -cne 'Stopped' -or [int]$failedService.ProcessId -ne 0 -or $failedService.StartName -ine 'NT AUTHORITY\LocalService' -or $failedService.PathName -notlike "$expectedImagePath*") {
                    $keepSession = $true
                    if (-not $result.error) { $result.error = 'Service start failed and SCM STOPPED/PID 0 with the exact owned service image was not proven; preserving service and evidence.' }
                }
            }
            if ($keepSession) { throw 'Preserving service state and evidence for reconciliation.' }
            $svc = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
            if ($svc -and $svc.Status -ne [System.ServiceProcess.ServiceControllerStatus]::Stopped) {
                Stop-Service -Name $serviceName -ErrorAction Stop
                $svc = Get-Service -Name $serviceName
                $svc.WaitForStatus([System.ServiceProcess.ServiceControllerStatus]::Stopped, [TimeSpan]::FromSeconds(45))
            }
            $svc = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
            $serviceDetails = Get-CimInstance Win32_Service -Filter "Name='$serviceName'" -ErrorAction SilentlyContinue
            if ($svc -and $svc.Status -eq [System.ServiceProcess.ServiceControllerStatus]::Stopped) {
                $result.service_stopped = $true
            }
            if ($serviceDetails -and $serviceDetails.State -ceq 'Stopped' -and [int]$serviceDetails.ProcessId -eq 0) {
                $result.service_stopped = $true
                $result.service_process_gone = $true
            }
            $stillAlive = $false
            if ($servicePid) {
                $stillAlive = [bool](Get-Process -Id $servicePid -ErrorAction SilentlyContinue)
                if (-not $stillAlive) { $result.service_process_gone = $true }
            }
            if ($result.service_stopped -and $result.service_process_gone) {
                $afterFailure = Get-ReadOnlyDbMetadata
                $result.final_cursor = $afterFailure.cursor
                $result.raw_count_after = $afterFailure.raw_count
                $result.db_integrity = $afterFailure.integrity
            }
            if (-not $stillAlive) {
                & sc.exe delete $serviceName | Out-Null
                if ($LASTEXITCODE -eq 0) {
                    $deleteBy = (Get-Date).AddSeconds(15)
                    do {
                        if (-not (Get-Service -Name $serviceName -ErrorAction SilentlyContinue)) { $result.service_removed = $true; break }
                        Start-Sleep -Milliseconds 250
                    } while ((Get-Date) -lt $deleteBy)
                }
                if ($result.service_removed -and $sessionRoot -and (Test-Path -LiteralPath $sessionRoot)) {
                    if ($result.status -eq 'PASS') {
                        Remove-Item -LiteralPath $sessionRoot -Recurse -Force
                    } else {
                        $keepSession = $true
                    }
                } elseif (-not $result.service_removed) {
                    $keepSession = $true
                    if (-not $result.error) { $result.error = 'SCM service removal was not confirmed; preserving the failure diagnostic directory.' }
                }
            } else {
                $keepSession = $true
                if (-not $result.error) { $result.error = 'Service process still exists; service and evidence directory were preserved.' }
            }
        } catch {
            $keepSession = $true
            if (-not $result.error) { $result.error = "Cleanup failed; inspect named service before retry: $($_.Exception.Message)" }
        }
    } elseif (-not $created -and $sessionRoot -and (Test-Path -LiteralPath $sessionRoot)) {
        Remove-Item -LiteralPath $sessionRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}

if ($created -and -not $result.service_removed -and -not $keepSession) {
    $result.status = 'BLOCKED'
    if (-not $result.error) { $result.error = 'Service did not fully unregister; inspect the named SCM service before retry.' }
}
if ($result.error) { $result.status = 'BLOCKED' }
$result | ConvertTo-Json -Compress -Depth 5
if ($result.status -ne 'PASS') { throw 'G5 isolated Storage Host acceptance did not pass; do not rerun until the reported state is reconciled.' }
