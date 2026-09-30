param([switch]$Json)
. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo=Get-OpsRepoRoot; $config=Get-OpsConfig $repo; Assert-OpsSafety $repo $config
$path=Join-Path $repo "10_Ops\config\tls_relay_pre_network_gate_v0.1.json"
if(-not(Test-Path $path)){throw "TLS relay pre-network policy missing"}
$p=Get-Content -Raw $path|ConvertFrom-Json
$checks=[ordered]@{
 design_only=([string]$p.status -eq "PRE_NETWORK_DESIGN_ONLY"); relay_selected=([string]$p.transport -eq "TLS_AUTHENTICATED_RELAY")
 transport_disabled=($p.transport_enabled -eq $false); no_network_egress=($p.network_egress_allowed -eq $false); endpoint_unset=($null -eq $p.endpoint)
 allowlist_empty=(@($p.endpoint_allowlist).Count -eq 0); no_wildcard=($p.wildcard_endpoint_allowed -eq $false); no_redirects=($p.redirects_allowed -eq $false)
 credential_unset=($null -eq $p.credential_reference); broker_credential_reuse_blocked=($p.broker_credential_reuse_allowed -eq $false)
 tls_required=($p.tls_required -eq $true); tls_hostname_verify=($p.tls_hostname_verification_required -eq $true); tls_cert_verify=($p.tls_certificate_verification_required -eq $true); no_tls_bypass=($p.tls_verification_bypass_allowed -eq $false)
 localhost_required=($p.gateway_localhost_only_required -eq $true); no_local_listener=($p.local_remote_listener_allowed -eq $false); no_inbound_control=($p.inbound_control_channel_allowed -eq $false)
 safe_snapshot_only=($p.remote_safe_snapshot_only -eq $true); raw_export_blocked=($p.raw_market_payload_export_allowed -eq $false); mobile_read_only=($p.mobile_read_only_required -eq $true)
 remote_commands_blocked=($p.remote_commands_allowed -eq $false); execution_blocked=($p.execution_allowed -eq $false); orders_blocked=($p.orders_allowed -eq $false); audit_body_blocked=($p.audit_payload_body_allowed -eq $false)
 payload_hash_required=($p.payload_sha256_required -eq $true); freshness_required=($p.freshness_timestamp_required -eq $true); bounded_retry=($p.bounded_retry_required -eq $true); timeout_required=($p.publish_timeout_required -eq $true); bounded_queue=($p.bounded_queue_required -eq $true); relay_ttl=($p.relay_ttl_required -eq $true); failure_isolation=($p.failure_isolation_required -eq $true); rollback_required=($p.rollback_and_revoke_required -eq $true); approval_required=($p.operator_approval_required_before_network -eq $true)
}
$failed=@($checks.GetEnumerator()|Where-Object{-not [bool]$_.Value}|ForEach-Object{$_.Key});$verdict=if($failed.Count-eq 0){"PASS"}else{"REVIEW_REQUIRED"}
$result=[ordered]@{schema_version="0.1";verdict=$verdict;transport=[string]$p.transport;transport_enabled=[bool]$p.transport_enabled;network_attempted=$false;endpoint_resolved=$false;credential_loaded=$false;tls_session_created=$false;payload_transmitted=$false;checks=$checks;failed_checks=$failed}
if($Json){$result|ConvertTo-Json -Depth 8}else{Write-Host "TLS Relay Pre-Network Gate";Write-Host ("Verdict   : "+$verdict);Write-Host ("Transport : "+$result.transport);Write-Host ("Enabled   : "+$result.transport_enabled)}
if($verdict -eq "PASS"){exit 0};exit 1
