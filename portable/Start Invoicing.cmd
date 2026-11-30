@echo off
setlocal
title ARC Invoicing Portable
if not exist "%~dp0runtime\python.exe" (
    echo The bundled runtime is missing. Copy the entire portable folder and try again.
    pause
    exit /b 1
)
pushd "%~dp0" || exit /b 1
"%~dp0runtime\python.exe" -B "%~dp0runtime\launch.py" %*
set "ARC_EXIT_CODE=%ERRORLEVEL%"
popd
if not "%ARC_EXIT_CODE%"=="0" pause
exit /b %ARC_EXIT_CODE%
