@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title AI-Kiwoom-Gateway - Login and Recovery

set "REPO=D:\chatgpr\AI-Kiwoom-Gateway"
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
echo [INFO] Stopping the existing Adapter gracefully...
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$p=Get-CimInstance Win32_Process -Filter \"Name='AI.Kiwoom.OpenApi.WindowsAdapter.exe'\"; foreach($x in $p){Stop-Process -Id $x.ProcessId -ErrorAction Stop}; Start-Sleep -Seconds 2; if(Get-CimInstance Win32_Process -Filter \"Name='AI.Kiwoom.OpenApi.WindowsAdapter.exe'\"){Write-Error 'Adapter still running'; exit 1}"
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
echo [INFO] Adapter is not running.
echo Starting the existing Gateway startup script...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%START_SCRIPT%"
if errorlevel 1 (
    echo [WARNING] Startup script returned an error.
    echo Checking whether the Adapter was started...
)
goto WAIT_STATUS

:START_ADAPTER
echo [INFO] Starting Adapter with the existing login arguments...
start "Kiwoom OpenAPI Adapter" /D "%REPO%\05_Adapters\kiwoom_openapi_windows\bin\Release\net6.0-windows\win-x86" "%ADAPTER_EXE%" --bind 127.0.0.1 --port 18765 --login --research-history-probe
goto WAIT_STATUS

:WAIT_STATUS
echo.
echo [INFO] Waiting for Gateway connection...
set "CONNECTED="

for /l %%I in (1,1,30) do (
    for /f %%S in ('powershell.exe -NoProfile -Command "try {$s=Invoke-RestMethod 'http://127.0.0.1:18765/status' -TimeoutSec 2; if($s.Connected -eq $true){'CONNECTED'}else{'WAIT'}} catch {'WAIT'}"') do set "CONNECTED=%%S"
    if "!CONNECTED!"=="CONNECTED" goto SHOW_STATUS
    timeout /t 1 /nobreak >nul
)

echo [WARNING] Gateway did not connect within 30 seconds.
echo Complete login in the Kiwoom login window if it is displayed.

:SHOW_STATUS
echo.
echo ---------------- Gateway Status ----------------
powershell.exe -NoProfile -Command "try {$s=Invoke-RestMethod 'http://127.0.0.1:18765/status' -TimeoutSec 5; $s | Select-Object State,Connected,ExecutionEnabled,RealtimeRegistered,SetRealRegReturnCode,RawRealtimeCallbackCount,LastRealtimeAt | Format-List} catch {Write-Host 'Gateway status unavailable.'}"

echo.
echo ---------------- Consumer Health ----------------
powershell.exe -NoProfile -Command "try {$h=Invoke-RestMethod 'http://127.0.0.1:18766/health' -TimeoutSec 5; $h | ConvertTo-Json -Depth 4} catch {Write-Host 'Consumer health unavailable.'}"

echo.
echo Gateway:  %STATUS_URL%
echo Consumer: %HEALTH_URL%
echo.
echo NOTE: Connected does not guarantee realtime market data.
echo Execution must remain disabled during diagnostics.
pause
exit /b 0
