param([switch]$Json)
. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo=Get-OpsRepoRoot; $config=Get-OpsConfig $repo; Assert-OpsSafety $repo $config
$sqlPath=Join-Path $repo "10_Ops\sql\supabase_gateway_status_v0.1.sql"
$checklistPath=Join-Path $repo "01_Docs\SUPABASE_ACTIVATION_CHECKLIST_v0.1.md"
if(-not(Test-Path $sqlPath)){throw "Supabase SQL missing"}; if(-not(Test-Path $checklistPath)){throw "Supabase checklist missing"}
$sql=Get-Content -Raw $sqlPath; $checklist=Get-Content -Raw $checklistPath
$checks=[ordered]@{
 reviewed_only=($sql -match "DO NOT AUTO-EXECUTE"); table=($sql -match "public\.gateway_status"); primary_only=($sql -match "status_key = 'primary'"); payload_limit=($sql -match "payload_bytes <= 32768"); rls=($sql -match "enable row level security"); anon_revoked=($sql -match "revoke all on table public\.gateway_status from anon"); mobile_write_revoked=($sql -match "revoke insert, update, delete on table public\.gateway_status from authenticated"); mobile_select_granted=($sql -match "grant select on table public\.gateway_status to authenticated"); select_policy=($sql -match "for select"); no_write_policy=(-not($sql -match "for insert|for update|for delete")); no_rpc=(-not($sql -match "create\s+(or\s+replace\s+)?function")); checklist_abort=($checklist -match "Abort conditions"); no_remote_execution=($true)
}
$failed=@($checks.GetEnumerator()|Where-Object{-not [bool]$_.Value}|ForEach-Object{$_.Key});$verdict=if($failed.Count-eq 0){"PASS"}else{"REVIEW_REQUIRED"}
$result=[ordered]@{schema_version="0.1";verdict=$verdict;sql_executed=$false;database_changed=$false;network_attempted=$false;credential_loaded=$false;checks=$checks;failed_checks=$failed}
if($Json){$result|ConvertTo-Json -Depth 8}else{Write-Host "Supabase SQL Dry-Run Gate";Write-Host ("Verdict : "+$verdict);Write-Host "SQL executed : False";Write-Host "Database changed : False"}
if($verdict -eq "PASS"){exit 0};exit 1
