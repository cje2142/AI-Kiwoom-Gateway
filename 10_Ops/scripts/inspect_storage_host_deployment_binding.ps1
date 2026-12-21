#requires -Version 5.1
<#
.SYNOPSIS
  Read-only binding inspection for an exact Storage Host candidate, SCM
  ImagePath and Activation manifest. It never repairs a mismatch.

Reads only:
  - Existing Git-only candidate inspector result.
  - Win32_Service configuration through Get-CimInstance.
  - Existing Activation JSON bytes and SHA-256.

Does not invoke the deployment Manager. Does not access Adapter, Consumer,
HTTP endpoints, DB/WAL/SHM/Raw/Cursor, IdentityFile, ACL mutation, volume
identity, processes, service lifecycle, orders, or package installation.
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
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest

function Normalize-Path([string]$Value) {
  $expanded=[Environment]::ExpandEnvironmentVariables($Value.Trim())
  return [IO.Path]::GetFullPath($expanded).TrimEnd([IO.Path]::DirectorySeparatorChar,[IO.Path]::AltDirectorySeparatorChar)
}
function Same-Path([string]$Left,[string]$Right) {
  return [string]::Equals((Normalize-Path $Left),(Normalize-Path $Right),[StringComparison]::OrdinalIgnoreCase)
}
function Parse-CommandLine([string]$Value) {
  $items=New-Object 'System.Collections.Generic.List[string]'
  $buffer=New-Object System.Text.StringBuilder
  $quoted=$false
  $i=0
  while($i -lt $Value.Length) {
    if(-not $quoted -and [char]::IsWhiteSpace($Value[$i])) {
      if($buffer.Length -gt 0){[void]$items.Add($buffer.ToString());[void]$buffer.Clear()}
      $i++;continue
    }
    if($Value[$i] -eq [char]92) {
      $start=$i
      while($i -lt $Value.Length -and $Value[$i] -eq [char]92){$i++}
      $count=$i-$start
      if($i -lt $Value.Length -and $Value[$i] -eq '"') {
        if(($count%2)-eq 1) {
          if($count -gt 1){[void]$buffer.Append(('\' * [int][Math]::Floor($count/2)))}
          [void]$buffer.Append('"');$i++
        } else {
          if($count -gt 0){[void]$buffer.Append(('\' * [int]($count/2)))}
          $quoted=-not $quoted;$i++
        }
      } else {
        if($count -gt 0){[void]$buffer.Append(('\' * $count))}
      }
      continue
    }
    if($Value[$i] -eq '"'){$quoted=-not $quoted;$i++;continue}
    [void]$buffer.Append($Value[$i]);$i++
  }
  if($quoted){throw 'SCM_IMAGEPATH_QUOTES_INVALID'}
  if($buffer.Length -gt 0){[void]$items.Add($buffer.ToString())}
  return ,$items.ToArray()
}
function Unique-Argument([string[]]$Items,[string]$Name) {
  $found=New-Object 'System.Collections.Generic.List[string]'
  for($n=0;$n -lt $Items.Length;$n++){
    if($Items[$n] -ceq $Name){
      if(($n+1)-ge $Items.Length -or $Items[$n+1].StartsWith('--')){throw 'SCM_ARGUMENT_INVALID'}
      [void]$found.Add($Items[$n+1])
    } elseif($Items[$n].StartsWith($Name+'=',[StringComparison]::Ordinal)) {
      [void]$found.Add($Items[$n].Substring($Name.Length+1))
    }
  }
  if($found.Count -ne 1 -or [string]::IsNullOrWhiteSpace($found[0])){throw 'SCM_ARGUMENT_MISSING_DUPLICATE_OR_EMPTY'}
  return $found[0]
}

$result=[ordered]@{
  decision='REJECTED'
  candidate_head_expected=$false
  candidate_git_clean=$false
  scm_service_found=$false
  scm_executable_matches_runtime=$false
  scm_entrypoint_matches_candidate=$false
  scm_repository_root_matches_candidate=$false
  scm_activation_path_matches_supplied_file=$false
  scm_activation_pin_matches_file=$false
  activation_root_matches_candidate=$false
  activation_entrypoint_hash_matches_candidate=$false
  binding_match=$false
  error_code='INSPECTION_NOT_COMPLETED'
}
try {
  foreach($inputPath in @($RepositoryRoot,$GitInspectorPath,$ActivationPath)){
    if(-not [IO.Path]::IsPathRooted($inputPath)){throw 'INPUT_PATH_NOT_ABSOLUTE'}
  }
  $candidate=Normalize-Path $RepositoryRoot
  $activationFile=Normalize-Path $ActivationPath

  if(-not (Test-Path -LiteralPath $GitInspectorPath -PathType Leaf)){throw 'GIT_INSPECTOR_MISSING'}
  $gitOutput=@(& powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $GitInspectorPath -RepositoryRoot $candidate -ExpectedHead $ExpectedHead -ExpectedBranch $ExpectedBranch 2>$null)
  $gitExit=$LASTEXITCODE
  if($gitExit -ne 0){throw 'GIT_CANDIDATE_REJECTED'}
  $gitJson=@($gitOutput|Where-Object{([string]$_).Trim().StartsWith('{')})
  if($gitJson.Count -ne 1){throw 'GIT_INSPECTOR_OUTPUT_INVALID'}
  $git=ConvertFrom-Json -InputObject ([string]$gitJson[0]) -ErrorAction Stop
  if($git.decision -cne 'ACCEPTED' -or $git.head_match -ne $true -or $git.clean -ne $true -or $git.git_checks_passed -ne $true){throw 'GIT_CANDIDATE_REJECTED'}
  $result.candidate_head_expected=$true
  $result.candidate_git_clean=$true

  $escapedName=$ServiceName.Replace("'","''")
  $services=@(Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $escapedName) -ErrorAction Stop)
  if($services.Count -ne 1){throw 'SCM_SERVICE_MISSING_OR_AMBIGUOUS'}
  $result.scm_service_found=$true
  $tokens=@(Parse-CommandLine ([string]$services[0].PathName))
  if($tokens.Count -lt 2){throw 'SCM_IMAGEPATH_INVALID'}

  # The entrypoint token must occur exactly once and be rooted inside candidate.
  $entryTokens=@($tokens|Where-Object{$_ -match '(^|[\\/])storage_host_service_entrypoint\.py$'})
  if($entryTokens.Count -ne 1){throw 'SCM_ENTRYPOINT_MISSING_OR_DUPLICATE'}
  $entryIndex=[Array]::IndexOf($tokens,[string]$entryTokens[0])
  if($entryIndex -lt 1){throw 'SCM_IMAGEPATH_INVALID'}
  $argsAfterEntry=@()
  if(($entryIndex+1)-lt $tokens.Count){$argsAfterEntry=@($tokens[($entryIndex+1)..($tokens.Count-1)])}

  $activationArg=Unique-Argument -Items $argsAfterEntry -Name '--activation-file'
  $activationPin=Unique-Argument -Items $argsAfterEntry -Name '--activation-sha256'
  $repositoryArg=Unique-Argument -Items $argsAfterEntry -Name '--repository-root'

  $runtimePath=Normalize-Path $tokens[0]
  $entrypointPath=Normalize-Path ([string]$entryTokens[0])
  $result.scm_executable_matches_runtime=(
    [string]::Equals([IO.Path]::GetFileName($runtimePath),'python.exe',[StringComparison]::OrdinalIgnoreCase) -and
    (Test-Path -LiteralPath $runtimePath -PathType Leaf)
  )
  $expectedEntry=Join-Path $candidate '04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py'
  $result.scm_entrypoint_matches_candidate=Same-Path $entrypointPath $expectedEntry
  $result.scm_repository_root_matches_candidate=Same-Path $repositoryArg $candidate
  $result.scm_activation_path_matches_supplied_file=Same-Path $activationArg $activationFile

  if(-not (Test-Path -LiteralPath $activationFile -PathType Leaf)){throw 'ACTIVATION_FILE_MISSING'}
  $activationBytes=[IO.File]::ReadAllBytes($activationFile)
  $activationText=[Text.Encoding]::UTF8.GetString($activationBytes)
  try{$activation=ConvertFrom-Json -InputObject $activationText -ErrorAction Stop}
  catch{throw 'ACTIVATION_FILE_MALFORMED'}
  if([string]::IsNullOrWhiteSpace([string]$activation.repository_root) -or
     [string]::IsNullOrWhiteSpace([string]$activation.entrypoint_sha256) -or
     [string]::IsNullOrWhiteSpace([string]$activationPin)){throw 'ACTIVATION_REQUIRED_FIELD_MISSING'}

  $result.activation_root_matches_candidate=Same-Path ([string]$activation.repository_root) $candidate
  $sha=[Security.Cryptography.SHA256]::Create()
  try{$actualActivationHash=[BitConverter]::ToString($sha.ComputeHash($activationBytes)).Replace('-','').ToLowerInvariant()}
  finally{$sha.Dispose()}
  $result.scm_activation_pin_matches_file=($actualActivationHash -ceq $activationPin.ToLowerInvariant())

  $entrypointBytes=[IO.File]::ReadAllBytes($entrypointPath)
  $entryHasher=[Security.Cryptography.SHA256]::Create()
  try{$actualEntryHash=[BitConverter]::ToString($entryHasher.ComputeHash($entrypointBytes)).Replace('-','').ToLowerInvariant()}
  finally{$entryHasher.Dispose()}
  $result.activation_entrypoint_hash_matches_candidate=($actualEntryHash -ceq ([string]$activation.entrypoint_sha256).ToLowerInvariant())

  $all=$result.candidate_head_expected -and $result.candidate_git_clean -and $result.scm_service_found -and
    $result.scm_executable_matches_runtime -and $result.scm_entrypoint_matches_candidate -and
    $result.scm_repository_root_matches_candidate -and $result.scm_activation_path_matches_supplied_file -and
    $result.scm_activation_pin_matches_file -and $result.activation_root_matches_candidate -and
    $result.activation_entrypoint_hash_matches_candidate
  $result.binding_match=[bool]$all
  if($all){$result.decision='ACCEPTED';$result.error_code=$null}
  else{$result.error_code='DEPLOYMENT_BINDING_MISMATCH'}
} catch {
  $message=[string]$_.Exception.Message
  $codes=@(
    'INPUT_PATH_NOT_ABSOLUTE','GIT_INSPECTOR_MISSING','GIT_CANDIDATE_REJECTED',
    'GIT_INSPECTOR_OUTPUT_INVALID','SCM_SERVICE_MISSING_OR_AMBIGUOUS',
    'SCM_IMAGEPATH_QUOTES_INVALID','SCM_IMAGEPATH_INVALID','SCM_ENTRYPOINT_MISSING_OR_DUPLICATE',
    'SCM_ARGUMENT_INVALID','SCM_ARGUMENT_MISSING_DUPLICATE_OR_EMPTY',
    'ACTIVATION_FILE_MISSING','ACTIVATION_FILE_MALFORMED','ACTIVATION_REQUIRED_FIELD_MISSING'
  )
  $matched=$false
  foreach($code in $codes){if($message -ceq $code){$result.error_code=$code;$matched=$true;break}}
  if(-not $matched){$result.error_code='INSPECTION_FAILED'}
}
$result|ConvertTo-Json -Compress
if($result.decision -cne 'ACCEPTED'){exit 1}
exit 0
