@echo off
REM SAVE_RESULTS.bat - copy result folders from this install's data\output back to the master's data\output.
REM   SAVE_RESULTS.bat                     list the folders and choose (interactive)
REM   SAVE_RESULTS.bat -All [-NoVideo]     all folders that are not yet on the master
REM   SAVE_RESULTS.bat <name> [<name>...] [-NoVideo]
REM Shows the size first, refuses if it would exceed the master's free space. Never deletes anything on the master.
setlocal EnableExtensions
call "%~dp0tools\mmuav_env.cmd"
set "PSModulePath="
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\save_results.ps1" %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%
