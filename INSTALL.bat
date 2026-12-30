@echo off
REM ======================================================================
REM  INSTALL.bat - makes the portable version. Just double-click it.
REM
REM  It asks where to put the folder "mmuav_portable" and downloads
REM  everything into it, once. This is the only step that needs the
REM  internet. Then open START.bat in that folder.
REM
REM  Start it again to repair the folder: only missing or damaged files
REM  are downloaded again.
REM
REM  Without windows:  INSTALL.bat D:\      (more: install\install.ps1)
REM ======================================================================
setlocal EnableExtensions
title Drone Tracker - portable version
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
REM A PSModulePath inherited from PowerShell 7 can break Windows PowerShell 5.1; let 5.1 use its defaults.
set "PSModulePath="
if not exist "%PS%" (
  echo ERROR: Windows PowerShell was not found. It is part of Windows 10 and 11.
  goto :end_fail
)
if not exist "%~dp0install\install.ps1" (
  echo It looks like INSTALL.bat was opened from inside a ZIP file.
  echo Right-click the ZIP file, choose "Extract All...", and start INSTALL.bat from the extracted folder.
  goto :end_fail
)
REM Files from a downloaded ZIP carry a "downloaded" mark; clear it on our own files.
set "HERE=%~dp0"
"%PS%" -NoProfile -Command "Get-ChildItem -LiteralPath $env:HERE -Recurse -File | Unblock-File" >nul 2>&1
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0install\ps_check.ps1" >nul 2>&1
if not "%ERRORLEVEL%"=="42" (
  echo ERROR: PowerShell is not allowed to run script files on this PC ^(execution policy set by Group Policy^).
  echo Ask the PC administrator to allow scripts for your user.
  goto :end_fail
)
"%PS%" -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0install\install.ps1" %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" if "%RC%"=="1" pause
exit /b %RC%

:end_fail
if "%~1"=="" pause
exit /b 1
