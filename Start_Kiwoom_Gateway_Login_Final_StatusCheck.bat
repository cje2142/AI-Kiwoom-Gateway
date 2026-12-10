@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title AI-Kiwoom-Gateway - Login and Recovery

set "REPO=%~dp0"
if "%REPO:~-1%"=="\" set "REPO=%REPO:~0,-1%"
set "START_SCRIPT=%REPO%\10_Ops\scripts\start_gateway.ps1"
set "ADAPTER_EXE=%REPO%\05_Adapters\kiwoom_openapi_windows\bin\Release\net6.0-windows\win-x86\AI.Kiwoom.OpenApi.WindowsAdapter.exe"
set "STATUS_URL=http://127.0.0.1:18765/status"
set "HEALTH_URL=http://127.0.0.1:18766/health"

echo ==================================================
echo   AI-Kiwoom-Gateway + Kiwoom API Login
echo ==================================================
echo.

if not exist "%ADAPTER_EXE%" (
    echo [ERROR] Adapter executable not found:
    echo %ADAPTER_EXE%
    pause
    exit /b 1
)

if not exist "%START_SCRIPT%" (
    echo [ERROR] Gateway startup script not found:
    echo %START_SCRIPT%
    pause
    exit /b 1
)

REM Detect Gateway state and Adapter process.
set "STATE=STOPPED"
for /f %%S in ('powershell.exe -NoProfile -Command "$p=Get-CimInstance Win32_Process -Filter \"Name=''AI.Kiwoom.OpenApi.WindowsAdapter.exe''\"; try {$s=Invoke-RestMethod 'http://127.0.0.1:18765/status' -TimeoutSec 3; if($s.Connected -eq $true){'CONNECTED'}else{'DISCONNECTED'}} catch {if($p){'RUNNING_UNKNOWN'}else{'STOPPED'}}"') do set "STATE=%%S"

if "!STATE!"=="CONNECTED" goto SHOW_STATUS
if "!STATE!"=="DISCONNECTED" goto RECOVER
if "!STATE!"=="RUNNING_UNKNOWN" goto UNKNOWN
if "!STATE!"=="STOPPED" goto START_GATEWAY

echo [ERROR] Unable to determine Gateway state.
pause
exit /b 2

:RECOVER
echo [WARNING] Adapter is running but Gateway is disconnected.
echo.
echo The existing Adapter may have an open Kiwoom login window.
echo Restarting it will interrupt the current Gateway process.
echo.
choice /C YN /N /M "Restart Adapter and request Kiwoom login? (Y/N): "
if errorlevel 2 goto SHOW_STATUS

echo.
echo [INFO] Requesting a graceful Adapter window close...
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$items=@(Get-Process -Name 'AI.Kiwoom.OpenApi.WindowsAdapter' -ErrorAction SilentlyContinue); if(-not $items){exit 0}; foreach($item in $items){if(-not $item.CloseMainWindow()){Write-Error 'Adapter did not accept a graceful close request'; exit 1}}; foreach($item in $items){if(-not $item.WaitForExit(15000)){Write-Error 'Adapter did not exit within 15 seconds; no force termination was attempted'; exit 1}}; exit 0"
if errorlevel 1 (
    echo [ERROR] Adapter did not stop cleanly.
    echo No new Adapter was started.
    pause
    exit /b 3
)
goto START_ADAPTER

:UNKNOWN
echo [WARNING] Adapter process exists but its status endpoint is unavailable.
echo Do not start a duplicate Adapter.
echo Check the existing login window and process first.
goto SHOW_STATUS

:START_GATEWAY
call :ENSURE_SOURCE_INSTALLATION_ID
if errorlevel 1 goto SOURCE_ID_ERROR
echo [INFO] Adapter is not running.
echo Starting the existing Gateway startup script...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%START_SCRIPT%"
if errorlevel 1 (
    echo [WARNING] Startup script returned an error.
    echo Checking whether the Adapter was started...
)
goto WAIT_STATUS

:START_ADAPTER
call :ENSURE_SOURCE_INSTALLATION_ID
if errorlevel 1 goto SOURCE_ID_ERROR
echo [INFO] Starting Adapter with the existing login arguments...
start "Kiwoom OpenAPI Adapter" /D "%REPO%\05_Adapters\kiwoom_openapi_windows\bin\Release\net6.0-windows\win-x86" "%ADAPTER_EXE%" --bind 127.0.0.1 --port 18765 --login --source-installation-id "%AIKG_SOURCE_INSTALLATION_ID%"
goto WAIT_STATUS

:WAIT_STATUS
echo.
echo [INFO] Waiting for Adapter READY, realtime registration, and matching SourceInstallationId...
set "CONNECTED="

for /l %%I in (1,1,30) do (
    for /f %%S in ('powershell.exe -NoProfile -Command "try {$s=Invoke-RestMethod 'http://127.0.0.1:18765/status' -TimeoutSec 2; if($s.State -eq 'READY' -and $s.Connected -eq $true -and $s.RealtimeRegistered -eq $true -and $s.ExecutionEnabled -eq $false -and $s.SourceInstallationId -eq $env:AIKG_SOURCE_INSTALLATION_ID){'READY'}else{'WAIT'}} catch {'WAIT'}"') do set "CONNECTED=%%S"
    if "!CONNECTED!"=="READY" goto SHOW_STATUS
    timeout /t 1 /nobreak >nul
)

echo [WARNING] Gateway did not connect within 30 seconds.
echo Complete login in the Kiwoom login window if it is displayed.

:SHOW_STATUS
echo.
echo ---------------- Gateway Connection Diagnosis ----------------
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; try { $s=Invoke-RestMethod 'http://127.0.0.1:18765/status' -TimeoutSec 5; $cp=$s.PSObject.Properties['Connected']; if ($null -eq $cp -or $cp.Value -isnot [bool]) { $verdict='UNKNOWN (Connected field missing or not Boolean)' } elseif ($cp.Value -eq $true) { $verdict='OPENAPI_CONNECTED (API reports Connected=True)' } else { $verdict='NOT_CONNECTED (API reports Connected=False)' }; Write-Host ('Connection verdict       : ' + $verdict); Write-Host ('Gateway state            : ' + $(if ($null -ne $s.State) {$s.State} else {'UNKNOWN'})); Write-Host ('OpenAPI Connected        : ' + $(if ($null -eq $cp) {'UNKNOWN'} else {$cp.Value})); Write-Host ('ServerType               : ' + $(if ($null -ne $s.ServerType) {$s.ServerType} else {'UNKNOWN'})); Write-Host ('FrontFutureCode          : ' + $(if ($null -ne $s.FrontFutureCode) {$s.FrontFutureCode} else {'UNKNOWN'})); Write-Host ('ExecutionEnabled         : ' + $(if ($null -ne $s.ExecutionEnabled) {$s.ExecutionEnabled} else {'UNKNOWN'})); Write-Host ('RealtimeRegistered       : ' + $(if ($null -ne $s.RealtimeRegistered) {$s.RealtimeRegistered} else {'UNKNOWN'})); Write-Host ('SetRealRegReturnCode     : ' + $(if ($null -ne $s.SetRealRegReturnCode) {$s.SetRealRegReturnCode} else {'UNKNOWN'})); Write-Host ('RawRealtimeCallbackCount : ' + $(if ($null -ne $s.RawRealtimeCallbackCount) {$s.RawRealtimeCallbackCount} else {'UNKNOWN'})); Write-Host ('LastRealtimeAt           : ' + $(if ($null -ne $s.LastRealtimeAt -and [string]$s.LastRealtimeAt -ne '') {$s.LastRealtimeAt} else {'UNKNOWN'})); if ($null -ne $s.RawRealtimeCallbackCount -and [long]$s.RawRealtimeCallbackCount -gt 0) { Write-Host 'Realtime evidence        : CALLBACK_COUNT_GT_ZERO (not proof of current freshness)' } else { Write-Host 'Realtime evidence        : NOT_CONFIRMED (callback count absent or zero)' } } catch { Write-Host 'Connection verdict       : UNKNOWN (status endpoint unavailable or invalid response)'; Write-Host ('Status error              : ' + $_.Exception.Message) }"

echo.
echo Adapter source/cursor status:
powershell.exe -NoProfile -Command "try {$s=Invoke-RestMethod 'http://127.0.0.1:18765/status' -TimeoutSec 5; [pscustomobject]@{SourceIdentity=$s.SourceIdentity;AdapterSequence=$s.AdapterSequence;ExecutionEnabled=$s.ExecutionEnabled;RealtimeRegistered=$s.RealtimeRegistered}|ConvertTo-Json -Compress} catch {Write-Host 'Adapter identity status unavailable.'}"

echo ---------------- Consumer Health ----------------
powershell.exe -NoProfile -Command "try {$h=Invoke-RestMethod 'http://127.0.0.1:18766/health' -TimeoutSec 5; $h | ConvertTo-Json -Depth 4} catch {Write-Host 'Consumer health unavailable.'}"

echo.
echo ---------------- Storage Host Status ----------------
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%REPO%\10_Ops\scripts\status_storage_ingestion_host.ps1" -RepositoryRoot "%REPO%"
echo NOTE: This login batch does not start the Storage Host.

echo.
echo Gateway:  %STATUS_URL%
echo Consumer: %HEALTH_URL%
echo.
echo NOTE: OpenAPI Connected=True confirms only the API-reported connection state.
echo Realtime callback count alone does not prove current market-data freshness.
echo Execution must remain disabled during diagnostics.
pause
exit /b 0

:ENSURE_SOURCE_INSTALLATION_ID
if not defined AIKG_SOURCE_INSTALLATION_ID set /p "AIKG_SOURCE_INSTALLATION_ID=Enter owner-retained SourceInstallationId UUID (not saved): "
powershell.exe -NoProfile -Command "$id=[Guid]::Empty; if(-not [Guid]::TryParse($env:AIKG_SOURCE_INSTALLATION_ID,[ref]$id)){exit 1}; exit 0"
if errorlevel 1 exit /b 1
exit /b 0

:SOURCE_ID_ERROR
echo [ERROR] A valid owner-retained AIKG_SOURCE_INSTALLATION_ID is required.
echo No Adapter was started.
pause
exit /b 4
