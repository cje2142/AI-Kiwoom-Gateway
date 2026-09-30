param([switch]$Json)
. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo=Get-OpsRepoRoot; $config=Get-OpsConfig $repo; Assert-OpsSafety $repo $config
$path=Join-Path $repo "10_Ops\config\supabase_relay_design_v0.1.json"
if(-not(Test-Path $path)){throw "Supabase relay design policy missing"}
$p=Get-Content -Raw $path|ConvertFrom-Json
$checks=[ordered]@{
 design_only=([string]$p.status -eq "PRE_PROVISION_DESIGN_ONLY"); provider=([string]$p.provider -eq "SUPABASE"); region=([string]$p.region -eq "ap-northeast-2")
 no_project=($p.project_created -eq $false); endpoint_unset=($null -eq $p.endpoint); publisher_secret_unset=($null -eq $p.publisher_secret_reference); mobile_key_unset=($null -eq $p.mobile_publishable_key_reference); no_network=($p.network_egress_allowed -eq $false)
 table_name=([string]$p.table -eq "gateway_status"); primary_key=([string]$p.primary_status_key -eq "primary"); latest_only=($p.latest_state_only -eq $true); no_history=($p.history_table_allowed -eq $false)
 cadence=([int]$p.publish_interval_seconds -eq 60); payload_limit=([int]$p.max_payload_bytes -eq 32768); timeout=([int]$p.publisher_timeout_seconds -eq 3); retry=([int]$p.retry_count -eq 2); queue=([int]$p.queue_depth -eq 1); freshness=([int]$p.freshness_limit_seconds -eq 300); ttl=([int]$p.relay_ttl_seconds -eq 600)
 rls=($p.rls_required -eq $true); anon_blocked=($p.anonymous_access_allowed -eq $false); mobile_auth=($p.mobile_auth_required -eq $true); mobile_select=($p.mobile_select_allowed -eq $true); mobile_insert_blocked=($p.mobile_insert_allowed -eq $false); mobile_update_blocked=($p.mobile_update_allowed -eq $false); mobile_delete_blocked=($p.mobile_delete_allowed -eq $false); rpc_blocked=($p.rpc_control_allowed -eq $false)
 publisher_secret=($p.publisher_backend_secret_required -eq $true); broker_reuse_blocked=($p.broker_credential_reuse_allowed -eq $false); pause_gate=($p.free_pause_risk_requires_acceptance -eq $true); paid_availability=($p.paid_mode_required_for_continuous_availability -eq $true); approval_gate=($p.operator_approval_required_before_provision -eq $true)
}
$failed=@($checks.GetEnumerator()|Where-Object{-not [bool]$_.Value}|ForEach-Object{$_.Key});$verdict=if($failed.Count-eq 0){"PASS"}else{"REVIEW_REQUIRED"}
$result=[ordered]@{schema_version="0.1";verdict=$verdict;project_created=[bool]$p.project_created;network_attempted=$false;endpoint_resolved=$false;credential_loaded=$false;database_changed=$false;payload_transmitted=$false;checks=$checks;failed_checks=$failed}
if($Json){$result|ConvertTo-Json -Depth 8}else{Write-Host "Supabase Relay Design Gate";Write-Host ("Verdict : "+$verdict);Write-Host ("Project created : "+$result.project_created)}
if($verdict -eq "PASS"){exit 0};exit 1
