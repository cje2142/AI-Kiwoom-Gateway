param([switch]$Json)
. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo=Get-OpsRepoRoot; $config=Get-OpsConfig $repo; Assert-OpsSafety $repo $config
$path=Join-Path $repo "10_Ops\config\tls_relay_provider_selection_v0.1.json"
if(-not(Test-Path $path)){throw "TLS relay provider selection policy missing"}
$p=Get-Content -Raw $path|ConvertFrom-Json
$checks=[ordered]@{
 design_only=([string]$p.status -eq "DESIGN_CANDIDATE_ONLY"); provider_supabase=([string]$p.preferred_provider -eq "SUPABASE"); region_seoul=([string]$p.preferred_region -eq "ap-northeast-2")
 no_account=($p.provider_account_created -eq $false); no_project=($p.provider_project_created -eq $false); endpoint_unset=($null -eq $p.endpoint); publisher_credential_unset=($null -eq $p.publisher_credential_reference); mobile_key_unset=($null -eq $p.mobile_publishable_key_reference)
 no_network_egress=($p.network_egress_allowed -eq $false); transport_disabled=($p.transport_enabled -eq $false); latest_state=($p.latest_state_only_preferred -eq $true); raw_export_blocked=($p.raw_market_payload_export_allowed -eq $false)
 backend_secret_required=($p.publisher_backend_secret_required -eq $true); broker_reuse_blocked=($p.broker_credential_reuse_allowed -eq $false); mobile_auth=($p.mobile_auth_required -eq $true); rls_select_only=($p.mobile_rls_select_only_required -eq $true); mobile_write_blocked=($p.mobile_write_allowed -eq $false)
 commands_blocked=($p.remote_commands_allowed -eq $false); execution_blocked=($p.execution_allowed -eq $false); orders_blocked=($p.orders_allowed -eq $false)
 pause_risk_gate=($p.free_plan_pause_risk_requires_decision -eq $true); operating_mode_gate=($p.paid_non_pausing_plan_or_risk_acceptance_required -eq $true); cost_gate=($p.cost_mode_approval_required -eq $true); endpoint_gate=($p.exact_endpoint_approval_required -eq $true); secret_gate=($p.secret_storage_approval_required -eq $true); rls_gate=($p.rls_policy_validation_required -eq $true); rollback_gate=($p.rollback_and_revoke_required -eq $true); approval_gate=($p.operator_approval_required_before_project_creation -eq $true)
}
$failed=@($checks.GetEnumerator()|Where-Object{-not [bool]$_.Value}|ForEach-Object{$_.Key});$verdict=if($failed.Count-eq 0){"PASS"}else{"REVIEW_REQUIRED"}
$result=[ordered]@{schema_version="0.1";verdict=$verdict;preferred_provider=[string]$p.preferred_provider;preferred_region=[string]$p.preferred_region;provider_project_created=[bool]$p.provider_project_created;network_attempted=$false;credential_loaded=$false;endpoint_resolved=$false;payload_transmitted=$false;checks=$checks;failed_checks=$failed}
if($Json){$result|ConvertTo-Json -Depth 8}else{Write-Host "TLS Relay Provider Selection";Write-Host ("Verdict  : "+$verdict);Write-Host ("Provider : "+$result.preferred_provider);Write-Host ("Region   : "+$result.preferred_region);Write-Host ("Project created : "+$result.provider_project_created)}
if($verdict -eq "PASS"){exit 0};exit 1
