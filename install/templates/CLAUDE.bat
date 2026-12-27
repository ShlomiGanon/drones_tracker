@echo off
REM CLAUDE.bat - open CMD in this package folder with the env, ffmpeg, Git and Claude Code on PATH, and start claude.
setlocal EnableExtensions
call "%~dp0tools\mmuav_env.cmd"
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
set "CLAUDE_CODE_GIT_BASH_PATH=%MMUAV_ROOT%\tools\git\bin\bash.exe"
if not exist "%USERPROFILE%\.local\bin\claude.exe" (
  echo Claude Code is not installed for this Windows user ^(C: was probably wiped^).
  echo Re-run INSTALL.bat from the master and answer Yes to "Install Claude Code".
  pause
  exit /b 1
)
REM Without this, typing "claude" in the package folder would run this CLAUDE.bat again (cmd searches the current
REM folder before PATH). With it, "claude" always means %USERPROFILE%\.local\bin\claude.exe.
set "NoDefaultCurrentDirectoryInExePath=1"
cd /d "%MMUAV_ROOT%"
echo Claude Code needs a new login after every reboot.
echo If this PC clears C: at every restart, run SAVE_RESULTS.bat before shutting down.
cmd /k ""%USERPROFILE%\.local\bin\claude.exe""
