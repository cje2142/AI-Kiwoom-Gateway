param([switch]$Json)
. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo=Get-OpsRepoRoot; $config=Get-OpsConfig $repo; Assert-OpsSafety $repo $config
$path=Join-Path $repo "10_Ops\config\tls_relay_pre_activation_v0.1.json"
if(-not(Test-Path $path)){throw "TLS relay pre-activation policy missing"}
$p=Get-Content -Raw $path|ConvertFrom-Json
$checks=[ordered]@{
 design_only=([string]$p.status -eq "PRE_ACTIVATION_DESIGN_ONLY"); relay_selected=([string]$p.transport -eq "TLS_AUTHENTICATED_RELAY")
 provider_unselected=($p.provider_selected -eq $false -and $null -eq $p.provider_name); transport_disabled=($p.transport_enabled -eq $false); no_network_egress=($p.network_egress_allowed -eq $false)
 endpoint_unset=($null -eq $p.endpoint -and @($p.endpoint_allowlist).Count -eq 0); exact_https_required=($p.exact_https_hostname_required -eq $true); no_wildcard=($p.wildcard_endpoint_allowed -eq $false); no_redirects=($p.redirects_allowed -eq $false)
 credential_unset=($null -eq $p.credential_reference); broker_credential_reuse_blocked=($p.broker_credential_reuse_allowed -eq $false); credential_revocation=($p.credential_revocation_required -eq $true); credential_rotation=($p.credential_rotation_required -eq $true)
 tls_hostname_verify=($p.tls_hostname_verification_required -eq $true); tls_cert_verify=($p.tls_certificate_verification_required -eq $true); safe_snapshot_only=($p.remote_safe_snapshot_only -eq $true)
 bounded_history=($p.history_if_enabled_must_be_bounded -eq $true); payload_limit=($p.payload_size_limit_required -eq $true); frequency_limit=($p.publish_frequency_limit_required -eq $true); timeout_limit=($p.timeout_limit_required -eq $true); retry_limit=($p.retry_limit_required -eq $true); backoff=($p.backoff_required -eq $true); queue_limit=($p.queue_depth_limit_required -eq $true); relay_ttl=($p.relay_ttl_required -eq $true)
 mobile_read_only=($p.mobile_read_only_required -eq $true); remote_commands_blocked=($p.remote_commands_allowed -eq $false); execution_blocked=($p.execution_allowed -eq $false); orders_blocked=($p.orders_allowed -eq $false); audit_body_blocked=($p.audit_payload_body_allowed -eq $false)
 cost_gate=($p.cost_ceiling_required -eq $true); ops_review=($p.operations_complexity_review_required -eq $true); kill_switch=($p.kill_switch_required -eq $true); rollback_none=($p.rollback_to_none_required -eq $true); approval_gate=($p.operator_approval_required_before_activation -eq $true)
}
$failed=@($checks.GetEnumerator()|Where-Object{-not [bool]$_.Value}|ForEach-Object{$_.Key});$verdict=if($failed.Count-eq 0){"PASS"}else{"REVIEW_REQUIRED"}
$result=[ordered]@{schema_version="0.1";verdict=$verdict;provider_selected=[bool]$p.provider_selected;transport_enabled=[bool]$p.transport_enabled;network_attempted=$false;credential_loaded=$false;endpoint_resolved=$false;payload_transmitted=$false;checks=$checks;failed_checks=$failed}
if($Json){$result|ConvertTo-Json -Depth 8}else{Write-Host "TLS Relay Pre-Activation Gate";Write-Host ("Verdict : "+$verdict);Write-Host ("Provider selected : "+$result.provider_selected);Write-Host ("Transport enabled : "+$result.transport_enabled)}
if($verdict -eq "PASS"){exit 0};exit 1
