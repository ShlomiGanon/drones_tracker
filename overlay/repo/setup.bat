@echo off
REM MM-UAV / MMA-SORT portable setup.
REM   setup.bat          detect GPU, create the Python environment, install, self-test
REM   setup.bat check    only check (installs nothing)
REM Problems: see ..\docs\README_RUN.md (Troubleshooting)
setlocal EnableExtensions
cd /d "%~dp0"
set "REPO=%CD%"
set "MODE=%~1"
set "ENV_NAME=mmuav"
set "FAILED="
set "WARNED="

echo ============================================================
if /i "%MODE%"=="check" (echo  MM-UAV setup - CHECK ONLY, nothing is installed) else (echo  MM-UAV setup)
echo ============================================================

REM ---------------------------------------------------------------- 1. GPU
echo.
echo [1/6] GPU (nvidia-smi)
where nvidia-smi >nul 2>&1
if errorlevel 1 goto :nogpu
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
goto :env
:nogpu
echo   nvidia-smi not found: the CPU build of PyTorch will be used (slow).

REM ---------------------------------------------------------------- 2. environment
:env
echo.
echo [2/6] Python environment
set "CONDA_ROOT="
if defined CONDA_EXE for %%i in ("%CONDA_EXE%\..\..") do set "CONDA_ROOT=%%~fi"
if defined CONDA_ROOT if not exist "%CONDA_ROOT%\Scripts\conda.exe" set "CONDA_ROOT="
for %%c in ("%USERPROFILE%\miniconda3" "%USERPROFILE%\anaconda3" "%LOCALAPPDATA%\miniconda3" "%LOCALAPPDATA%\anaconda3" "%ProgramData%\miniconda3" "%ProgramData%\anaconda3" "C:\miniconda3" "C:\anaconda3") do if not defined CONDA_ROOT if exist "%%~c\Scripts\conda.exe" set "CONDA_ROOT=%%~c"
if not defined CONDA_ROOT goto :venv

echo   conda found: %CONDA_ROOT%
set "PY=%CONDA_ROOT%\envs\%ENV_NAME%\python.exe"
set "BASEPY=%CONDA_ROOT%\python.exe"
if exist "%PY%" goto :envok
if /i "%MODE%"=="check" goto :noenv
echo   creating conda env "%ENV_NAME%" (Python 3.10, conda-forge channel)
"%CONDA_ROOT%\Scripts\conda.exe" create -y -n %ENV_NAME% --override-channels -c conda-forge python=3.10
if not exist "%PY%" goto :fail_env
goto :envok

:venv
echo   conda not found: using a venv in repo\.venv
set "PY=%REPO%\.venv\Scripts\python.exe"
set "BASEPY="
for %%v in (3.10 3.11 3.12) do if not defined BASEPY for /f "usebackq delims=" %%p in (`py -%%v -c "import sys;print(sys.executable)" 2^>nul`) do set "BASEPY=%%p"
if exist "%PY%" goto :envok
if /i "%MODE%"=="check" goto :noenv
if not defined BASEPY goto :fail_nopython
echo   creating venv with %BASEPY%
"%BASEPY%" -m venv "%REPO%\.venv"
if not exist "%PY%" goto :fail_env

:envok
if not defined BASEPY set "BASEPY=%PY%"
if not exist "%BASEPY%" set "BASEPY=%PY%"
echo   environment python: %PY%
"%PY%" --version

REM ---------------------------------------------------------------- 3. torch build
echo.
echo [3/6] PyTorch build
set "TV=cpu"
for /f "usebackq delims=" %%v in (`""%BASEPY%" "%REPO%\scripts\detect_gpu.py" --variant"`) do set "TV=%%v"
"%BASEPY%" "%REPO%\scripts\detect_gpu.py"
set "TI=none"
for /f "usebackq delims=" %%t in (`""%PY%" "%REPO%\scripts\detect_gpu.py" --installed 2>nul"`) do set "TI=%%t"
echo   installed torch build: %TI%   recommended: %TV%

REM ---------------------------------------------------------------- 4. install
echo.
echo [4/6] Packages
if /i "%MODE%"=="check" goto :checkonly
if /i "%TI%"=="%TV%" goto :core
if /i "%TI%"=="none" goto :torch
echo   replacing torch build %TI% with %TV%
"%PY%" -m pip uninstall -y torch torchvision
:torch
if /i "%TV%"=="cu128" goto :torch128
"%PY%" -m pip install --disable-pip-version-check -r "%REPO%\requirements-portable.txt" --index-url https://download.pytorch.org/whl/%TV% --extra-index-url https://pypi.org/simple
if errorlevel 1 goto :fail_pip
goto :core
:torch128
"%PY%" -m pip install --disable-pip-version-check torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128 --extra-index-url https://pypi.org/simple
if errorlevel 1 goto :fail_pip
:core
"%PY%" -m pip install --disable-pip-version-check -r "%REPO%\requirements-core.txt"
if errorlevel 1 goto :fail_pip
goto :pyexe

:checkonly
"%PY%" -c "import torch, torchvision, cv2, numpy, scipy, lap, loguru, thop, pycocotools; print('  packages import: OK  torch', torch.__version__, ' cuda available:', torch.cuda.is_available())"
if errorlevel 1 goto :fail_check_pkgs
if /i not "%TI%"=="%TV%" set "WARNED=1"
if /i not "%TI%"=="%TV%" echo   WARNING: installed torch build (%TI%) differs from the recommended one (%TV%); run setup.bat to switch.

REM ---------------------------------------------------------------- 5. python_exe.txt
:pyexe
>"%REPO%\python_exe.txt" echo %PY%
echo   wrote python_exe.txt

REM ---------------------------------------------------------------- 6. dialogs, ffmpeg, self-test
echo.
echo [5/6] Dialogs and ffmpeg
"%PY%" -c "import tkinter; r=tkinter.Tk(); r.destroy(); print('  tkinter: OK')"
if errorlevel 1 echo   tkinter: NOT available - the PowerShell dialogs will be used
"%PY%" "%REPO%\scripts\pickers.py"
"%PY%" "%REPO%\scripts\mediatools.py"
if errorlevel 1 goto :noffmpeg
goto :selftest
:noffmpeg
echo   ffmpeg: NOT FOUND - install it (see ..\docs\RUN_STEPS.md step 3) and open a new console
set "FAILED=1"

:selftest
echo.
echo [6/6] Self-test (both checkpoints)
if defined SKIP_SELFTEST goto :done
"%PY%" -X utf8 "%REPO%\scripts\selftest.py" --variant both
if errorlevel 1 set "FAILED=1"

:done
echo.
if defined FAILED goto :fail_end
if defined WARNED (echo SETUP CHECK: PASS with warnings) else (echo SETUP: PASS)
exit /b 0

:noenv
echo   ERROR: the Python environment does not exist yet. Run setup.bat (without "check").
goto :fail_end
:fail_nopython
echo   ERROR: neither conda nor Python 3.10-3.12 (py launcher) was found. Install Miniconda (docs\RUN_STEPS.md step 3).
goto :fail_end
:fail_env
echo   ERROR: could not create the Python environment.
goto :fail_end
:fail_pip
echo   ERROR: package installation failed (internet access? disk space?).
goto :fail_end
:fail_check_pkgs
echo   ERROR: required packages are missing. Run setup.bat (without "check").
goto :fail_end
:fail_end
echo.
echo SETUP: FAIL - see ..\docs\README_RUN.md (Troubleshooting)
exit /b 1
