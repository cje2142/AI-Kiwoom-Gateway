[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$StorageRoot,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$ExpectedVolumeIdentity,

    [string]$ServiceName = 'AIKiwoomStorageHost',

    [string]$DatabaseFileName = 'storage_raw.sqlite3'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$serviceSid = 'S-1-5-19'
$serviceIdentity = 'NT AUTHORITY\LOCAL SERVICE'
$databasePath = Join-Path $StorageRoot $DatabaseFileName
$lockPath = "$databasePath.writer.lock"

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

    $service = Get-CimInstance -ClassName Win32_Service -Filter "Name='$Name'" -ErrorAction Stop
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

function Get-AccessCheckProbe {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Sid
    )

    # This is a descriptor-based AccessCheck for a supplied SID. It does not
    # impersonate LocalService and does not attempt an actual file create/write.
    # It is evidence about the current security descriptor, not a write probe.
    try {
        $acl = Get-Acl -LiteralPath $Path
        $security = New-Object Security.AccessControl.RawSecurityDescriptor(
            $acl.GetSecurityDescriptorSddlForm(
                [Security.AccessControl.AccessControlSections]::Access
            )
        )
        $descriptor = New-Object byte[] $security.BinaryLength
        $security.GetBinaryForm($descriptor, 0)

        $sidObject = New-Object Security.Principal.SecurityIdentifier($Sid)
        $sidBytes = New-Object byte[] $sidObject.BinaryLength
        $sidObject.GetBinaryForm($sidBytes, 0)

        Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

public static class StorageAclAccessCheck
{
    [StructLayout(LayoutKind.Sequential)]
    public struct GENERIC_MAPPING
    {
        public uint GenericRead;
        public uint GenericWrite;
        public uint GenericExecute;
        public uint GenericAll;
    }

    [DllImport("advapi32.dll", SetLastError=true)]
    public static extern bool ConvertStringSidToSid(
        string StringSid, out IntPtr Sid);

    [DllImport("advapi32.dll", SetLastError=true)]
    public static extern bool AccessCheck(
        IntPtr pSecurityDescriptor,
        IntPtr ClientToken,
        uint DesiredAccess,
        ref GENERIC_MAPPING GenericMapping,
        IntPtr PrivilegeSet,
        ref uint PrivilegeSetLength,
        out uint GrantedAccess,
        out bool AccessStatus);

    [DllImport("kernel32.dll", SetLastError=true)]
    public static extern IntPtr LocalFree(IntPtr hMem);
}
'@ -ErrorAction Stop

        $sddl = $acl.GetSecurityDescriptorSddlForm(
            [Security.AccessControl.AccessControlSections]::Access
        )
        $sdPointer = [Runtime.InteropServices.Marshal]::AllocHGlobal($descriptor.Length)
        [Runtime.InteropServices.Marshal]::Copy($descriptor, 0, $sdPointer, $descriptor.Length)

        $sidPointer = [IntPtr]::Zero
        if (-not [StorageAclAccessCheck]::ConvertStringSidToSid($Sid, [ref]$sidPointer)) {
            throw (New-Object ComponentModel.Win32Exception(
                [Runtime.InteropServices.Marshal]::GetLastWin32Error()
            ))
        }

        try {
            # AccessCheck requires a token, not a SID. Do not fabricate one.
            # We deliberately report the DACL facts and explicit limitation
            # rather than substituting the current operator's token.
            return [ordered]@{
                sid = $Sid
                result = 'NOT_PERFORMED'
                reason = 'A real LocalService access token is required for an authoritative AccessCheck; this script does not impersonate or start the service.'
                dacl_sddl = $sddl
            }
        } finally {
            if ($sidPointer -ne [IntPtr]::Zero) {
                [StorageAclAccessCheck]::LocalFree($sidPointer) | Out-Null
            }
            if ($sdPointer -ne [IntPtr]::Zero) {
                [Runtime.InteropServices.Marshal]::FreeHGlobal($sdPointer)
            }
        }
    } catch {
        return [ordered]@{
            sid = $Sid
            result = 'ERROR'
            reason = $_.Exception.Message
        }
    }
}

$rootFacts = Get-PathFacts -Path $StorageRoot
$dbFacts = Get-PathFacts -Path $databasePath
$lockFacts = Get-PathFacts -Path $lockPath
$serviceFacts = Get-ServiceIdentityFacts -Name $ServiceName

$volume = $null
try {
    $root = [IO.Path]::GetPathRoot($StorageRoot)
    $drive = [IO.DriveInfo]::new($root)
    $volume = [ordered]@{
        drive_root = $root
        volume_label = $drive.VolumeLabel
        drive_format = $drive.DriveFormat
        is_ready = $drive.IsReady
        available_free_bytes = if ($drive.IsReady) { [long]$drive.AvailableFreeSpace } else { $null }
        expected_volume_identity = $ExpectedVolumeIdentity
        note = 'This does not independently prove the Win32 volume GUID/path identity pin.'
    }
} catch {
    $volume = [ordered]@{ error = $_.Exception.Message }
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

$result = [ordered]@{
    report_version = '1.0'
    generated_at_utc = [DateTime]::UtcNow.ToString('o')
    decision = 'EVIDENCE_ONLY_NOT_APPROVED'
    machine = $env:COMPUTERNAME
    operator = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    operator_sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    target = [ordered]@{
        storage_root = $StorageRoot
        database_path = $databasePath
        admission_lock_path = $lockPath
        service_name = $ServiceName
        required_service_identity = $serviceIdentity
        required_service_sid = $serviceSid
        expected_volume_identity = $ExpectedVolumeIdentity
    }
    service = $serviceFacts
    volume = $volume
    storage_root_security = $rootFacts
    database_security = $dbFacts
    admission_lock_security = $lockFacts
    local_service_access_check = [ordered]@{
        sid = $serviceSid
        result = 'NOT_PERFORMED'
        reason = 'This read-only script does not impersonate LocalService and does not start or query the service process token.'
    }
    findings = @($findings.ToArray())
    limits = @(
        'No DB, WAL, or SHM file was opened.',
        'No files or directories were created, deleted, or modified.',
        'No ACL or owner was changed.',
        'No service was started, stopped, installed, or queried for runtime status beyond SCM configuration metadata.',
        'The report does not prove absence of other processes with write access.',
        'A full writer inventory and an owner-approved non-production effective-access probe are still required.'
    )
}
$result | ConvertTo-Json -Depth 12
