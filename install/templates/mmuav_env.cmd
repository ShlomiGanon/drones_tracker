@echo off
REM mmuav_env.cmd - environment of this install. CALLed by RUN_VIDEO.bat, SAVE_RESULTS.bat and CLAUDE.bat (no setlocal here).
REM CONDA_EXE points at the PRIVATE Miniconda, so repo\setup.bat and PREFLIGHT.bat can never pick another conda
REM (e.g. C:\anaconda3) and create a second env there.
for %%i in ("%~dp0..") do set "MMUAV_ROOT=%%~fi"
set "MMUAV_ENV=%MMUAV_ROOT%\tools\miniconda3\envs\mmuav"
set "CONDA_EXE=%MMUAV_ROOT%\tools\miniconda3\Scripts\conda.exe"
set "CONDA_PREFIX="
set "CONDA_DEFAULT_ENV="
set "CONDA_SHLVL="
set "CONDA_PYTHON_EXE="
set "PYTHONHOME="
set "PYTHONPATH="
set "VIRTUAL_ENV="
set "PYTHONNOUSERSITE=1"
set "PIP_CACHE_DIR=%MMUAV_ROOT%\cache\pip"
set "CONDA_PKGS_DIRS=%MMUAV_ROOT%\cache\conda_pkgs"
set "PATH=%MMUAV_ENV%;%MMUAV_ENV%\Library\bin;%MMUAV_ENV%\Scripts;%MMUAV_ROOT%\tools\ffmpeg;%MMUAV_ROOT%\tools\git\cmd;%PATH%"
