@echo off
REM RUN_VIDEO.bat - run the tracker with this install's private Python env and ffmpeg.
REM   Double-click: selection windows.   RUN_VIDEO.bat --help: command-line options (passed to repo\run_video.bat).
setlocal EnableExtensions
call "%~dp0tools\mmuav_env.cmd"
call "%~dp0repo\run_video.bat" %*
set "RC=%ERRORLEVEL%"
echo.
echo Results are in %~dp0data\output\
echo If this PC clears C: at every restart, run SAVE_RESULTS.bat before shutting down.
exit /b %RC%
