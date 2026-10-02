param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("AI-Kiwoom-Gateway","AI-Futures-Trading-Master","AI-Trading-Market-Master")]
    [string]$Requester,
    [Parameter(Mandatory=$true)]
    [ValidateSet("READ","CONSUMER_RECONNECT","ADAPTER_RESTART","OPENAPI_RELOGIN")]
    [string]$Action,
    [string]$Reason = "",
    [switch]$Execute,
    [switch]$OperatorApproved,
    [switch]$ResearchHistoryProbe,
    [switch]$Json
)

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config

$guardArgs = @(
    "-NoProfile","-ExecutionPolicy","Bypass","-File",(Join-Path $PSScriptRoot "shared_gateway_guard.ps1"),
    "-Requester",$Requester,
    "-Action",$Action,
    "-Reason",$Reason,
    "-Json"
)
$guardText = & powershell.exe @guardArgs
$guardExit = $LASTEXITCODE
$guard = ($guardText | Out-String) | ConvertFrom-Json

$allowedByGuard = ($guardExit -eq 0 -and $guard.allowed -eq $true)
$approvalOverride = (
    $guardExit -eq 2 -and
    $guard.requires_operator_approval -eq $true -and
    $OperatorApproved
)
$effectiveAllowed = $allowedByGuard -or $approvalOverride

$result = [ordered]@{
    schema_version = "controlled-gateway-action-0.1"
    generated_at_utc = [DateTimeOffset]::UtcNow.ToString("o")
    requester = $Requester
    action = $Action
    reason = $Reason
    execute_requested = [bool]$Execute
    operator_approved = [bool]$OperatorApproved
    guard = $guard
    effective_allowed = $effectiveAllowed
    action_performed = $false
    action_result = $null
    login_performed = $false
    execution_used = $false
    orders_used = $false
}

if (-not $effectiveAllowed) {
    if ($Json) { $result | ConvertTo-Json -Depth 12 } else {
        Write-Host "Controlled Gateway Action BLOCKED"
        Write-Host ("Reason: " + [string]$guard.reason_code)
    }
    exit $(if ($guard.requires_operator_approval) { 2 } else { 1 })
}

if (-not $Execute -or $Action -eq "READ") {
    if ($Json) { $result | ConvertTo-Json -Depth 12 } else {
        Write-Host "Controlled Gateway Action PRECHECK PASS"
        Write-Host ("Action : " + $Action)
        Write-Host "No process control performed."
    }
    exit 0
}

switch ($Action) {
    "CONSUMER_RECONNECT" {
        $text = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "restart_consumer.ps1") -Json
        $exit = $LASTEXITCODE
        $result.action_performed = $true
        $result.action_result = ($text | Out-String) | ConvertFrom-Json
        if ($exit -ne 0) {
            if ($Json) { $result | ConvertTo-Json -Depth 12 }
            exit 1
        }
    }
    { $_ -in @("ADAPTER_RESTART","OPENAPI_RELOGIN") } {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "stop_gateway.ps1")
        if ($LASTEXITCODE -ne 0) { throw "stop_gateway failed" }

        $startArgs = @("-NoProfile","-ExecutionPolicy","Bypass","-File",(Join-Path $PSScriptRoot "start_gateway.ps1"))
        if ($ResearchHistoryProbe) { $startArgs += "-ResearchHistoryProbe" }
        & powershell.exe @startArgs
        $startExit = $LASTEXITCODE

        $result.action_performed = $true
        $result.action_result = [ordered]@{
            stop_completed = $true
            start_exit = $startExit
            manual_login_required = $true
            post_login_validation_required = $true
        }
        if ($startExit -ne 0) {
            if ($Json) { $result | ConvertTo-Json -Depth 12 }
            exit 1
        }
    }
}

Write-OpsLog $paths ("CONTROLLED_GATEWAY_ACTION requester=" + $Requester +
    " action=" + $Action +
    " executed=" + $Execute +
    " operator_approved=" + $OperatorApproved +
    " reason_code=" + [string]$guard.reason_code)

if ($Json) { $result | ConvertTo-Json -Depth 12 } else {
    Write-Host "Controlled Gateway Action COMPLETE"
    Write-Host ("Action: " + $Action)
}
exit 0
