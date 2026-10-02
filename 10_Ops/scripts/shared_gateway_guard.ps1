param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("AI-Kiwoom-Gateway","AI-Futures-Trading-Master","AI-Trading-Market-Master")]
    [string]$Requester,
    [Parameter(Mandatory=$true)]
    [ValidateSet("READ","CONSUMER_RECONNECT","ADAPTER_RESTART","OPENAPI_RELOGIN")]
    [string]$Action,
    [string]$Reason = "",
    [switch]$Json
)

$stateText = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "shared_gateway_state.ps1") -Json
if ($LASTEXITCODE -ne 0) { throw "shared_gateway_state failed" }
$state = ($stateText | Out-String) | ConvertFrom-Json

$allowed = $false
$requiresOperatorApproval = $false
$reasonCode = "UNSET"

switch ($Action) {
    "READ" {
        $allowed = $true
        $reasonCode = "READ_ONLY_SHARED_USE_ALLOWED"
    }
    "CONSUMER_RECONNECT" {
        if ($state.gateway.reusable_session -eq $true) {
            $allowed = $true
            $reasonCode = if ([string]$state.gateway.lowest_failed_layer -eq "CONSUMER") {
                "LOWEST_FAILED_LAYER_CONSUMER"
            } else {
                "ADAPTER_HEALTHY_CONSUMER_ACTION_SAFE"
            }
        } else {
            $reasonCode = "ADAPTER_NOT_REUSABLE_REVIEW_REQUIRED"
            $requiresOperatorApproval = $true
        }
    }
    { $_ -in @("ADAPTER_RESTART","OPENAPI_RELOGIN") } {
        if ($state.protected_checkpoint.active -eq $true) {
            $reasonCode = "PROTECTED_CHECKPOINT_WINDOW"
            $requiresOperatorApproval = $true
        } elseif ($state.gateway.reusable_session -eq $true) {
            $reasonCode = "HEALTHY_SHARED_SESSION_REUSE_REQUIRED"
        } elseif (
            [string]$state.gateway.lowest_failed_layer -in @("ADAPTER","OPENAPI_LOGIN")
        ) {
            $allowed = $true
            $reasonCode = "LOWEST_FAILED_LAYER_REQUIRES_LIFECYCLE_RECOVERY"
        } else {
            $reasonCode = "LOWEST_FAILED_LAYER_IS_NOT_ADAPTER"
        }
    }
}

$result = [ordered]@{
    schema_version = "shared-gateway-guard-0.1"
    generated_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    requester = $Requester
    requested_action = $Action
    reason = $Reason
    allowed = $allowed
    requires_operator_approval = $requiresOperatorApproval
    reason_code = $reasonCode
    gateway_reusable = [bool]$state.gateway.reusable_session
    lowest_failed_layer = [string]$state.gateway.lowest_failed_layer
    protected_checkpoint = $state.protected_checkpoint
    lifecycle_owner = [string]$state.lifecycle_owner
    process_control_performed = $false
    login_performed = $false
    execution_used = $false
    orders_used = $false
}

if ($Json) {
    $result | ConvertTo-Json -Depth 10
} else {
    Write-Host "Shared Gateway Guard"
    Write-Host ("Requester : " + $Requester)
    Write-Host ("Action    : " + $Action)
    Write-Host ("Allowed   : " + $allowed)
    Write-Host ("Reason    : " + $reasonCode)
    if ($requiresOperatorApproval) { Write-Host "Operator approval required." }
}

if ($allowed) { exit 0 }
if ($requiresOperatorApproval) { exit 2 }
exit 1
