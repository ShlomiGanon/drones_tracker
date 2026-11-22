@echo off
REM Run the authors' MMA-SORT tracker on your own video(s).
REM   Double-click: selection windows (RGB required, IR and EVENT optional).
REM   run_video.bat --help   for the command-line options.
setlocal EnableExtensions
cd /d "%~dp0"
set "PY="
if exist "python_exe.txt" set /p PY=<"python_exe.txt"
if not defined PY goto :nosetup
if not exist "%PY%" goto :nosetup
"%PY%" -X utf8 "%~dp0scripts\run_video.py" %*
set "RC=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RC%

:nosetup
echo The Python environment was not found. Run setup.bat first (see ..\docs\RUN_STEPS.md).
if "%~1"=="" pause
exit /b 1
