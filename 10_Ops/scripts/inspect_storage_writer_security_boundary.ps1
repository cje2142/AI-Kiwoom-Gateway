[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$StorageRoot,

    # Supply independently sourced, authoritative values to compare. These
    # parameters are intentionally optional so the collector can discover and
    # report the actual values without inventing an expected identity.
    [string]$ExpectedVolumeGuidPath,

    [string]$ExpectedVolumeSerialNumber,

    [string]$ServiceName = 'AIKiwoomStorageHost',

    [string]$DatabaseFileName = 'storage_raw.sqlite3'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ($PSBoundParameters.ContainsKey('ExpectedVolumeIdentity')) {
    throw 'ExpectedVolumeIdentity is no longer supported. Supply ExpectedVolumeGuidPath and/or ExpectedVolumeSerialNumber using independently sourced values.'
}

$serviceSid = 'S-1-5-19'
$serviceIdentity = 'NT AUTHORITY\\LOCAL SERVICE'
$databasePath = Join-Path $StorageRoot $DatabaseFileName
$lockPath = "$databasePath.writer.lock"

if ([string]::IsNullOrWhiteSpace($StorageRoot)) {
    throw 'StorageRoot must not be blank.'
}

$resolvedStorageRoot = [IO.Path]::GetFullPath($StorageRoot)
$driveRoot = [IO.Path]::GetPathRoot($resolvedStorageRoot)
if ([string]::IsNullOrWhiteSpace($driveRoot) -or $driveRoot -notmatch '^[A-Za-z]:\\$') {
    throw "Only a local drive-letter StorageRoot is supported by this evidence collector: $resolvedStorageRoot"
}

function Get-PathFacts {
    param([Parameter(Mandatory = $true)][string]$Path)

    $exists = Test-Path -LiteralPath $Path
    if (-not $exists) {
        return [ordered]@{
            path = $Path
            exists = $false
            is_directory = $false
            is_reparse_point = $null
            owner = $null
            access_rules_protected = $null
            access_rules = @()
            error = $null
        }
    }

    try {
        $item = Get-Item -LiteralPath $Path -Force
        $acl = Get-Acl -LiteralPath $Path
        $rules = @($acl.Access | ForEach-Object {
            [ordered]@{
                identity = [string]$_.IdentityReference
                sid = try {
                    $_.IdentityReference.Translate([Security.Principal.SecurityIdentifier]).Value
                } catch {
                    $null
                }
                type = [string]$_.AccessControlType
                rights = [string]$_.FileSystemRights
                inheritance = [string]$_.InheritanceFlags
                propagation = [string]$_.PropagationFlags
                is_inherited = [bool]$_.IsInherited
            }
        })

        return [ordered]@{
            path = $Path
            exists = $true
            is_directory = [bool]$item.PSIsContainer
            is_reparse_point = (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)
            owner = [string]$acl.Owner
            access_rules_protected = [bool]$acl.AreAccessRulesProtected
            access_rules = $rules
            error = $null
        }
    } catch {
        return [ordered]@{
            path = $Path
            exists = $true
            is_directory = $null
            is_reparse_point = $null
            owner = $null
            access_rules_protected = $null
            access_rules = @()
            error = $_.Exception.Message
        }
    }
}

function Get-ServiceIdentityFacts {
    param([Parameter(Mandatory = $true)][string]$Name)

    $escapedName = $Name.Replace("'", "''")
    $service = Get-CimInstance -ClassName Win32_Service -Filter "Name='$escapedName'" -ErrorAction Stop
    if (-not $service) {
        return [ordered]@{
            exists = $false
            name = $Name
            start_name = $null
            start_mode = $null
            state = $null
            process_id = $null
            identity_matches = $false
        }
    }

    return [ordered]@{
        exists = $true
        name = [string]$service.Name
        start_name = [string]$service.StartName
        start_mode = [string]$service.StartMode
        state = [string]$service.State
        process_id = [uint32]$service.ProcessId
        identity_matches = ([string]$service.StartName -ieq $serviceIdentity)
    }
}

# A DACL snapshot does not establish effective access under a LocalService
# token. Do not synthesize or infer an AccessCheck from a SID string.
function Get-AccessCheckProbe {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Sid
    )
    return [ordered]@{
        path = $Path
        sid = $Sid
        result = 'NOT_PERFORMED'
        reason = 'The report does not impersonate LocalService or create a service process token. DACL display is not an effective-access proof.'
    }
}

