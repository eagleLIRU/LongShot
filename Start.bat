@echo off
setlocal
cd /d "%~dp0"
title LongShot - Local application
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start.ps1"
if errorlevel 1 (
 echo.
 echo Startup did not complete. Please check startup.log in this folder.
 pause
 exit /b 1
)
