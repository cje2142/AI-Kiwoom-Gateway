[CmdletBinding()]
param(
    [string]$RepositoryRoot = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Resolve-RepositoryRelativePath {
    param(
        [Parameter(Mandatory = $true)][string]$Root,
        [Parameter(Mandatory = $true)][string]$RelativePath,
        [Parameter(Mandatory = $true)][string]$RequiredPrefix
    )

    if ([string]::IsNullOrWhiteSpace($RelativePath)) {
        throw 'A required relative path is empty.'
    }
    if ([IO.Path]::IsPathRooted($RelativePath)) {
        throw "Absolute paths are forbidden in this disabled Ops contract: $RelativePath"
    }
    $normalized = $RelativePath.Replace('/', '\')
    $segments = $normalized.Split([IO.Path]::DirectorySeparatorChar)
    if ($segments -contains '..' -or $segments -contains '.') {
        throw "Path traversal or dot segments are forbidden: $RelativePath"
    }

    $rootFull = [IO.Path]::GetFullPath($Root).TrimEnd([IO.Path]::DirectorySeparatorChar)
    $resolved = [IO.Path]::GetFullPath((Join-Path $rootFull $normalized))
    $required = [IO.Path]::GetFullPath((Join-Path $rootFull $RequiredPrefix)).TrimEnd([IO.Path]::DirectorySeparatorChar)
    $requiredPrefixPath = $required + [IO.Path]::DirectorySeparatorChar
    if (-not $resolved.StartsWith($requiredPrefixPath, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Resolved path is outside the approved root '$required': $resolved"
    }

    # Reject existing reparse points under the repository-relative path so a
    # junction/symlink cannot redirect the approved lexical path elsewhere.
    $cursor = $rootFull
    foreach ($segment in $segments) {
        $cursor = Join-Path $cursor $segment
        if (Test-Path -LiteralPath $cursor) {
            $item = Get-Item -LiteralPath $cursor -Force
            if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw "Reparse points are forbidden in Storage Host paths: $cursor"
            }
        }
    }
    return $resolved
}

$repo = [IO.Path]::GetFullPath($RepositoryRoot)
$configPath = Join-Path $repo '10_Ops\config\storage_ingestion_host_v0.1.json'
if (-not (Test-Path -LiteralPath $configPath -PathType Leaf)) {
    throw "Storage Host design config not found: $configPath"
}
$config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json

$errors = New-Object 'System.Collections.Generic.List[string]'
$schemaSha256 = $null
$schemaGitBlobSha = $null
$databaseExists = $null
$availableFreeBytes = $null
$aclProbePath = $null
$aclOwner = $null
$aclRuleCount = $null
foreach ($field in @('enabled', 'activation_authorized', 'production_path_allowed', 'network_start_allowed', 'oauth_allowed', 'live_subscription_allowed', 'execution_enabled', 'orders_authorized')) {
    if ([bool]$config.$field) {
        $errors.Add("$field must remain false")
    }
}
if ([string]$config.mode -ne 'SYNTHETIC_ONLY') { $errors.Add('mode must be SYNTHETIC_ONLY') }
if ([string]$config.schema_version -ne '0.2') { $errors.Add('schema_version must be 0.2') }
if ($null -ne $config.openapi_source_identity -and -not [string]::IsNullOrWhiteSpace([string]$config.openapi_source_identity)) {
    $errors.Add('Operational source identity must not be embedded in the disabled design config')
}
if (-not [string]::Equals([string]$config.collector_id, 'kiwoom-openapi-windows-futures', [StringComparison]::Ordinal)) {
    $errors.Add('collector_id does not match the reviewed logical Collector ID')
}

try {
    $dbPath = Resolve-RepositoryRelativePath -Root $repo -RelativePath ([string]$config.database_relative_path) -RequiredPrefix 'runtime_data\storage_ingestion'
    $segmentRoot = Resolve-RepositoryRelativePath -Root $repo -RelativePath ([string]$config.realtime_root_relative_path) -RequiredPrefix 'runtime_data\storage_ingestion'
    $schemaPath = Resolve-RepositoryRelativePath -Root $repo -RelativePath ([string]$config.schema_relative_path) -RequiredPrefix '04_Core\storage'
    if (-not (Test-Path -LiteralPath $schemaPath -PathType Leaf)) {
        $errors.Add("Schema file is missing: $schemaPath")
        $schemaSha256 = $null
    } else {
        $schemaText = Get-Content -LiteralPath $schemaPath -Raw -Encoding UTF8
        if ($schemaText -notmatch "VALUES \('storage_schema_version', '0\.2'\)") {
            $errors.Add('Schema file does not declare storage_schema_version 0.2')
        }
        $schemaSha256 = (Get-FileHash -LiteralPath $schemaPath -Algorithm SHA256).Hash.ToLowerInvariant()
        $schemaGitBlobSha = (& git -C $repo hash-object --path=04_Core/storage/schema_v0.2.sql -- $schemaPath).Trim()
        if ($LASTEXITCODE -ne 0) {
            $errors.Add('Unable to compute schema Git blob SHA')
        } elseif ($schemaGitBlobSha -ne [string]$config.schema_git_blob_sha) {
            $errors.Add('Schema Git blob SHA does not match the reviewed config pin')
        }
    }

    $databaseExists = Test-Path -LiteralPath $dbPath
    if ($databaseExists) {
        $errors.Add('Target DB path already exists; preflight will not open or inspect it')
    }

    $driveRoot = [IO.Path]::GetPathRoot($dbPath)
    $drive = [IO.DriveInfo]::new($driveRoot)
    if (-not $drive.IsReady) {
        $errors.Add("Storage volume is not ready: $driveRoot")
        $availableFreeBytes = $null
    } else {
        $availableFreeBytes = [long]$drive.AvailableFreeSpace
        if ($availableFreeBytes -lt [long]$config.disk_free_floor_bytes) {
            $errors.Add("Available disk space is below disk_free_floor_bytes: $availableFreeBytes")
        }
    }

    # Read the closest existing parent ACL only. This does not prove effective
    # write access for the future process token and performs no write probe.
    $aclProbePath = Split-Path -Parent $dbPath
    while ($aclProbePath -and -not (Test-Path -LiteralPath $aclProbePath -PathType Container)) {
        $nextAclProbePath = Split-Path -Parent $aclProbePath
        if ($nextAclProbePath -eq $aclProbePath) { break }
        $aclProbePath = $nextAclProbePath
    }
    if ($aclProbePath -and (Test-Path -LiteralPath $aclProbePath -PathType Container)) {
        $acl = Get-Acl -LiteralPath $aclProbePath
        $aclOwner = [string]$acl.Owner
        $aclRuleCount = @($acl.Access).Count
    } else {
        $aclOwner = $null
        $aclRuleCount = $null
    }
} catch {
    $errors.Add($_.Exception.Message)
    $dbPath = $null
    $segmentRoot = $null
    $schemaPath = $null
    $schemaSha256 = $null
    $schemaGitBlobSha = $null
    $databaseExists = $null
    $availableFreeBytes = $null
    $aclProbePath = $null
    $aclOwner = $null
    $aclRuleCount = $null
}

$result = [ordered]@{
    decision = if ($errors.Count -eq 0) { 'DISABLED_PREFLIGHT_ONLY' } else { 'BLOCKED' }
    config_enabled = [bool]$config.enabled
    activation_authorized = [bool]$config.activation_authorized
    mode = [string]$config.mode
    database_path = $dbPath
    database_exists = $databaseExists
    realtime_root = $segmentRoot
    schema_path = $schemaPath
    schema_version = [string]$config.schema_version
    schema_sha256 = $schemaSha256
    schema_git_blob_sha = $schemaGitBlobSha
    schema_git_blob_sha_expected = [string]$config.schema_git_blob_sha
    available_free_bytes = $availableFreeBytes
    required_free_bytes = [long]$config.disk_free_floor_bytes
    acl_snapshot_path = $aclProbePath
    acl_owner = $aclOwner
    acl_rule_count = $aclRuleCount
    acl_effective_write_access = 'NOT_PROVEN'
    errors = @($errors.ToArray())
    actions_performed = @('read config', 'validate relative paths and reject reparse points', 'read schema file and compute SHA-256/Git blob SHA', 'inspect target volume available space', 'read ACL metadata of nearest existing parent directory')
    actions_not_performed = @('no directory creation', 'no DB open/read/write', 'no WAL/SHM access', 'no migration/bootstrap', 'no process start/stop', 'no network/Adapter/Consumer calls')
}
$result | ConvertTo-Json -Depth 6
