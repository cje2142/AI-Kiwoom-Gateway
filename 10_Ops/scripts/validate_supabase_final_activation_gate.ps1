param([switch]$Json)
. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo=Get-OpsRepoRoot; $config=Get-OpsConfig $repo; Assert-OpsSafety $repo $config
$path=Join-Path $repo "10_Ops\config\supabase_final_activation_gate_v0.1.json"
if(-not(Test-Path $path)){throw "Supabase final activation gate policy missing"}
$p=Get-Content -Raw $path|ConvertFrom-Json
$pending=@()
foreach($k in @("operating_mode","project_owner","monthly_cost_ceiling_krw","publisher_secret_storage","mobile_auth_model","kill_switch_owner")){if($null -eq $p.$k){$pending+=$k}}
if($p.rollback_procedure_approved -ne $true){$pending+="rollback_procedure_approved"}
$checks=[ordered]@{
 blocked_status=([string]$p.status -eq "BLOCKED_PENDING_OPERATOR_DECISIONS"); activation_blocked=($p.activation_authorized -eq $false); provider=([string]$p.provider -eq "SUPABASE"); region=([string]$p.region -eq "ap-northeast-2")
 decisions_pending=($pending.Count -gt 0); no_project=($p.project_created -eq $false); endpoint_unset=($null -eq $p.endpoint); publisher_secret_unset=($null -eq $p.publisher_secret_reference); mobile_key_unset=($null -eq $p.mobile_publishable_key_reference); no_network=($p.network_egress_allowed -eq $false); no_sql_execution=($p.sql_execution_allowed -eq $false)
 localhost_required=($p.gateway_localhost_only_required -eq $true); inbound_control_blocked=($p.inbound_control_allowed -eq $false); safe_snapshot_only=($p.remote_safe_snapshot_only -eq $true); raw_export_blocked=($p.raw_market_payload_export_allowed -eq $false); account_export_blocked=($p.account_data_export_allowed -eq $false); broker_reuse_blocked=($p.broker_credential_reuse_allowed -eq $false); mobile_select_only=($p.mobile_select_only_required -eq $true); execution_blocked=($p.execution_allowed -eq $false); orders_blocked=($p.orders_allowed -eq $false); dry_run_required=($p.sql_dry_run_pass_required -eq $true); rollback_required=($p.rollback_to_none_required -eq $true); approval_required=($p.explicit_operator_approval_required -eq $true)
}
$failed=@($checks.GetEnumerator()|Where-Object{-not [bool]$_.Value}|ForEach-Object{$_.Key});$verdict=if($failed.Count-eq 0){"PASS"}else{"REVIEW_REQUIRED"}
$result=[ordered]@{schema_version="0.1";verdict=$verdict;gate_state=[string]$p.status;activation_authorized=[bool]$p.activation_authorized;pending_operator_decisions=$pending;project_created=[bool]$p.project_created;network_attempted=$false;sql_executed=$false;credential_loaded=$false;payload_transmitted=$false;checks=$checks;failed_checks=$failed}
if($Json){$result|ConvertTo-Json -Depth 8}else{Write-Host "Supabase Final Activation Gate";Write-Host ("Verdict : "+$verdict);Write-Host ("Gate state : "+$result.gate_state);Write-Host ("Activation authorized : "+$result.activation_authorized);Write-Host ("Pending decisions : "+($pending -join ", "))}
if($verdict -eq "PASS"){exit 0};exit 1
