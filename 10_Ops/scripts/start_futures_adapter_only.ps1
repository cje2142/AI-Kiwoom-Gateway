Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
function Get-RequiredProperty { param([Parameter(Mandatory=$true)]$Object,[Parameter(Mandatory=$true)][string]$Name); if($null -eq $Object){throw "Required property owner is null: $Name"}; $p=$Object.PSObject.Properties[$Name]; if($null -eq $p){throw "Required property is missing: $Name"}; return $p.Value }
function Assert-AdapterOnlyConfig {
 param([Parameter(Mandatory=$true)]$Config)
 if([string](Get-RequiredProperty $Config "mode") -cne "READ_ONLY"){throw "Ops mode must be READ_ONLY"}
 if((Get-RequiredProperty $Config "auto_start") -ne $false){throw "auto_start must be false"}
 if([string](Get-RequiredProperty $Config "openapi_login") -cne "MANUAL_INTERACTIVE"){throw "OpenAPI login must be MANUAL_INTERACTIVE"}
 $safety=Get-RequiredProperty $Config "safety"
 if((Get-RequiredProperty $safety "execution_enabled") -ne $false){throw "execution_enabled must be false"}
 if((Get-RequiredProperty $safety "orders_authorized") -ne $false){throw "orders_authorized must be false"}
 $adapter=Get-RequiredProperty $Config "adapter"
 if((Get-RequiredProperty $adapter "enabled") -ne $true){throw "Adapter must be enabled"}
 $bindHost=[string](Get-RequiredProperty $adapter "bind_host")
 if($bindHost -cnotin @("127.0.0.1","localhost")){throw "Adapter bind must be localhost-only"}
 if([int](Get-RequiredProperty $adapter "port") -ne 18765){throw "Adapter port must be 18765"}
 $symbols=$adapter.PSObject.Properties["stock_symbols"]
 if($null -eq $symbols -or $null -eq $symbols.Value -or $symbols.Value -isnot [System.Array] -or $symbols.Value.Count -ne 0){throw "adapter.stock_symbols must be an explicitly configured empty array"}
 if((Get-RequiredProperty $adapter "request_login_on_start") -ne $true){throw "Adapter login request must be enabled"}
 if((Get-RequiredProperty $adapter "research_history_probe_enabled") -ne $false){throw "Adapter-only handoff requires research_history_probe_enabled=false"}
 return $adapter
}
function Get-ValidatedSourceInstallationId {
 param([string]$IdentityPath)
 if(-not (Test-Path -LiteralPath $IdentityPath -PathType Leaf)){throw "Operator SourceInstallationId file is missing"}
 try{$identity=Get-Content -LiteralPath $IdentityPath -Raw | ConvertFrom-Json -ErrorAction Stop}catch{throw "Operator SourceInstallationId file is invalid JSON"}
 if([string](Get-RequiredProperty $identity "schema_version") -cne "1.0" -or [string](Get-RequiredProperty $identity "purpose") -cne "AI-Kiwoom-Gateway Adapter SourceInstallationId" -or [string](Get-RequiredProperty $identity "fingerprint_algorithm") -cne "SHA-256"){throw "Operator SourceInstallationId metadata is invalid"}
 $value=[string](Get-RequiredProperty $identity "source_installation_id"); $guid=[Guid]::Empty
 if([string]::IsNullOrWhiteSpace($value) -or -not [Guid]::TryParse($value,[ref]$guid) -or $guid -eq [Guid]::Empty -or $value -cne $guid.ToString("D").ToLowerInvariant()){throw "Operator SourceInstallationId must be a canonical non-empty GUID"}
 $sha=[Security.Cryptography.SHA256]::Create()
 try{$actual=([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($value))).Replace("-",""))}finally{$sha.Dispose()}
 if($actual -cne [string](Get-RequiredProperty $identity "source_installation_id_sha256")){throw "Operator SourceInstallationId fingerprint mismatch"}
 if([string](Get-RequiredProperty $identity "status") -cne "PROVISIONED_NOT_APPLIED"){throw "Operator SourceInstallationId status is not eligible"}
 return $guid.ToString("D").ToLowerInvariant()
}
function Assert-NoReparsePointInPath {
 param([string]$Path)
 $full=[IO.Path]::GetFullPath($Path); $root=[IO.Path]::GetPathRoot($full); $current=$root
 foreach($part in ($full.Substring($root.Length) -split '[\\/]' | Where-Object {$_})){
  $current=Join-Path $current $part
  if(Test-Path -LiteralPath $current){$item=Get-Item -LiteralPath $current -Force; if(($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0){throw "Reparse-point path component is not permitted"}}
 }
}
function Assert-DirectoryWritable {
 param([Parameter(Mandatory=$true)][string]$Path)
 if(-not(Test-Path -LiteralPath $Path -PathType Container)){throw "Configured handoff directory must already exist: $Path"}
 Assert-NoReparsePointInPath $Path
 $probe=Join-Path $Path (".adapter-handoff-write-probe-"+[guid]::NewGuid().ToString("N")+".tmp")
 $stream=$null
 try{
  $stream=[IO.File]::Open($probe,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
  $stream.WriteByte(0x41); $stream.Flush($true)
 }catch{throw "Configured handoff directory is not writable by the current operator context"}
 finally{if($null -ne $stream){$stream.Dispose()}; if(Test-Path -LiteralPath $probe){Remove-Item -LiteralPath $probe -Force}}
}
function Resolve-ContainedAdapterExecutable {
 param([string]$RepoRoot,[string]$RelativePath)
 if([IO.Path]::IsPathRooted($RelativePath)){throw "Adapter executable path must be repository-relative"}
 $root=[IO.Path]::GetFullPath($RepoRoot).TrimEnd('\')+'\'; $path=[IO.Path]::GetFullPath((Join-Path $RepoRoot $RelativePath))
 if(-not $path.StartsWith($root,[StringComparison]::OrdinalIgnoreCase)){throw "Adapter executable path escapes checkout"}
 Assert-NoReparsePointInPath $RepoRoot; Assert-NoReparsePointInPath $path
 if([IO.Path]::GetFileName($path) -cne "AI.Kiwoom.OpenApi.WindowsAdapter.exe"){throw "Unexpected Adapter executable name"}
 if(-not(Test-Path -LiteralPath $path -PathType Leaf)){throw "Adapter executable is missing"}
 return $path
}
function Assert-AdapterPortFree {
 param([int]$Port)
 if(-not(Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue)){throw "Cannot verify Adapter port ownership"}
 $listeners=@(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object { [int]$_.LocalPort -eq $Port })
 if($listeners.Count -gt 0){throw "Adapter localhost port 18765 is already occupied"}
}
function Assert-AdapterListenerOwned {
 param([int]$Port,[int]$ProcessId)
 $listeners=@(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object { [int]$_.LocalPort -eq $Port })
 if($listeners.Count -ne 1){throw "Adapter loopback listener is missing or ambiguous"}
 $listener=$listeners[0]
 if([string]$listener.LocalAddress -notin @("127.0.0.1","::1")){throw "Adapter listener is not loopback-only"}
 $owner=[int]$listener.OwningProcess
 if($owner -ne $ProcessId -and $owner -ne 4){throw "Adapter listener owner is neither launched Adapter nor HTTP.sys"}
}
function Get-AdapterProcessInfo {
 param([int]$ProcessId)
 $p=Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction Stop
 if($null -eq $p -or [string]::IsNullOrWhiteSpace([string]$p.ExecutablePath)){throw "Adapter process image could not be verified"}
 if($null -eq $p.CreationDate){throw "Adapter process creation time could not be verified"}
 return [pscustomobject]@{Image=[IO.Path]::GetFullPath([string]$p.ExecutablePath);CreationTimeUtc=([datetime]$p.CreationDate).ToUniversalTime()}
}
function Assert-AdapterProcessImageMatches {
 param([int]$ProcessId,[string]$ExpectedExecutable)
 $info=Get-AdapterProcessInfo $ProcessId
 if(-not [string]::Equals($info.Image,[IO.Path]::GetFullPath($ExpectedExecutable),[StringComparison]::OrdinalIgnoreCase)){throw "Adapter process image does not match selected checkout"}
 return $info
}
function Assert-AdapterStatusIdentity {
 param([Parameter(Mandatory=$true)]$Status,[Parameter(Mandatory=$true)][string]$ExpectedSourceInstallationId)
 $reported=[string](Get-RequiredProperty $Status "SourceInstallationId"); $reportedGuid=[Guid]::Empty
 if(-not [Guid]::TryParse($reported,[ref]$reportedGuid) -or $reportedGuid -ne [Guid]$ExpectedSourceInstallationId){throw "Adapter /status SourceInstallationId mismatch"}
}
function Assert-NoExistingAdapterProcess {
 $existing=@(Get-CimInstance Win32_Process -Filter "Name = 'AI.Kiwoom.OpenApi.WindowsAdapter.exe'" -ErrorAction Stop)
 if($existing.Count -gt 0){throw "An Adapter process already exists; refusing duplicate or ambiguous launch"}
}
function Get-ValidatedHandoffPaths {
 param([Parameter(Mandatory=$true)][string]$RepoRoot,[Parameter(Mandatory=$true)]$Config)
 $handoff=Get-RequiredProperty $Config "adapter_handoff"
 if((Get-RequiredProperty $handoff "enabled") -ne $true){throw "adapter_handoff.enabled must be true for the approved handoff launcher"}
 $stateRootValue=[string](Get-RequiredProperty $handoff "state_root"); $archiveRootValue=[string](Get-RequiredProperty $handoff "archive_root")
 if([string]::IsNullOrWhiteSpace($stateRootValue) -or [string]::IsNullOrWhiteSpace($archiveRootValue)){throw "Explicit adapter handoff state_root and archive_root are required"}
 if(-not [IO.Path]::IsPathRooted($stateRootValue) -or -not [IO.Path]::IsPathRooted($archiveRootValue)){throw "Adapter handoff roots must be explicit absolute paths"}
 $stateRoot=[IO.Path]::GetFullPath($stateRootValue); $archiveRoot=[IO.Path]::GetFullPath($archiveRootValue)
 $repo=[IO.Path]::GetFullPath($RepoRoot).TrimEnd('\')+'\'
 if($stateRoot.StartsWith($repo,[StringComparison]::OrdinalIgnoreCase) -or $archiveRoot.StartsWith($repo,[StringComparison]::OrdinalIgnoreCase)){throw "Adapter handoff roots must be outside the repository checkout"}
 if([string]::Equals($stateRoot,$archiveRoot,[StringComparison]::OrdinalIgnoreCase)){throw "Adapter handoff state and archive roots must be distinct"}
 Assert-DirectoryWritable $stateRoot
 Assert-DirectoryWritable $archiveRoot
 $legacyPath=Join-Path $RepoRoot "runtime_data\ops\pids\adapter.json"
 if(-not(Test-Path -LiteralPath $legacyPath -PathType Leaf)){throw "Legacy Adapter PID record is missing; refusing history handoff"}
 return [pscustomobject]@{StateRoot=$stateRoot;ArchiveRoot=$archiveRoot;LegacyPidFile=$legacyPath;CurrentOwnerFile=Join-Path (Join-Path $stateRoot "adapter") "owner.v1.json"}
}
function Get-LegacyAdapterPidRecord {
 param([Parameter(Mandatory=$true)][string]$Path)
 if(-not(Test-Path -LiteralPath $Path -PathType Leaf)){throw "Legacy Adapter PID record is missing"}
 $item=Get-Item -LiteralPath $Path -Force
 if(($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0){throw "Legacy Adapter PID record cannot be a reparse point"}
 $bytes=[IO.File]::ReadAllBytes($Path)
 if($bytes.Length -eq 0){throw "Legacy Adapter PID record is empty"}
 $text=[Text.Encoding]::UTF8.GetString($bytes)
 try{$record=$text | ConvertFrom-Json -ErrorAction Stop}catch{throw "Legacy Adapter PID record is invalid JSON"}
 if([string](Get-RequiredProperty $record "role") -cne "adapter"){throw "Legacy Adapter PID role mismatch"}
 $legacyPid=[int64](Get-RequiredProperty $record "pid")
 if($legacyPid -le 0 -or $legacyPid -gt [int]::MaxValue){throw "Legacy Adapter PID is outside the valid range"}
 $started=[datetimeoffset]::MinValue
 if(-not [datetimeoffset]::TryParse([string](Get-RequiredProperty $record "started_at_utc"),[ref]$started)){throw "Legacy Adapter start timestamp is invalid"}
 $sha=[Security.Cryptography.SHA256]::Create()
 try{$hash=([BitConverter]::ToString($sha.ComputeHash($bytes))).Replace("-","").ToLowerInvariant()}finally{$sha.Dispose()}
 return [pscustomobject]@{Bytes=$bytes;Length=$bytes.Length;Sha256=$hash;Pid=[int]$legacyPid;StartedAtUtc=$started.ToUniversalTime();Record=$record}
}
function Assert-LegacyProcessAbsent {
 param([Parameter(Mandatory=$true)]$Legacy)
 $pidProcess=Get-CimInstance Win32_Process -Filter "ProcessId = $($Legacy.Pid)" -ErrorAction Stop
 if($null -ne $pidProcess){
  if([string]$pidProcess.Name -cne "AI.Kiwoom.OpenApi.WindowsAdapter.exe"){throw "Legacy PID was reused by a different executable; preserve and review manually"}
  if([string]::IsNullOrWhiteSpace([string]$pidProcess.CreationDate)){throw "Legacy PID process creation time is unavailable"}
  $processCreated=([datetime]$pidProcess.CreationDate).ToUniversalTime()
  if($processCreated -gt $Legacy.StartedAtUtc.AddSeconds(2)){throw "Legacy PID was reused by a later Adapter process; preserve and review manually"}
  throw "Legacy Adapter process still appears to be the recorded process; refusing handoff"
 }
 $adapters=@(Get-CimInstance Win32_Process -Filter "Name = 'AI.Kiwoom.OpenApi.WindowsAdapter.exe'" -ErrorAction Stop)
 if($adapters.Count -gt 0){throw "An Adapter process exists; refusing legacy PID handoff"}
 $listeners=@(Get-NetTCPConnection -LocalPort 18765 -State Listen -ErrorAction Stop)
 if(@($listeners).Count -gt 0){throw "Adapter port 18765 has a listener; refusing legacy PID handoff"}
}
function Save-LegacyAdapterArchive {
 param([Parameter(Mandatory=$true)]$Legacy,[Parameter(Mandatory=$true)][string]$ArchiveRoot)
 Assert-DirectoryWritable $ArchiveRoot
 $archiveDir=Join-Path $ArchiveRoot "adapter-legacy"
 if(-not(Test-Path -LiteralPath $archiveDir -PathType Container)){[IO.Directory]::CreateDirectory($archiveDir) | Out-Null}
 Assert-NoReparsePointInPath $archiveDir
 $name="adapter.json.legacy-{0}-{1}.archive" -f $Legacy.StartedAtUtc.ToString("yyyyMMddTHHmmssfffZ"),$Legacy.Sha256.Substring(0,12)
 $destination=Join-Path $archiveDir $name
 $stream=$null
 try{$stream=[IO.File]::Open($destination,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None);$stream.Write($Legacy.Bytes,0,$Legacy.Bytes.Length);$stream.Flush($true)}
 finally{if($null -ne $stream){$stream.Dispose()}}
 $copied=[IO.File]::ReadAllBytes($destination)
 if($copied.Length -ne $Legacy.Length){throw "Legacy archive length mismatch"}
 $sha=[Security.Cryptography.SHA256]::Create()
 try{$copiedHash=([BitConverter]::ToString($sha.ComputeHash($copied))).Replace("-","").ToLowerInvariant()}finally{$sha.Dispose()}
 if($copiedHash -cne $Legacy.Sha256){throw "Legacy archive SHA-256 mismatch"}
 return $destination
}
function Get-VersionedAdapterOwnerRecord {
 param([Parameter(Mandatory=$true)][string]$Path)
 if(-not(Test-Path -LiteralPath $Path -PathType Leaf)){return $null}
 $record=Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json -ErrorAction Stop
 if([string](Get-RequiredProperty $record "schema_version") -cne "1.0" -or [string](Get-RequiredProperty $record "role") -cne "adapter" -or [string](Get-RequiredProperty $record "record_type") -cne "VERSIONED_RUNTIME_OWNER"){throw "Existing versioned Adapter owner record is invalid"}
 return $record
}
function Write-VersionedAdapterOwnerRecord {
 param([Parameter(Mandatory=$true)][string]$Path,[Parameter(Mandatory=$true)][int]$ProcessId,[Parameter(Mandatory=$true)][string]$Executable,[Parameter(Mandatory=$true)][string]$CreationTimeUtc,[Parameter(Mandatory=$true)][string]$SourceInstallationId)
 $directory=Split-Path -Parent $Path
 if(-not(Test-Path -LiteralPath $directory -PathType Container)){[IO.Directory]::CreateDirectory($directory) | Out-Null}
 Assert-NoReparsePointInPath $directory
 $record=[ordered]@{schema_version="1.0";record_type="VERSIONED_RUNTIME_OWNER";role="adapter";pid=$ProcessId;executable=$Executable;process_creation_time_utc=$CreationTimeUtc;source_installation_id=$SourceInstallationId;recorded_at_utc=[DateTimeOffset]::UtcNow.ToString("o");verification="PROCESS_IMAGE_CREATION_TIME_LOOPBACK_LISTENER_STATUS_IDENTITY"}
 $bytes=[Text.Encoding]::UTF8.GetBytes(($record | ConvertTo-Json -Depth 5))
 $stream=[IO.File]::Open($Path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)}finally{$stream.Dispose()}
}
function Invoke-AdapterOnlyLaunch {
 $repoRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\.."))
 . (Join-Path $PSScriptRoot "Ops.Common.ps1")
 $config=Get-OpsConfig $repoRoot; $adapterConfig=Assert-AdapterOnlyConfig $config
 $handoffPaths=Get-ValidatedHandoffPaths $repoRoot $config
 $legacy=Get-LegacyAdapterPidRecord $handoffPaths.LegacyPidFile
 if($null -ne (Get-VersionedAdapterOwnerRecord $handoffPaths.CurrentOwnerFile)){throw "Versioned Adapter owner record already exists; refusing duplicate launch"}
 Assert-LegacyProcessAbsent $legacy
 $archive=Save-LegacyAdapterArchive $legacy $handoffPaths.ArchiveRoot
 $identityPath=Join-Path $env:LOCALAPPDATA "AI-Kiwoom-Gateway\operator-identity\source-installation-id.json"
 $sourceId=Get-ValidatedSourceInstallationId $identityPath
 $exe=Resolve-ContainedAdapterExecutable $repoRoot ([string](Get-RequiredProperty $adapterConfig "exe_relative_path"))
 Assert-NoExistingAdapterProcess; Assert-AdapterPortFree 18765
 $bind=[string]$adapterConfig.bind_host
 $launchArgs=@("--bind",$bind,"--port","18765","--source-installation-id",$sourceId,"--login")
 $process=Start-Process -FilePath $exe -ArgumentList $launchArgs -WorkingDirectory (Split-Path -Parent $exe) -PassThru
 Start-Sleep -Milliseconds 700; $process.Refresh()
 if($process.HasExited){throw "Adapter exited during startup; owner record was not written"}
 $processInfo=Assert-AdapterProcessImageMatches $process.Id $exe
 $statusUri="http://"+$bind+":18765/status"; $verified=$false
 for($attempt=0;$attempt -lt 20;$attempt++){
  $process.Refresh(); if($process.HasExited){break}
  try{
   Assert-AdapterListenerOwned 18765 $process.Id
   $status=Invoke-RestMethod -Uri $statusUri -Method Get -TimeoutSec 2 -ErrorAction Stop
   Assert-AdapterStatusIdentity $status $sourceId
   $verified=$true; break
  }catch{
   if($_.Exception.Message -like "*SourceInstallationId mismatch*"){throw}
   if($_.Exception.Message -like "*Required property is missing*"){throw}
   Start-Sleep -Milliseconds 500
  }
 }
 if(-not $verified){throw "Adapter listener/status verification failed; owner record was not written"}
 $process.Refresh(); if($process.HasExited){throw "Adapter exited before owner record write"}
 $processInfo=Assert-AdapterProcessImageMatches $process.Id $exe
 Assert-AdapterListenerOwned 18765 $process.Id
 try{Write-VersionedAdapterOwnerRecord $handoffPaths.CurrentOwnerFile $process.Id $exe $processInfo.CreationTimeUtc.ToString("o") $sourceId}
 catch{throw "Adapter process is running but versioned owner record commit failed; PID is intentionally not auto-terminated. Preserve diagnostics and stop."}
 Write-Output "Adapter-only handoff launch verified; versioned owner record recorded; legacy record preserved."
}
if($MyInvocation.InvocationName -ne "."){Invoke-AdapterOnlyLaunch}
