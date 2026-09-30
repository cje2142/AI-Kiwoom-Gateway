param([switch]$Json)
. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
Assert-OpsSafety $repo $config
$path = Join-Path $repo "10_Ops\config\mobile_transport_selection_v0.1.json"
if (-not (Test-Path $path)) { throw "Mobile transport selection policy missing" }
$p = Get-Content -Raw $path | ConvertFrom-Json
$checks = [ordered]@{
 design_only=([string]$p.status -eq "DESIGN_SELECTION_ONLY"); transport_disabled=($p.transport_enabled -eq $false)
 preferred_relay=([string]$p.preferred_candidate -eq "TLS_AUTHENTICATED_RELAY"); fallback_tailscale=([string]$p.fallback_candidate -eq "TAILSCALE_PRIVATE")
 endpoint_unset=($null -eq $p.endpoint); credential_unset=($null -eq $p.credential_reference); no_network_egress=($p.network_egress_allowed -eq $false)
 no_local_remote_listener=($p.local_remote_listener_allowed -eq $false); no_public_listener=($p.public_listener_allowed -eq $false); no_inbound_control=($p.inbound_control_channel_allowed -eq $false)
 localhost_required=($p.gateway_localhost_only_required -eq $true); safe_snapshot_only=($p.remote_safe_snapshot_only -eq $true)
 raw_export_blocked=($p.raw_market_payload_export_allowed -eq $false); broker_credential_reuse_blocked=($p.broker_credential_reuse_allowed -eq $false)
 execution_blocked=($p.execution_allowed -eq $false); orders_blocked=($p.orders_allowed -eq $false)
 approval_gate=($p.operator_approval_required_before_network -eq $true); threat_gate=($p.threat_review_required_before_network -eq $true)
 auth_gate=($p.auth_validation_required_before_network -eq $true); tls_gate=($p.tls_validation_required_before_network -eq $true)
 isolation_gate=($p.failure_isolation_test_required_before_network -eq $true); rollback_gate=($p.rollback_test_required_before_network -eq $true)
}
$failed=@($checks.GetEnumerator()|Where-Object{-not [bool]$_.Value}|ForEach-Object{$_.Key})
$verdict=if($failed.Count -eq 0){"PASS"}else{"REVIEW_REQUIRED"}
$result=[ordered]@{schema_version="0.1";verdict=$verdict;preferred_candidate=[string]$p.preferred_candidate;transport_enabled=[bool]$p.transport_enabled;network_attempted=$false;listener_created=$false;credential_loaded=$false;payload_transmitted=$false;checks=$checks;failed_checks=$failed}
if($Json){$result|ConvertTo-Json -Depth 8}else{Write-Host "Mobile Transport Selection Validation";Write-Host ("Verdict   : "+$verdict);Write-Host ("Preferred : "+$result.preferred_candidate);Write-Host ("Enabled   : "+$result.transport_enabled)}
if($verdict -eq "PASS"){exit 0};exit 1
