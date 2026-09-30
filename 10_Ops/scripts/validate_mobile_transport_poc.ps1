param([switch]$Json)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
Assert-OpsSafety $repo $config

$policyPath = Join-Path $repo "10_Ops\config\mobile_transport_poc_v0.1.json"
if (-not (Test-Path $policyPath)) { throw "Mobile transport PoC policy missing" }
$policy = Get-Content -Raw $policyPath | ConvertFrom-Json

$checks = [ordered]@{
    design_only = ([string]$policy.status -eq "DESIGN_ONLY")
    disabled = ($policy.enabled -eq $false)
    dry_run_only = ([string]$policy.mode -eq "DRY_RUN_SERIALIZE_ONLY")
    approved_source = ([string]$policy.source -eq "runtime_data/ops/state/remote_status_snapshot.json")
    endpoint_unset = ($null -eq $policy.endpoint)
    credential_unset = ($null -eq $policy.credential_reference)
    no_network_egress = ($policy.network_egress_allowed -eq $false)
    no_external_listener = ($policy.external_listener_enabled -eq $false)
    no_inbound_control = ($policy.inbound_control_channel_allowed -eq $false)
    read_only = ($policy.read_only -eq $true)
    broker_credential_reuse_blocked = ($policy.broker_credential_reuse_allowed -eq $false)
    raw_payload_export_blocked = ($policy.raw_market_payload_export_allowed -eq $false)
    account_identifier_export_blocked = ($policy.account_identifier_export_allowed -eq $false)
    process_identifier_export_blocked = ($policy.process_identifier_export_allowed -eq $false)
    local_path_export_blocked = ($policy.local_path_export_allowed -eq $false)
    machine_identifier_export_blocked = ($policy.machine_identifier_export_allowed -eq $false)
    remote_commands_blocked = ($policy.remote_commands_allowed -eq $false)
    execution_blocked = ($policy.execution_allowed -eq $false)
    orders_blocked = ($policy.orders_allowed -eq $false)
    retries_disabled = ($policy.retries_enabled -eq $false)
    gateway_blocking_blocked = ($policy.gateway_blocking_allowed -eq $false)
    audit_payload_body_blocked = ($policy.audit_payload_body_allowed -eq $false)
    approval_required = ($policy.operator_approval_required_before_real_transport -eq $true)
}

$failed = @($checks.GetEnumerator() | Where-Object { -not [bool]$_.Value } | ForEach-Object { $_.Key })
$verdict = if ($failed.Count -eq 0) { "PASS" } else { "REVIEW_REQUIRED" }
$result = [ordered]@{
    schema_version = "0.1"; verdict = $verdict; mode = [string]$policy.mode; enabled = [bool]$policy.enabled
    network_attempted = $false; listener_created = $false; firewall_changed = $false; routes_changed = $false
    credential_loaded = $false; payload_transmitted = $false; checks = $checks; failed_checks = $failed
}
if ($Json) { $result | ConvertTo-Json -Depth 8 }
else {
    Write-Host "Mobile Transport PoC Validation"; Write-Host ("Verdict : " + $verdict)
    Write-Host ("Mode    : " + $result.mode); Write-Host ("Enabled : " + $result.enabled)
    if ($failed.Count -gt 0) { Write-Host ("Failed  : " + ($failed -join ",")) }
}
if ($verdict -eq "PASS") { exit 0 }
exit 1
