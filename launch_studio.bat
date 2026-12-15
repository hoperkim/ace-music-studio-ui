@echo off
title ACE Music Studio UI
cd /d "%~dp0"
set "PYTHONUTF8=1"

set "PY_EXE=python"
if exist "%~dp0.venv\Scripts\python.exe" set "PY_EXE=%~dp0.venv\Scripts\python.exe"

powershell -NoProfile -Command "try { $c = New-Object System.Net.Sockets.TcpClient('127.0.0.1', 23765); $c.Close(); exit 0 } catch { exit 1 }"
if %errorlevel%==0 (
    echo [ACE Music Studio] Server already running at http://127.0.0.1:23765
    start "" "http://127.0.0.1:23765"
    exit /b 0
)

"%PY_EXE%" "%~dp0ace_studio_ui.py" %*
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Server exited with code %errorlevel%.
    pause
)
