param([switch]$Json)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")

$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
Assert-OpsSafety $repo $config

$policyPath = Join-Path $repo "10_Ops\config\remote_transport_policy_v0.1.json"
if (-not (Test-Path $policyPath)) {
    throw "Remote transport policy missing"
}
$policy = Get-Content -Raw $policyPath | ConvertFrom-Json

$checks = [ordered]@{
    transport_disabled = ($policy.enabled -eq $false)
    transport_none = ([string]$policy.transport -eq "NONE")
    listener_disabled = ($policy.external_listener_enabled -eq $false)
    no_listener_scope = ([string]$policy.bind_scope -eq "NO_LISTENER")
    read_only = ($policy.read_only -eq $true)
    auth_required = ($policy.authentication_required -eq $true)
    encryption_required = ($policy.encryption_required -eq $true)
    remote_commands_blocked = ($policy.remote_commands_allowed -eq $false)
    broker_login_blocked = ($policy.broker_login_allowed -eq $false)
    process_control_blocked = ($policy.process_control_allowed -eq $false)
    execution_blocked = ($policy.execution_allowed -eq $false)
    orders_blocked = ($policy.orders_allowed -eq $false)
    retention_control_blocked = ($policy.retention_control_allowed -eq $false)
    credential_export_blocked = ($policy.credential_export_allowed -eq $false)
    raw_payload_export_blocked = ($policy.raw_market_payload_export_allowed -eq $false)
    account_identifier_export_blocked = ($policy.account_identifier_export_allowed -eq $false)
    secret_storage_blocked = ($policy.secret_storage_allowed -eq $false)
    audit_required = ($policy.audit_required_before_enable -eq $true)
    operator_approval_required = ($policy.operator_approval_required_before_enable -eq $true)
}

$failed = @($checks.GetEnumerator() | Where-Object { -not [bool]$_.Value } | ForEach-Object { $_.Key })
$verdict = if ($failed.Count -eq 0) { "PASS" } else { "REVIEW_REQUIRED" }

$result = [ordered]@{
    schema_version = "0.1"
    policy_version = [string]$policy.version
    verdict = $verdict
    enabled = [bool]$policy.enabled
    transport = [string]$policy.transport
    external_listener_enabled = [bool]$policy.external_listener_enabled
    checks = $checks
    failed_checks = $failed
    values_emitted = $false
    network_changed = $false
    firewall_changed = $false
    routes_changed = $false
    listener_created = $false
}

if ($Json) {
    $result | ConvertTo-Json -Depth 8
} else {
    Write-Host "Remote Transport Policy Validation"
    Write-Host ("Verdict   : " + $verdict)
    Write-Host ("Enabled   : " + $result.enabled)
    Write-Host ("Transport : " + $result.transport)
    Write-Host ("Listener  : " + $result.external_listener_enabled)
    if ($failed.Count -gt 0) {
        Write-Host ("Failed    : " + ($failed -join ","))
    }
}

if ($verdict -eq "PASS") { exit 0 }
exit 1