function Get-VolumeIdentityFacts {
    param(
        [Parameter(Mandatory = $true)][string]$Root,
        [string]$ExpectedGuidPath,
        [string]$ExpectedSerialNumber
    )

    if (-not ('StorageVolumeIdentityNative' -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;

public static class StorageVolumeIdentityNative
{
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    public static extern bool GetVolumeNameForVolumeMountPoint(
        string lpszVolumeMountPoint,
        StringBuilder lpszVolumeName,
        uint cchBufferLength);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    public static extern bool GetVolumeInformation(
        string lpRootPathName,
        StringBuilder lpVolumeNameBuffer,
        uint nVolumeNameSize,
        out uint lpVolumeSerialNumber,
        out uint lpMaximumComponentLength,
        out uint lpFileSystemFlags,
        StringBuilder lpFileSystemNameBuffer,
        uint nFileSystemNameSize);
}
'@ -ErrorAction Stop
    }

    $guidBuffer = [Text.StringBuilder]::new(128)
    $serial = [uint32]0
    $maxComponent = [uint32]0
    $filesystemFlags = [uint32]0
    $labelBuffer = [Text.StringBuilder]::new(261)
    $filesystemBuffer = [Text.StringBuilder]::new(261)

    $guidOk = [StorageVolumeIdentityNative]::GetVolumeNameForVolumeMountPoint(
        $Root, $guidBuffer, [uint32]$guidBuffer.Capacity
    )
    $guidError = if ($guidOk) { 0 } else { [Runtime.InteropServices.Marshal]::GetLastWin32Error() }

    $infoOk = [StorageVolumeIdentityNative]::GetVolumeInformation(
        $Root,
        $labelBuffer,
        [uint32]$labelBuffer.Capacity,
        [ref]$serial,
        [ref]$maxComponent,
        [ref]$filesystemFlags,
        $filesystemBuffer,
        [uint32]$filesystemBuffer.Capacity
    )
    $infoError = if ($infoOk) { 0 } else { [Runtime.InteropServices.Marshal]::GetLastWin32Error() }

    $actualGuid = if ($guidOk) { $guidBuffer.ToString().TrimEnd('\') } else { $null }
    $actualSerialHex = if ($infoOk) { ('{0:X8}' -f $serial) } else { $null }
    $expectedGuid = if ([string]::IsNullOrWhiteSpace($ExpectedGuidPath)) { $null } else { $ExpectedGuidPath.Trim().TrimEnd('\') }
    $expectedSerial = if ([string]::IsNullOrWhiteSpace($ExpectedSerialNumber)) { $null } else { $ExpectedSerialNumber.Trim().ToUpperInvariant().Replace('0X','') }

    $guidComparison = 'NOT_SUPPLIED'
    if ($null -ne $expectedGuid) {
        if (-not $guidOk) { $guidComparison = 'NOT_COMPARABLE' }
        elseif ($actualGuid.Equals($expectedGuid, [StringComparison]::OrdinalIgnoreCase)) { $guidComparison = 'MATCH' }
        else { $guidComparison = 'MISMATCH' }
    }

    $serialComparison = 'NOT_SUPPLIED'
    if ($null -ne $expectedSerial) {
        if (-not $infoOk) { $serialComparison = 'NOT_COMPARABLE' }
        elseif ($actualSerialHex -eq $expectedSerial) { $serialComparison = 'MATCH' }
        else { $serialComparison = 'MISMATCH' }
    }

    $hasExpectedIdentity = ($null -ne $expectedGuid -or $null -ne $expectedSerial)
    $identityComparison = 'NOT_SUPPLIED'
    if ($hasExpectedIdentity) {
        if (($guidComparison -in @('MISMATCH','NOT_COMPARABLE')) -or
            ($serialComparison -in @('MISMATCH','NOT_COMPARABLE'))) {
            $identityComparison = 'MISMATCH_OR_NOT_COMPARABLE'
        } elseif (($null -eq $expectedGuid -or $guidComparison -eq 'MATCH') -and
                  ($null -eq $expectedSerial -or $serialComparison -eq 'MATCH')) {
            $identityComparison = 'MATCH'
        }
    }

    return [ordered]@{
        drive_root = $Root
        volume_guid_path = $actualGuid
        volume_guid_query_succeeded = [bool]$guidOk
        volume_guid_win32_error = $guidError
        volume_serial_number_hex = $actualSerialHex
        volume_serial_number_decimal = if ($infoOk) { [uint64]$serial } else { $null }
        volume_serial_query_succeeded = [bool]$infoOk
        volume_serial_win32_error = $infoError
        volume_label = if ($infoOk) { $labelBuffer.ToString() } else { $null }
        filesystem = if ($infoOk) { $filesystemBuffer.ToString() } else { $null }
        maximum_component_length = if ($infoOk) { [uint32]$maxComponent } else { $null }
        filesystem_flags = if ($infoOk) { [uint32]$filesystemFlags } else { $null }
        expected_volume_guid_path = $expectedGuid
        expected_volume_serial_number_hex = $expectedSerial
        guid_comparison = $guidComparison
        serial_comparison = $serialComparison
        identity_comparison = $identityComparison
        note = 'The actual GUID path and serial are obtained from Win32 at runtime. A comparison is evidence only; source approval and target path validation remain separate.'
    }
}

$rootFacts = Get-PathFacts -Path $resolvedStorageRoot
$dbFacts = Get-PathFacts -Path $databasePath
$lockFacts = Get-PathFacts -Path $lockPath
$serviceFacts = Get-ServiceIdentityFacts -Name $ServiceName

$volume = $null
try {
    $volume = Get-VolumeIdentityFacts -Root $driveRoot -ExpectedGuidPath $ExpectedVolumeGuidPath -ExpectedSerialNumber $ExpectedVolumeSerialNumber
    $drive = [IO.DriveInfo]::new($driveRoot)
    $volume.available_free_bytes = if ($drive.IsReady) { [long]$drive.AvailableFreeSpace } else { $null }
    $volume.is_ready = [bool]$drive.IsReady
} catch {
    $volume = [ordered]@{
        drive_root = $driveRoot
        identity_query_error = $_.Exception.Message
        identity_comparison = 'NOT_COMPARABLE'
    }
}

$findings = [Collections.Generic.List[string]]::new()
if (-not $rootFacts.exists -or $rootFacts.error) { $findings.Add('STORAGE_ROOT_MISSING_OR_UNREADABLE') }
if ($rootFacts.is_reparse_point -eq $true) { $findings.Add('STORAGE_ROOT_IS_REPARSE_POINT') }
if ($rootFacts.error) { $findings.Add('STORAGE_ROOT_ACL_UNREADABLE') }
if (-not $serviceFacts.exists) { $findings.Add('SCM_SERVICE_NOT_FOUND') }
if ($serviceFacts.exists -and -not $serviceFacts.identity_matches) { $findings.Add('SCM_SERVICE_IDENTITY_MISMATCH') }
if ($dbFacts.exists -and $dbFacts.is_reparse_point -eq $true) { $findings.Add('DATABASE_IS_REPARSE_POINT') }
if ($lockFacts.exists -and $lockFacts.is_reparse_point -eq $true) { $findings.Add('ADMISSION_LOCK_IS_REPARSE_POINT') }
if (-not $lockFacts.exists) { $findings.Add('ADMISSION_LOCK_NOT_YET_CREATED') }
if ($dbFacts.error) { $findings.Add('DATABASE_ACL_UNREADABLE') }
if ($lockFacts.error) { $findings.Add('ADMISSION_LOCK_ACL_UNREADABLE') }
if ($volume.identity_comparison -eq 'MISMATCH_OR_NOT_COMPARABLE') { $findings.Add('VOLUME_IDENTITY_MISMATCH_OR_NOT_COMPARABLE') }
if ($volume.identity_comparison -eq 'NOT_SUPPLIED') { $findings.Add('VOLUME_IDENTITY_EXPECTED_VALUE_NOT_SUPPLIED') }
if ($volume.volume_guid_query_succeeded -eq $false) { $findings.Add('VOLUME_GUID_QUERY_FAILED') }
if ($volume.volume_serial_query_succeeded -eq $false) { $findings.Add('VOLUME_SERIAL_QUERY_FAILED') }

$result = [ordered]@{
    report_version = '1.1'
    generated_at_utc = [DateTime]::UtcNow.ToString('o')
    decision = 'EVIDENCE_ONLY_NOT_APPROVED'
    machine = $env:COMPUTERNAME
    operator = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    operator_sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    target = [ordered]@{
        storage_root = $resolvedStorageRoot
        database_path = $databasePath
        admission_lock_path = $lockPath
        service_name = $ServiceName
        required_service_identity = $serviceIdentity
        required_service_sid = $serviceSid
        expected_volume_guid_path = $ExpectedVolumeGuidPath
        expected_volume_serial_number_hex = $ExpectedVolumeSerialNumber
    }
    service = $serviceFacts
    volume = $volume
    storage_root_security = $rootFacts
    database_security = $dbFacts
    admission_lock_security = $lockFacts
    local_service_access_check = Get-AccessCheckProbe -Path $resolvedStorageRoot -Sid $serviceSid
    findings = @($findings.ToArray())
    limits = @(
        'No DB, WAL, or SHM file was opened.',
        'No files or directories were created, deleted, or modified.',
        'No ACL or owner was changed.',
        'No service was started, stopped, installed, or queried for runtime status beyond SCM configuration metadata.',
        'The report does not prove absence of other processes with write access.',
        'Volume GUID path and serial are runtime observations; expected-value comparisons occur only when independently sourced values are supplied.',
        'LocalService effective access is NOT_PERFORMED; an independently approved disposable-directory token probe remains required.',
        'A full operational writer inventory remains required.'
    )
}
$result | ConvertTo-Json -Depth 12
