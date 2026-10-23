# Pure policy helper for a future operator-approved 005930 / 0D shadow probe.
# This file does not call HTTP, control processes, or trigger an Adapter lifecycle.
Set-StrictMode -Version Latest

function Test-Issue22StockProbePolicy {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory=$true)][bool]$ExecutionEnabled,
        [Parameter(Mandatory=$true)][bool]$OrdersAuthorized,
        [Parameter(Mandatory=$true)][ValidateSet("CLEAR","ACTIVE","UNKNOWN")][string]$CheckpointState,
        [Parameter(Mandatory=$true)][ValidateSet("VERIFIED","UNKNOWN","MISMATCH")][string]$AdapterIdentity,
        [Parameter(Mandatory=$true)][ValidateSet("READY","NOT_READY","UNKNOWN")][string]$ConsumerHealth,
        [Parameter(Mandatory=$true)][bool]$DownstreamCheckpointsVerified,
        [Parameter(Mandatory=$true)][bool]$FuturesRealtimeRegistered,
        [Parameter(Mandatory=$true)][bool]$StockStatusAvailable,
        [Parameter(Mandatory=$true)][bool]$StockEnabled,
        [Parameter(Mandatory=$true)][bool]$StockRegistered,
        [Parameter(Mandatory=$true)][AllowEmptyCollection()][string[]]$StockSymbols,
        [Parameter(Mandatory=$true)][string]$Symbol,
        [Parameter(Mandatory=$true)][string]$Endpoint,
        [Parameter(Mandatory=$true)][int]$DurationSec,
        [Parameter(Mandatory=$true)][int]$ReconnectAttempts,
        [Parameter(Mandatory=$true)][bool]$OperatorApprovedLifecycle
    )

    $reason = "PREFLIGHT_POLICY_PASS"
    if ($ExecutionEnabled -or $OrdersAuthorized) {
        $reason = "SAFETY_INVARIANT_VIOLATION"
    } elseif ($CheckpointState -ne "CLEAR") {
        $reason = "PROTECTED_CHECKPOINT_ACTIVE_OR_UNKNOWN"
    } elseif ($AdapterIdentity -ne "VERIFIED") {
        $reason = "ADAPTER_IDENTITY_UNVERIFIED"
    } elseif ($ConsumerHealth -ne "READY") {
        $reason = "CONSUMER_NOT_READY_OR_UNKNOWN"
    } elseif (-not $DownstreamCheckpointsVerified) {
        $reason = "DOWNSTREAM_CHECKPOINTS_UNVERIFIED"
    } elseif (-not $FuturesRealtimeRegistered) {
        $reason = "FUTURES_BASE_NOT_READY"
    } elseif (-not $StockStatusAvailable) {
        $reason = "STOCK_STATUS_UNAVAILABLE"
    } elseif (-not $StockEnabled -or -not $StockRegistered) {
        $reason = "STOCK_SUBSCRIPTION_MISSING"
    } elseif (@($StockSymbols).Count -ne 1 -or $StockSymbols[0] -cne "005930") {
        $reason = "STOCK_SYMBOL_SET_NOT_EXACTLY_005930"
    } elseif ($Symbol -cne "005930") {
        $reason = "SYMBOL_NOT_APPROVED"
    } elseif ($Endpoint -cne "0D") {
        $reason = "ENDPOINT_NOT_APPROVED"
    } elseif ($DurationSec -lt 1 -or $DurationSec -gt 60) {
        $reason = "DURATION_OUT_OF_BOUNDS"
    } elseif ($ReconnectAttempts -ne 0) {
        $reason = "RECONNECT_RETRIES_FORBIDDEN"
    } elseif (-not $OperatorApprovedLifecycle) {
        $reason = "LIFECYCLE_APPROVAL_REQUIRED"
    }

    return [pscustomobject]@{
        allowed = ($reason -eq "PREFLIGHT_POLICY_PASS")
        reason_code = $reason
        process_control_performed = $false
        login_performed = $false
        execution_used = $false
        orders_used = $false
    }
}
