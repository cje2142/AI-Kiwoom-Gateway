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

# Keep the volume GUID path and filesystem volume serial as separate values.
$serviceIdentity = 'NT AUTHORITY\LOCAL SERVICE'
$serviceSid = 'S-1-5-19'
if ([string]::IsNullOrWhiteSpace($StorageRoot)) {
    throw 'StorageRoot must not be blank.'
}

$resolvedStorageRoot = [IO.Path]::GetFullPath($StorageRoot)
$driveRoot = [IO.Path]::GetPathRoot($resolvedStorageRoot)
$databasePath = Join-Path $resolvedStorageRoot $DatabaseFileName
$lockPath = "$databasePath.writer.lock"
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
        $ruleList = @()
        foreach ($rule in $acl.Access) {
            $sidValue = $null
            try {
                $sidValue = $rule.IdentityReference.Translate(
                    [Security.Principal.SecurityIdentifier]
                ).Value
            } catch {
                $sidValue = $null
            }

            $ruleFacts = [ordered]@{
                identity = [string]$rule.IdentityReference
                sid = $sidValue
                access_control_type = [string]$rule.AccessControlType
                rights = [string]$rule.FileSystemRights
                inheritance = [string]$rule.InheritanceFlags
                propagation = [string]$rule.PropagationFlags
                is_inherited = [bool]$rule.IsInherited
            }
            $ruleList += $ruleFacts
        }
        $rules = @($ruleList)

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

    # Validate supplied expected values before comparing. The serial is the
    # eight-digit hexadecimal Win32 volume serial, not a disk hardware ID.
    $expectedGuid = $null
    if (-not [string]::IsNullOrWhiteSpace($ExpectedGuidPath)) {
        $expectedGuid = $ExpectedGuidPath.Trim().TrimEnd([char]'\')
        if ($expectedGuid -notmatch '^\\\\\?\\Volume\{[0-9A-Fa-f]{8}(-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}\}$') {
            throw 'ExpectedVolumeGuidPath must be a Win32 volume GUID path such as \\?\Volume{GUID}\.'
        }
    }

    $expectedSerial = $null
    if (-not [string]::IsNullOrWhiteSpace($ExpectedSerialNumber)) {
        $expectedSerial = $ExpectedSerialNumber.Trim().ToUpperInvariant()
        if ($expectedSerial.StartsWith('0X')) { $expectedSerial = $expectedSerial.Substring(2) }
        $expectedSerial = $expectedSerial.Replace('-', '').Replace(':', '').Replace(' ', '')
        if ($expectedSerial -notmatch '^[0-9A-F]{1,8}$') {
            throw 'ExpectedVolumeSerialNumber must be a 1-to-8 digit hexadecimal Win32 volume serial number.'
        }
        $expectedSerial = $expectedSerial.PadLeft(8, '0')
    }

    $driveLetter = $Root.Substring(0, 2).ToUpperInvariant()
    $volumeMatches = @(Get-CimInstance -ClassName Win32_Volume -Filter "DriveLetter='$driveLetter'" -ErrorAction Stop)
    if ($volumeMatches.Count -ne 1) {
        throw "Expected exactly one Win32_Volume for $driveLetter; found $($volumeMatches.Count)."
    }

    $volumeRecord = $volumeMatches[0]
    $actualGuid = ([string]$volumeRecord.DeviceID).Trim().TrimEnd([char]'\')
    if ([string]::IsNullOrWhiteSpace($actualGuid)) {
        throw "Win32_Volume returned no DeviceID for $driveLetter."
    }
    if ($actualGuid -notmatch '^\\\\\?\\Volume\{[0-9A-Fa-f]{8}(-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}\}$') {
        throw "Win32_Volume returned an unexpected DeviceID format for $driveLetter."
    }

    if ($null -eq $volumeRecord.SerialNumber) {
        throw "Win32_Volume returned no SerialNumber for $driveLetter."
    }
    $serialValue = [uint64]$volumeRecord.SerialNumber
    if ($serialValue -gt [uint32]::MaxValue) {
        throw 'Win32_Volume SerialNumber is outside the UInt32 range.'
    }
    $actualSerialHex = '{0:X8}' -f [uint32]$serialValue

    $guidComparison = 'NOT_SUPPLIED'
    if ($null -ne $expectedGuid) {
        if ($actualGuid.Equals($expectedGuid, [StringComparison]::OrdinalIgnoreCase)) {
            $guidComparison = 'MATCH'
        } else {
            $guidComparison = 'MISMATCH'
        }
    }

    $serialComparison = 'NOT_SUPPLIED'
    if ($null -ne $expectedSerial) {
        if ($actualSerialHex -eq $expectedSerial) {
            $serialComparison = 'MATCH'
        } else {
            $serialComparison = 'MISMATCH'
        }
    }

    # A combined identity match requires both independently sourced values.
    $hasCompleteExpectedIdentity = ($null -ne $expectedGuid -and $null -ne $expectedSerial)
    $identityComparison = 'NOT_SUPPLIED'
    if ($guidComparison -eq 'MISMATCH' -or $serialComparison -eq 'MISMATCH') {
        $identityComparison = 'MISMATCH'
    } elseif ($hasCompleteExpectedIdentity -and
        $guidComparison -eq 'MATCH' -and $serialComparison -eq 'MATCH') {
        $identityComparison = 'MATCH'
    }

    return [ordered]@{
        drive_root = $Root
        drive_letter = $driveLetter
        volume_guid_path = $actualGuid
        volume_serial_number_hex = $actualSerialHex
        volume_serial_number_decimal = $serialValue
        volume_label = [string]$volumeRecord.Label
        filesystem = [string]$volumeRecord.FileSystem
        capacity_bytes = [uint64]$volumeRecord.Capacity
        free_space_bytes = [uint64]$volumeRecord.FreeSpace
        expected_volume_guid_path = $expectedGuid
        expected_volume_serial_number_hex = $expectedSerial
        guid_comparison = $guidComparison
        serial_comparison = $serialComparison
        identity_comparison = $identityComparison
        source = 'Win32_Volume via Get-CimInstance'
        note = 'DeviceID is the current volume GUID path; SerialNumber is the 32-bit Windows volume serial. Neither is a physical-disk hardware serial.'
    }
}

$rootFacts = Get-PathFacts -Path $resolvedStorageRoot
$dbFacts = Get-PathFacts -Path $databasePath
$lockFacts = Get-PathFacts -Path $lockPath
$serviceFacts = Get-ServiceIdentityFacts -Name $ServiceName

$volume = $null
try {
    $volume = Get-VolumeIdentityFacts -Root $driveRoot -ExpectedGuidPath $ExpectedVolumeGuidPath -ExpectedSerialNumber $ExpectedVolumeSerialNumber
    $volume.is_ready = $true
} catch {
    $volume = [ordered]@{
        drive_root = $driveRoot
        identity_query_error = $_.Exception.Message
        volume_guid_path = $null
        volume_serial_number_hex = $null
        volume_guid_query_succeeded = $false
        volume_serial_query_succeeded = $false
        guid_comparison = 'NOT_COMPARABLE'
        serial_comparison = 'NOT_COMPARABLE'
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
if ($volume.identity_comparison -eq 'MISMATCH') { $findings.Add('VOLUME_IDENTITY_MISMATCH') }
if ($volume.identity_comparison -eq 'NOT_COMPARABLE') { $findings.Add('VOLUME_IDENTITY_NOT_COMPARABLE') }
if ($volume.identity_comparison -eq 'NOT_SUPPLIED') { $findings.Add('VOLUME_IDENTITY_EXPECTED_VALUE_NOT_SUPPLIED') }
if (-not $volume.volume_guid_path) { $findings.Add('VOLUME_GUID_QUERY_FAILED') }
if (-not $volume.volume_serial_number_hex) { $findings.Add('VOLUME_SERIAL_QUERY_FAILED') }
if ($volume.guid_comparison -eq 'MISMATCH') { $findings.Add('VOLUME_GUID_PATH_MISMATCH') }
if ($volume.serial_comparison -eq 'MISMATCH') { $findings.Add('VOLUME_SERIAL_NUMBER_MISMATCH') }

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
        'Volume GUID path and serial are runtime observations from Win32_Volume; expected-value comparisons occur only when independently sourced values are supplied.',
        'Volume serial number is a filesystem volume serial, not a physical disk hardware serial or immutable device identity.',
        'LocalService effective access is NOT_PERFORMED; an independently approved disposable-directory token probe remains required.',
        'A full operational writer inventory remains required.'
    )
}
$result | ConvertTo-Json -Depth 12
