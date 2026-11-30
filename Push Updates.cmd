@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\push_updates.ps1" %*
set "ARC_PUSH_EXIT=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %ARC_PUSH_EXIT%
