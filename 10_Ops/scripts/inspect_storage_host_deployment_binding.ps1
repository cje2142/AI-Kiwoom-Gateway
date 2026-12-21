#requires -Version 5.1
<#
Read-only comparison of an exact Storage Host candidate with an installed
SCM service ImagePath and Activation manifest. No repair or mutation exists.

Reads only: Git-only inspector output, Win32_Service via CIM, and the explicitly
supplied Activation file. No Adapter/Consumer/HTTP, DB/WAL/SHM/Raw/Cursor,
IdentityFile, volume, ACL, SCM/service/process lifecycle, orders or Manager.
Only sanitized booleans and bounded error codes are emitted.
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
 $value2=[Environment]::ExpandEnvironmentVariables($Value.Trim())
 return [IO.Path]::GetFullPath($value2).TrimEnd([IO.Path]::DirectorySeparatorChar,[IO.Path]::AltDirectorySeparatorChar)
}
function Same-Path([string]$A,[string]$B) {
 return [string]::Equals((Normalize-Path $A),(Normalize-Path $B),[StringComparison]::OrdinalIgnoreCase)
}
function Tokenize-CommandLine([string]$Line) {
 $list=New-Object 'System.Collections.Generic.List[string]'
 $buf=New-Object System.Text.StringBuilder
 $quoted=$false
 $i=0
 while($i -lt $Line.Length) {
  if(-not $quoted -and [char]::IsWhiteSpace($Line[$i])) {
   if($buf.Length -gt 0){[void]$list.Add($buf.ToString());[void]$buf.Clear()}
   $i++;continue
  }
  if($Line[$i] -eq [char]92) {
   $start=$i
   while($i -lt $Line.Length -and $Line[$i] -eq [char]92){$i++}
   $n=$i-$start
   if($i -lt $Line.Length -and $Line[$i] -eq '"') {
    if(($n%2)-eq 1) {
     if($n -gt 1){[void]$buf.Append(('\' * [int][Math]::Floor($n/2)))}
     [void]$buf.Append('"');$i++
    } else {
     if($n -gt 0){[void]$buf.Append(('\' * [int]($n/2)))}
     $quoted=-not $quoted;$i++
    }
   } else {if($n -gt 0){[void]$buf.Append(('\' * $n))}}
   continue
  }
  if($Line[$i] -eq '"'){$quoted=-not $quoted;$i++;continue}
  [void]$buf.Append($Line[$i]);$i++
 }
 if($quoted){throw 'SCM_IMAGEPATH_INVALID'}
 if($buf.Length -gt 0){[void]$list.Add($buf.ToString())}
 $list.ToArray()
}
function One-Arg([string[]]$ArgumentItems,[string]$Key) {
 $values=New-Object 'System.Collections.Generic.List[string]'
 for($i=0;$i -lt $ArgumentItems.Length;$i++){
  if($ArgumentItems[$i] -ceq $Key){
   if(($i+1)-ge $ArgumentItems.Length -or $ArgumentItems[$i+1].StartsWith('--')){throw 'SCM_ARGUMENT_INVALID'}
   [void]$values.Add($ArgumentItems[$i+1])
  } elseif($ArgumentItems[$i].StartsWith($Key+'=',[StringComparison]::Ordinal)){
   [void]$values.Add($ArgumentItems[$i].Substring($Key.Length+1))
  }
 }
 if($values.Count -ne 1 -or [string]::IsNullOrWhiteSpace($values[0])){throw 'SCM_ARGUMENT_INVALID'}
 return $values[0]
}

$state=[ordered]@{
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
 foreach($p in @($RepositoryRoot,$GitInspectorPath,$ActivationPath)){if(-not [IO.Path]::IsPathRooted($p)){throw 'INPUT_PATH_NOT_ABSOLUTE'}}
 $candidate=Normalize-Path $RepositoryRoot
 $activationFull=Normalize-Path $ActivationPath
 if(-not (Test-Path -LiteralPath $GitInspectorPath -PathType Leaf)){throw 'GIT_INSPECTOR_MISSING'}
 $gitOut=@(& powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $GitInspectorPath -RepositoryRoot $candidate -ExpectedHead $ExpectedHead -ExpectedBranch $ExpectedBranch 2>$null)
 $gitExit=$LASTEXITCODE
 if($gitExit -ne 0){throw 'GIT_CANDIDATE_REJECTED'}
 $json=@($gitOut|Where-Object{([string]$_).Trim().StartsWith('{')})
 if($json.Count -ne 1){throw 'GIT_INSPECTOR_OUTPUT_INVALID'}
 $git=ConvertFrom-Json -InputObject ([string]$json[0]) -ErrorAction Stop
 if($git.decision -cne 'ACCEPTED' -or $git.head_match -ne $true -or $git.clean -ne $true -or $git.git_checks_passed -ne $true){throw 'GIT_CANDIDATE_REJECTED'}
 $state.candidate_head_expected=$true
 $state.candidate_git_clean=$true

 $safeName=$ServiceName.Replace("'","''")
 $services=@(Get-CimInstance -ClassName Win32_Service -Filter ("Name='{0}'" -f $safeName) -ErrorAction Stop)
 if($services.Count -ne 1){throw 'SCM_SERVICE_MISSING_OR_AMBIGUOUS'}
 $state.scm_service_found=$true
 $tokens=@(Tokenize-CommandLine ([string]$services[0].PathName))
 if($tokens.Count -lt 2){throw 'SCM_IMAGEPATH_INVALID'}
$entryTokens=@($tokens|Where-Object{[IO.Path]::GetFileName([string]$_) -ieq 'storage_host_service_entrypoint.py'})
 if($entryTokens.Count -ne 1){throw 'SCM_ENTRYPOINT_INVALID'}
 $entryIndex=[Array]::IndexOf($tokens,[string]$entryTokens[0])
 if($entryIndex -lt 1){throw 'SCM_IMAGEPATH_INVALID'}
 $argsAfter=@()
 if(($entryIndex+1)-lt $tokens.Count){$argsAfter=@($tokens[($entryIndex+1)..($tokens.Count-1)])}
 $activationArg=One-Arg $argsAfter '--activation-file'
 $activationPin=One-Arg $argsAfter '--activation-sha256'
 $repoArg=One-Arg $argsAfter '--repository-root'

 $runtime=[string]$tokens[0]
 $entrypoint=Normalize-Path ([string]$entryTokens[0])
 $state.scm_executable_matches_runtime=([IO.Path]::GetFileName($runtime) -ieq 'python.exe' -and (Test-Path -LiteralPath $runtime -PathType Leaf))
 $expectedEntry=Join-Path $candidate '04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py'
 $state.scm_entrypoint_matches_candidate=Same-Path $entrypoint $expectedEntry
 $state.scm_repository_root_matches_candidate=Same-Path $repoArg $candidate
 $state.scm_activation_path_matches_supplied_file=Same-Path $activationArg $activationFull

 if(-not (Test-Path -LiteralPath $activationFull -PathType Leaf)){throw 'ACTIVATION_FILE_MISSING'}
 $bytes=[IO.File]::ReadAllBytes($activationFull)
 try{$record=ConvertFrom-Json -InputObject ([Text.Encoding]::UTF8.GetString($bytes)) -ErrorAction Stop}
 catch{throw 'ACTIVATION_FILE_MALFORMED'}
 if([string]::IsNullOrWhiteSpace([string]$record.repository_root) -or [string]::IsNullOrWhiteSpace([string]$record.entrypoint_sha256)){throw 'ACTIVATION_REQUIRED_FIELD_MISSING'}
 $state.activation_root_matches_candidate=Same-Path ([string]$record.repository_root) $candidate

 $sha=[Security.Cryptography.SHA256]::Create()
 try{$digest=[BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-','').ToLowerInvariant()}
 finally{$sha.Dispose()}
 $state.scm_activation_pin_matches_file=($digest -ceq $activationPin.ToLowerInvariant())

 $entryBytes=[IO.File]::ReadAllBytes($entrypoint)
 $entrySha=[Security.Cryptography.SHA256]::Create()
 try{$entryDigest=[BitConverter]::ToString($entrySha.ComputeHash($entryBytes)).Replace('-','').ToLowerInvariant()}
 finally{$entrySha.Dispose()}
 $state.activation_entrypoint_hash_matches_candidate=($entryDigest -ceq ([string]$record.entrypoint_sha256).ToLowerInvariant())

 $all=$state.candidate_head_expected -and $state.candidate_git_clean -and $state.scm_service_found -and $state.scm_executable_matches_runtime -and $state.scm_entrypoint_matches_candidate -and $state.scm_repository_root_matches_candidate -and $state.scm_activation_path_matches_supplied_file -and $state.scm_activation_pin_matches_file -and $state.activation_root_matches_candidate -and $state.activation_entrypoint_hash_matches_candidate
 $state.binding_match=[bool]$all
 if($all){$state.decision='ACCEPTED';$state.error_code=$null}else{$state.error_code='DEPLOYMENT_BINDING_MISMATCH'}
} catch {
 $message=[string]$_.Exception.Message
 $known=@('INPUT_PATH_NOT_ABSOLUTE','GIT_INSPECTOR_MISSING','GIT_CANDIDATE_REJECTED','GIT_INSPECTOR_OUTPUT_INVALID','SCM_SERVICE_MISSING_OR_AMBIGUOUS','SCM_IMAGEPATH_INVALID','SCM_ARGUMENT_INVALID','SCM_ENTRYPOINT_INVALID','ACTIVATION_FILE_MISSING','ACTIVATION_FILE_MALFORMED','ACTIVATION_REQUIRED_FIELD_MISSING')
 if($known -ccontains $message){$state.error_code=$message}else{$state.error_code='INSPECTION_FAILED'}
}
$state|ConvertTo-Json -Compress
if($state.decision -cne 'ACCEPTED'){exit 1}
exit 0
