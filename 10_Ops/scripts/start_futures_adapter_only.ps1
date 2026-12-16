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
 return $adapter
}
function Get-ValidatedSourceInstallationId {
 param([string]$IdentityPath)
 if(-not (Test-Path -LiteralPath $IdentityPath -PathType Leaf)){throw "Operator SourceInstallationId file is missing"}
 try{$identity=Get-Content -LiteralPath $IdentityPath -Raw | ConvertFrom-Json -ErrorAction Stop}catch{throw "Operator SourceInstallationId file is invalid JSON"}
 if([string](Get-RequiredProperty $identity "schema_version") -cne "1.0" -or [string](Get-RequiredProperty $identity "purpose") -cne "AI-Kiwoom-Gateway Adapter SourceInstallationId" -or [string](Get-RequiredProperty $identity "fingerprint_algorithm") -cne "SHA-256"){throw "Operator SourceInstallationId metadata is invalid"}
 $value=[string](Get-RequiredProperty $identity "source_installation_id"); $guid=[Guid]::Empty
 if([string]::IsNullOrWhiteSpace($value) -or -not [Guid]::TryParse($value,[ref]$guid) -or $guid -eq [Guid]::Empty -or $value -cne $guid.ToString("D").ToLowerInvariant()){throw "Operator SourceInstallationId must be a canonical non-empty GUID"}
 $sha=[Security.Cryptography.SHA256]::Create(); try{$actual=([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($value))).Replace("-",""))}finally{$sha.Dispose()}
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
function Get-AdapterProcessImage {
 param([int]$ProcessId)
 $p=Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction Stop
 if($null -eq $p -or [string]::IsNullOrWhiteSpace([string]$p.ExecutablePath)){throw "Adapter process image could not be verified"}
 return [IO.Path]::GetFullPath([string]$p.ExecutablePath)
}
function Assert-AdapterProcessImageMatches {
 param([int]$ProcessId,[string]$ExpectedExecutable)
 $image=Get-AdapterProcessImage $ProcessId
 if(-not [string]::Equals($image,[IO.Path]::GetFullPath($ExpectedExecutable),[StringComparison]::OrdinalIgnoreCase)){throw "Adapter process image does not match selected checkout"}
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
function Write-AdapterPidRecord {
 param([string]$PidDirectory,[string]$PidFile,[int]$ProcessId,[string]$Executable)
 if(Test-Path -LiteralPath $PidFile){throw "Adapter PID metadata already exists; refusing overwrite"}
 if(-not(Test-Path -LiteralPath $PidDirectory)){New-Item -ItemType Directory -Path $PidDirectory -Force | Out-Null}
 Assert-NoReparsePointInPath $PidDirectory
 $record=[ordered]@{role="adapter";pid=$ProcessId;executable=$Executable;started_at_utc=[DateTimeOffset]::UtcNow.ToString("o");verification="PROCESS_IMAGE_PORT_OWNER_AND_STATUS_IDENTITY"}
 $bytes=[Text.Encoding]::UTF8.GetBytes(($record | ConvertTo-Json -Depth 4))
 $stream=[IO.File]::Open($PidFile,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)}finally{$stream.Dispose()}
}
function Invoke-AdapterOnlyLaunch {
 $repoRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\.."))
 . (Join-Path $PSScriptRoot "Ops.Common.ps1")
 $config=Get-OpsConfig $repoRoot; $adapterConfig=Assert-AdapterOnlyConfig $config
 $identityPath=Join-Path $env:LOCALAPPDATA "AI-Kiwoom-Gateway\operator-identity\source-installation-id.json"
 $sourceId=Get-ValidatedSourceInstallationId $identityPath
 $exe=Resolve-ContainedAdapterExecutable $repoRoot ([string](Get-RequiredProperty $adapterConfig "exe_relative_path"))
 $runtime=Get-RequiredProperty $config "runtime"; $opsRelative=[string](Get-RequiredProperty $runtime "ops_root")
 if([IO.Path]::IsPathRooted($opsRelative)){throw "Ops runtime path must be repository-relative"}
 $opsRoot=[IO.Path]::GetFullPath((Join-Path $repoRoot $opsRelative)); $repoPrefix=$repoRoot.TrimEnd('\')+'\'
 if(-not $opsRoot.StartsWith($repoPrefix,[StringComparison]::OrdinalIgnoreCase)){throw "Ops runtime path escapes checkout"}
 Assert-NoReparsePointInPath $opsRoot
 $pidDirectory=Join-Path $opsRoot "pids"; $pidFile=Join-Path $pidDirectory "adapter.json"
 if(Test-Path -LiteralPath $pidFile){throw "Adapter PID metadata already exists; operator ownership review is required"}
 Assert-NoExistingAdapterProcess
 Assert-AdapterPortFree 18765
 $bind=[string]$adapterConfig.bind_host
 $launchArgs=@("--bind",$bind,"--port","18765","--source-installation-id",$sourceId,"--login")
 $process=Start-Process -FilePath $exe -ArgumentList $launchArgs -WorkingDirectory (Split-Path -Parent $exe) -PassThru
 Start-Sleep -Milliseconds 700; $process.Refresh()
 if($process.HasExited){throw "Adapter exited during startup; PID metadata was not written"}
 Assert-AdapterProcessImageMatches $process.Id $exe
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
 if(-not $verified){throw "Adapter listener/status verification failed; PID metadata was not written"}
 $process.Refresh(); if($process.HasExited){throw "Adapter exited before PID metadata write"}
 Assert-AdapterProcessImageMatches $process.Id $exe
 Assert-AdapterListenerOwned 18765 $process.Id
 Write-AdapterPidRecord $pidDirectory $pidFile $process.Id $exe
 Write-Output "Adapter-only launch verified; PID metadata recorded."
}
if($MyInvocation.InvocationName -ne "."){Invoke-AdapterOnlyLaunch}
