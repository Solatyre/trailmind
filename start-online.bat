@echo off
setlocal
set "ROOT=%~dp0"
where pwsh >nul 2>nul
if %errorlevel%==0 (
  pwsh -ExecutionPolicy Bypass -File "%ROOT%start-online.ps1" %*
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%start-online.ps1" %*
)
if errorlevel 1 pause
