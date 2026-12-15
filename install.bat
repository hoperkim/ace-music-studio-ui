@echo off
setlocal
cd /d "%~dp0" || exit /b 1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0studio.ps1" install %*
if errorlevel 1 (
    if not defined ACEMUSIC_NO_PAUSE pause
    exit /b 1
)
exit /b 0
