@echo off
setlocal
set "SCRIPT=%~dp0validate_local.ps1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" -Profile SafeOffline
set "RC=%ERRORLEVEL%"
echo.
echo SafeOffline validation finished with exit code %RC%.
echo See the timestamped summary under runtime_data\validation\local-runner.
pause
exit /b %RC%
