param()

. (Join-Path $PSScriptRoot "Ops.Common.ps1")
$repo = Get-OpsRepoRoot
$config = Get-OpsConfig $repo
$paths = Initialize-OpsRuntime $repo $config
Assert-OpsSafety $repo $config
Write-OpsLog $paths "STOP requested"

function Stop-ManagedRole {
    param([string]$Role, [switch]$PreferWindowClose)
    $state = Get-ManagedProcessState $paths $Role
    if ($state.State -eq "NOT_STARTED") {
        Write-Host ($Role + ": not started")
        return
    }
    if ($state.State -eq "STALE_PID") {
        Remove-PidRecord $paths $Role
        Write-OpsLog $paths ($Role + " stale pid record removed")
        Write-Host ($Role + ": stale pid record removed")
        return
    }
    if ($state.State -ne "RUNNING" -or -not $state.Verified) {
        throw "$Role process identity could not be verified; refusing to terminate PID $($state.Pid)"
    }
    $process = Get-Process -Id $state.Pid -ErrorAction Stop
    if ($PreferWindowClose) {
        try {
            if ($process.CloseMainWindow()) {
                if ($process.WaitForExit(5000)) {
                    Remove-PidRecord $paths $Role
                    Write-OpsLog $paths "$Role stopped via window close pid=$($state.Pid)"
                    Write-Host ($Role + ": stopped")
                    return
                }
            }
        } catch { }
    }

    Stop-Process -Id $state.Pid -Force -ErrorAction Stop
    try { $process.WaitForExit(3000) | Out-Null } catch { }
    Remove-PidRecord $paths $Role
    Write-OpsLog $paths "$Role stopped pid=$($state.Pid)"
    Write-Host ($Role + ": stopped")
}

Stop-ManagedRole "consumer"
Stop-ManagedRole "adapter" -PreferWindowClose
Write-OpsLog $paths "STOP complete"
