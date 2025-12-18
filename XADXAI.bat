@echo off
REM Batch wrapper for XADXAI.ps1 to enable double-click execution
REM This bypasses PowerShell execution policy restrictions

cd /d "%~dp0"
powershell.exe -ExecutionPolicy Bypass -NoProfile -File "%~dp0XADXAI.ps1"

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Script encountered an error. Exit code: %ERRORLEVEL%
    pause
)

