@echo off
REM INSTALL.bat - install the MM-UAV package from this master folder onto a local disk.
REM   Double-click: choose the install folder (default C:\ -> C:\mmuav_portable) and answer a few questions.
REM   INSTALL.bat <parent folder> [-ClaudeCode yes|no] [-WithEvaluation|-NoEvaluation] [-CopyInput yes|no]
REM Logic: install\install.ps1. Downloads: install\external_tools.lock (pinned, SHA256-verified).
setlocal EnableExtensions
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
REM A PSModulePath inherited from PowerShell 7 can break Windows PowerShell 5.1; let 5.1 use its defaults.
set "PSModulePath="
if not exist "%PS%" (
  echo ERROR: Windows PowerShell was not found at %PS%.
  echo The installer needs Windows PowerShell 5.1 ^(part of Windows 10/11^).
  goto :end_fail
)
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0install\ps_check.ps1" >nul 2>&1
if not "%ERRORLEVEL%"=="42" (
  echo ERROR: PowerShell is not allowed to run script files on this PC ^(execution policy set by Group Policy^).
  echo Check with:  powershell -NoProfile -Command "Get-ExecutionPolicy -List"
  echo Ask the PC administrator to allow scripts for your user, or run the steps in docs\RUN_STEPS.md by hand.
  goto :end_fail
)
"%PS%" -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0install\install.ps1" %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%

:end_fail
if "%~1"=="" pause
exit /b 1
