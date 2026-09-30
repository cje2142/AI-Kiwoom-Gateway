param(
    [switch]$Json,
    [switch]$PersistManifest
)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")

$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

$policyPath = Join-Path $repo "10_Ops\config\retention_archive_policy_v0.1.json"
if (-not (Test-Path $policyPath)) {
    throw "Retention/archive policy missing"
}
$policy = Get-Content -Raw $policyPath | ConvertFrom-Json

if ($policy.validation_automatic_deletion_allowed -ne $false) {
    throw "Validation evidence automatic deletion must remain disabled"
}
if ([string]$policy.validation_archive_mode -ne "INVENTORY_ONLY") {
    throw "Validation archive mode must remain INVENTORY_ONLY"
}
if ($policy.archive_transport_configured -ne $false) {
    throw "Archive transport must remain unconfigured"
}
if ($policy.archive_destination_configured -ne $false) {
    throw "Archive destination must remain unconfigured"
}

$validationRoot = Join-Path $repo ([string]$policy.validation_root)
$files = @()
if (Test-Path $validationRoot) {
    $files = @(Get-ChildItem -Path $validationRoot -File -Recurse -ErrorAction SilentlyContinue |
        Sort-Object FullName)
}

$entries = [System.Collections.Generic.List[object]]::new()
$totalBytes = 0L
foreach ($file in $files) {
    $hash = (Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $rootFull = [IO.Path]::GetFullPath($validationRoot).TrimEnd("\")
    $fileFull = [IO.Path]::GetFullPath($file.FullName)
    if (-not $fileFull.StartsWith($rootFull + "\", [StringComparison]::OrdinalIgnoreCase)) {
        throw "Validation evidence file escaped validation root"
    }
    $relative = $fileFull.Substring($rootFull.Length).TrimStart("\")
    $entries.Add([ordered]@{
        relative_path = $relative
        size_bytes = [long]$file.Length
        last_write_utc = $file.LastWriteTimeUtc.ToString("o")
        sha256 = $hash
    })
    $totalBytes += [long]$file.Length
}

$summary = [ordered]@{
    schema_version = "0.1"
    generated_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    mode = "INVENTORY_ONLY"
    validation_root = "runtime_data/validation"
    automatic_deletion_allowed = $false
    archive_transport_configured = $false
    archive_destination_configured = $false
    source_delete_after_archive = $false
    file_count = $entries.Count
    total_bytes = $totalBytes
    checksum_algorithm = "SHA256"
    files = @($entries)
    production_data_modified = $false
}

$manifestPath = $null
if ($PersistManifest) {
    $manifestRoot = Join-Path $paths.Root "archive_inventory"
    if (-not (Test-Path $manifestRoot)) {
        New-Item -ItemType Directory -Path $manifestRoot -Force | Out-Null
    }
    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $manifestPath = Join-Path $manifestRoot ("validation_inventory_" + $stamp + ".json")
    $summary | ConvertTo-Json -Depth 8 | Set-Content -Path $manifestPath -Encoding UTF8
    Write-OpsLog $paths ("VALIDATION_INVENTORY files=" + $summary.file_count +
        " bytes=" + $summary.total_bytes +
        " mode=" + $summary.mode)
}

if ($Json) {
    $summary | ConvertTo-Json -Depth 8
    exit 0
}

Write-Host "Validation Evidence Inventory"
Write-Host ("Mode        : " + $summary.mode)
Write-Host ("Files       : " + $summary.file_count)
Write-Host ("Bytes       : " + $summary.total_bytes)
Write-Host ("Delete      : DISABLED")
Write-Host ("Transport   : NOT CONFIGURED")
Write-Host ("Destination : NOT CONFIGURED")
if ($null -ne $manifestPath) {
    Write-Host ("Manifest    : local gitignored ops/archive_inventory")
}
exit 0
