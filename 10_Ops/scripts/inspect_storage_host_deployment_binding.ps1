#requires -Version 5.1
<#
.SYNOPSIS
  Read-only binding inspection for an exact Storage Host candidate, SCM service
  ImagePath and Activation manifest. Never repairs mismatches.

Reads only: Git candidate inspector output, Win32_Service via CIM, Activation
JSON bytes. Does not invoke the Manager or access Adapter, Consumer, endpoints,
DB/WAL/SHM/Raw/Cursor, IdentityFile, ACL mutation, volume identity, service
lifecycle, processes, orders, or package installation.

Output is sanitized booleans and bounded error codes only.
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$RepositoryRoot,
  [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-f]{40}$')][string]$ExpectedHead,
  [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$ExpectedBranch,
  [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$GitInspectorPath,
  [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$ServiceName,
  [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$ActivationPath
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Normalize-Path([string]$Value) {
  $expanded = [Environment]::ExpandEnvironmentVariables($Value.Trim())
  return [IO.Path]::GetFullPath($expanded).TrimEnd([IO.Path]::DirectorySeparatorChar,[IO.Path]::AltDirectorySeparatorChar)
}
function Same-Path([string]$Left,[string]$Right) {
  return [string]::Equals((Normalize-Path $Left),(Normalize-Path $Right),[StringComparison]::OrdinalIgnoreCase)
}
function Parse-ScmImagePath([string]$Value) {
  # Parse Windows command line quoting/backslash escaping without executing it.
  $items = New-Object 'System.Collections.Generic.List[string]'
  $buffer = New-Object System.Text.StringBuilder
  $quoted = $false
  $i = 0
  while ($i -lt $Value.Length) {
    if (-not $quoted -and [char]::IsWhiteSpace($Value[$i])) {
      if ($buffer.Length -gt 0) { [void]$items.Add($buffer.ToString()); [void]$buffer.Clear() }
      $i++; continue
    }
    if ($Value[$i] -eq [char]92) {
      $start = $i
      while ($i -lt $Value.Length -and $Value[$i] -eq [char]92) { $i++ }
      $count = $i - $start
      if ($i -lt $Value.Length -and $Value[$i] -eq '"') {
        if (($count % 2) -eq 1) {
          if ($count -gt 1) { [void]$buffer.Append(('\' * [int][Math]::Floor($count / 2))) }
          [void]$buffer.Append('"'); $i++
        } else {
          if ($count -gt 0) { [void]$buffer.Append(('\' * [int]($count / 2))) }
          $quoted = -not $quoted; $i++
        }
      } else {
        if ($count -gt 0) { [void]$buffer.Append(('\' * $count)) }
      }
      continue
    }
    if ($Value[$i] -eq '"') { $quoted = -not $quoted; $i++; continue }
    [void]$buffer.Append($Value[$i]); $i++
  }
  if ($quoted) { throw 'IMAGEPATH_QUOTES_INVALID' }
  if ($buffer.Length -gt 0) { [void]$items.Add($buffer.ToString()) }
  return ,$items.ToArray()
}
function Unique-Argument([string[]]$ArgsList,[string]$Name) {
  $found = New-Object 'System.Collections.Generic.List[string]'
  for ($n=0; $n -lt $ArgsList.Length; $n++) {
    if ($ArgsList[$n] -ceq $Name) {
      if (($n + 1) -ge $ArgsList.Length -or $ArgsList[$n+1].StartsWith('--')) { throw 'ARGUMENT_VALUE_MISSING' }
      [void]$found.Add($ArgsList[$n+1])
    } elseif ($ArgsList[$n].StartsWith($Name + '=',[StringComparison]::Ordinal)) {
      [void]$found.Add($ArgsList[$n].Substring($Name.Length+1))
    }
  }
  if ($found.Count -ne 1 -or [string]::IsNullOrWhiteSpace($found[0])) { throw 'ARGUMENT_MISSING_DUPLICATE_OR_EMPTY' }
  return $found[0]
}

$outcome = [ordered]@{
  decision='REJECTED'
  candidate_head_expected=$false
  candidate_git_clean=$false
  scm_service_found=$false
  scm_entrypoint_matches_candidate=$false
  scm_repository_root_matches_candidate=$false
  activation_root_matches_candidate=$false
  activation_scm_pin_matches_installed_pin=$false
  binding_match=$false
  error_code='INSPECTION_NOT_COMPLETED'
}
try {
  foreach ($path in @($RepositoryRoot,$GitInspectorPath,$ActivationPath)) {
    if (-not [IO.Path]::IsPathRooted($path)) { throw 'INPUT_PATH_NOT_ABSOLUTE' }
  }
  $candidate = Normalize-Path $RepositoryRoot
  $activationFile = Normalize-Path $ActivationPath

  if (-not (Test-Path -LiteralPath $GitInspectorPath -PathType Leaf)) { throw 'GIT_INSPECTOR_MISSING' }
  $gitOutput = @(& powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $GitInspectorPath -RepositoryRoot $candidate -ExpectedHead $ExpectedHead -ExpectedBranch $ExpectedBranch 2>$null)
  $gitExit = $LASTEXITCODE
  if ($gitExit -ne 0) { throw 'GIT_CANDIDATE_REJECTED' }
  $jsonOutput = @($gitOutput | Where-Object { ([string]$_).Trim().StartsWith('{') })
  if ($jsonOutput.Count -ne 1) { throw 'GIT_INSPECTOR_OUTPUT_INVALID' }
  $gitResult = ConvertFrom-Json -InputObject ([string]$jsonOutput[0]) -ErrorAction Stop
  if ($gitResult.decision -cne 'ACCEPTED' -or $gitResult.head_match -ne $true -or $gitResult.clean -ne $true -or $gitResult.git_checks_passed -ne $true) {
    throw 'GIT_CANDIDATE_REJECTED'
  }
  $outcome.candidate_head_expected = $true
  $outcome.candidate_git_clean = $true

  $escapedServiceName = $ServiceName.Replace("'","''")
  $services = @(Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $escapedServiceName) -ErrorAction Stop)
  if ($services.Count -ne 1) { throw 'SCM_SERVICE_MISSING_OR_AMBIGUOUS' }
  $outcome.scm_service_found = $true

  $tokens = @(Parse-ScmImagePath ([string]$services[0].PathName))
  if ($tokens.Count -lt 2) { throw 'SCM_IMAGEPATH_INVALID' }
  $entryMatches = @($tokens | Where-Object { $_ -match '(^|[\/])storage_host_service_entrypoint\.py$' })
  if ($entryMatches.Count -ne 1) { throw 'SCM_ENTRYPOINT_MISSING_OR_DUPLICATE' }
  $entryIndex = [Array]::IndexOf($tokens,[string]$entryMatches[0])
  if ($entryIndex -lt 1) { throw 'SCM_IMAGEPATH_INVALID' }
  $arguments = @()
  if (($entryIndex+1) -lt $tokens.Count) { $arguments = @($tokens[($entryIndex+1)..($tokens.Count-1)]) }
  $repoArg = Unique-Argument -ArgsList $arguments -Name '--repository-root'

  $expectedEntry = Join-Path $candidate '04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py'
  $outcome.scm_entrypoint_matches_candidate = Same-Path ([string]$entryMatches[0]) $expectedEntry
  $outcome.scm_repository_root_matches_candidate = Same-Path $repoArg $candidate

  if (-not (Test-Path -LiteralPath $activationFile -PathType Leaf)) { throw 'ACTIVATION_FILE_MISSING' }
  $activationBytes = [IO.File]::ReadAllBytes($activationFile)
  $activationText = [Text.Encoding]::UTF8.GetString($activationBytes)
  try { $activation = ConvertFrom-Json -InputObject $activationText -ErrorAction Stop }
  catch { throw 'ACTIVATION_FILE_MALFORMED' }
  if ([string]::IsNullOrWhiteSpace([string]$activation.repository_root) -or
      [string]::IsNullOrWhiteSpace([string]$activation.activation_sha256)) { throw 'ACTIVATION_REQUIRED_FIELD_MISSING' }

  $outcome.activation_root_matches_candidate = Same-Path ([string]$activation.repository_root) $candidate
  $sha = [Security.Cryptography.SHA256]::Create()
  try {
    $actualDigest = [BitConverter]::ToString($sha.ComputeHash($activationBytes)).Replace('-','').ToLowerInvariant()
  } finally { $sha.Dispose() }
  $outcome.activation_scm_pin_matches_installed_pin = ($actualDigest -ceq ([string]$activation.activation_sha256).ToLowerInvariant())

  $all = $outcome.candidate_head_expected -and $outcome.candidate_git_clean -and
    $outcome.scm_service_found -and $outcome.scm_entrypoint_matches_candidate -and
    $outcome.scm_repository_root_matches_candidate -and $outcome.activation_root_matches_candidate -and
    $outcome.activation_scm_pin_matches_installed_pin
  $outcome.binding_match = [bool]$all
  if ($all) { $outcome.decision='ACCEPTED'; $outcome.error_code=$null }
  else { $outcome.error_code='DEPLOYMENT_BINDING_MISMATCH' }
} catch {
  $message = [string]$_.Exception.Message
  $map = @{
    'INPUT_PATH_NOT_ABSOLUTE'='INPUT_PATH_NOT_ABSOLUTE'
    'GIT_INSPECTOR_MISSING'='GIT_INSPECTOR_MISSING'
    'GIT_CANDIDATE_REJECTED'='GIT_CANDIDATE_REJECTED'
    'GIT_INSPECTOR_OUTPUT_INVALID'='GIT_INSPECTOR_OUTPUT_INVALID'
    'SCM_SERVICE_MISSING_OR_AMBIGUOUS'='SCM_SERVICE_MISSING_OR_AMBIGUOUS'
    'SCM_ENTRYPOINT_MISSING_OR_DUPLICATE'='SCM_IMAGEPATH_INVALID'
    'SCM_IMAGEPATH_INVALID'='SCM_IMAGEPATH_INVALID'
    'IMAGEPATH_QUOTES_INVALID'='SCM_IMAGEPATH_INVALID'
    'ARGUMENT_VALUE_MISSING'='SCM_IMAGEPATH_INVALID'
    'ARGUMENT_MISSING_DUPLICATE_OR_EMPTY'='SCM_IMAGEPATH_INVALID'
    'ACTIVATION_FILE_MISSING'='ACTIVATION_FILE_MISSING'
    'ACTIVATION_FILE_MALFORMED'='ACTIVATION_INVALID'
    'ACTIVATION_REQUIRED_FIELD_MISSING'='ACTIVATION_INVALID'
  }
  if ($map.ContainsKey($message)) { $outcome.error_code=$map[$message] } else { $outcome.error_code='INSPECTION_FAILED' }
}
$outcome | ConvertTo-Json -Compress
if ($outcome.decision -cne 'ACCEPTED') { exit 1 }
exit 0
