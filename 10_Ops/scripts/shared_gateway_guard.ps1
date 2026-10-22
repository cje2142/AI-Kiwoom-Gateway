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
$stateExit = $LASTEXITCODE
if ($stateExit -ne 0) { throw "shared_gateway_state failed" }
try { $state = ($stateText | Out-String) | ConvertFrom-Json }
catch { throw "shared_gateway_state output was not valid JSON; refusing lifecycle action" }

$allowed = $false
$requiresOperatorApproval = $false
$reasonCode = "UNSET"

# Fail closed if state/checkpoint data is absent or malformed. Never reinterpret
# an unknown checkpoint state as clear, and never permit a healthy shared
# Adapter restart merely to add a missing stock subscription.
$requiredState = @(
    $state.gateway,
    $state.protected_checkpoint,
    $state.adapter,
    $state.consumer,
    $state.safety
)
if ($requiredState -contains $null -or
    $null -eq $state.protected_checkpoint.active -or
    $null -eq $state.gateway.reusable_session -or
    $null -eq $state.gateway.lowest_failed_layer) {
    $reasonCode = "SHARED_STATE_INCOMPLETE_BLOCKED"
} elseif ($state.protected_checkpoint.active -ne $true -and
          $state.protected_checkpoint.active -ne $false) {
    $reasonCode = "PROTECTED_CHECKPOINT_UNKNOWN_BLOCKED"
} else {
    switch ($Action) {
        "READ" {
            $allowed = $true
            $reasonCode = "READ_ONLY_SHARED_USE_ALLOWED"
        }
        "CONSUMER_RECONNECT" {
            if ([string]$state.gateway.lowest_failed_layer -eq "CONSUMER") {
                $allowed = $true
                $reasonCode = "LOWEST_FAILED_LAYER_CONSUMER"
            } elseif ($state.gateway.reusable_session -eq $true) {
                $reasonCode = "CONSUMER_HEALTHY_RECONNECT_NOT_REQUIRED"
            } else {
                $reasonCode = "ADAPTER_NOT_REUSABLE_REVIEW_REQUIRED"
                $requiresOperatorApproval = $true
            }
        }
        { $_ -in @("ADAPTER_RESTART","OPENAPI_RELOGIN") } {
            if ($state.gateway.reusable_session -eq $true) {
                $reasonCode = "HEALTHY_SHARED_SESSION_REUSE_REQUIRED"
            } elseif ($state.protected_checkpoint.active -eq $true) {
                $reasonCode = "PROTECTED_CHECKPOINT_WINDOW"
                $requiresOperatorApproval = $true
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
}

$result = [ordered]@{
    schema_version = "shared-gateway-guard-0.2"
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
    stock_registration_checked = $false
    note = "Generic lifecycle guard does not infer stock registration from futures RealtimeRegistered. Use the separate stock probe policy and require stock status evidence."
    process_control_performed = $false
    login_performed = $false
    execution_used = $false
    orders_used = $false
}

if ($Json) { $result | ConvertTo-Json -Depth 10 }
else {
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
