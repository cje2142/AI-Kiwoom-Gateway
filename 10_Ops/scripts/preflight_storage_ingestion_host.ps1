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
    }
    $databaseExists = Test-Path -LiteralPath $dbPath -PathType Leaf
    if ($databaseExists) {
        $errors.Add('Target DB already exists; preflight will not open or inspect it')
    }
} catch {
    $errors.Add($_.Exception.Message)
    $dbPath = $null
    $segmentRoot = $null
    $schemaPath = $null
    $schemaSha256 = $null
    $databaseExists = $null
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
    errors = @($errors.ToArray())
    actions_performed = @('read config', 'validate relative paths', 'read schema file and compute SHA-256')
    actions_not_performed = @('no directory creation', 'no DB open/read/write', 'no WAL/SHM access', 'no migration/bootstrap', 'no process start/stop', 'no network/Adapter/Consumer calls')
}
$result | ConvertTo-Json -Depth 6
