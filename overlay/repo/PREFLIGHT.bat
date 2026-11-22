@echo off
REM MM-UAV preflight: run once on the target PC before real use.
REM   PREFLIGHT.bat          nvidia-smi, Python/conda, setup, self-test, one tiny tracking run
REM   PREFLIGHT.bat check    the same without installing and without the tracking run
REM Log and test run: ..\data\output\preflight\     Problems: ..\docs\RUN_STEPS.md
setlocal EnableExtensions
cd /d "%~dp0"
set "REPO=%CD%"
set "MODE=%~1"
for %%i in ("%REPO%\..\data\output\preflight") do set "PF=%%~fi"
if not exist "%PF%" mkdir "%PF%"
set "LOG=%PF%\preflight_log.txt"
set "TMPF=%PF%\step_output.txt"
set "R1=-" & set "R2=-" & set "R3=-" & set "R4=-" & set "R5=-"
set "FAILED="

>"%LOG%" echo MM-UAV preflight, mode: %MODE%
echo ============================================================
echo  MM-UAV PREFLIGHT %MODE%
echo  log: %LOG%
echo ============================================================

REM ---------------------------------------------------------------- 1
echo.
echo [1/5] nvidia-smi
>>"%LOG%" echo. & >>"%LOG%" echo [1/5] nvidia-smi
nvidia-smi >"%TMPF%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPF%" & type "%TMPF%" >>"%LOG%"
if "%RC%"=="0" (set "R1=PASS") else (set "R1=WARN no NVIDIA GPU/driver - CPU only, very slow")

REM ---------------------------------------------------------------- 2
echo.
echo [2/5] Python / conda
>>"%LOG%" echo. & >>"%LOG%" echo [2/5] Python / conda
set "FOUND="
REM The installer's private Miniconda (CONDA_EXE, set by INSTALL.bat and the launchers) comes first.
if defined CONDA_EXE if exist "%CONDA_EXE%" set "FOUND=conda: %CONDA_EXE%"
for %%c in ("%USERPROFILE%\miniconda3" "%USERPROFILE%\anaconda3" "%LOCALAPPDATA%\miniconda3" "%LOCALAPPDATA%\anaconda3" "%ProgramData%\miniconda3" "%ProgramData%\anaconda3" "C:\miniconda3" "C:\anaconda3") do if not defined FOUND if exist "%%~c\Scripts\conda.exe" set "FOUND=conda: %%~c"
if not defined FOUND for /f "usebackq delims=" %%p in (`py -3.10 -c "import sys;print(sys.executable)" 2^>nul`) do set "FOUND=python: %%p"
if not defined FOUND goto :nopy
echo   %FOUND%
>>"%LOG%" echo   %FOUND%
set "R2=PASS"
goto :s3
:nopy
echo   neither conda nor Python 3.10 found - install Miniconda (..\docs\RUN_STEPS.md step 3)
>>"%LOG%" echo   neither conda nor Python 3.10 found
set "R2=FAIL" & set "FAILED=1"

REM ---------------------------------------------------------------- 3
:s3
echo.
echo [3/5] setup %MODE%   (can take several minutes; the output appears when the step ends)
>>"%LOG%" echo. & >>"%LOG%" echo [3/5] setup %MODE%
set "SKIP_SELFTEST=1"
call "%REPO%\setup.bat" %MODE% >"%TMPF%" 2>&1
set "RC=%ERRORLEVEL%"
set "SKIP_SELFTEST="
type "%TMPF%" & type "%TMPF%" >>"%LOG%"
if "%RC%"=="0" (set "R3=PASS") else (set "R3=FAIL" & set "FAILED=1")

REM ---------------------------------------------------------------- 4
echo.
echo [4/5] self-test (imports, checkpoint loads, forward pass)
>>"%LOG%" echo. & >>"%LOG%" echo [4/5] self-test
set "PY="
if exist "%REPO%\python_exe.txt" set /p PY=<"%REPO%\python_exe.txt"
if not defined PY goto :nost
if not exist "%PY%" goto :nost
"%PY%" -X utf8 "%REPO%\scripts\selftest.py" --variant both >"%TMPF%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPF%" & type "%TMPF%" >>"%LOG%"
if "%RC%"=="0" (set "R4=PASS") else (set "R4=FAIL" & set "FAILED=1")
goto :s5
:nost
echo   no Python environment (python_exe.txt) - setup did not finish
set "R4=FAIL" & set "FAILED=1"

REM ---------------------------------------------------------------- 5
:s5
echo.
if /i "%MODE%"=="check" goto :skiprun
if not defined PY goto :skiprun
echo [5/5] tiny tracking run on a synthetic video (real detector)
>>"%LOG%" echo. & >>"%LOG%" echo [5/5] tiny tracking run
"%PY%" "%REPO%\scripts\make_test_video.py" "%PF%\preflight_test.mp4" --seconds 2 >"%TMPF%" 2>&1
type "%TMPF%" & type "%TMPF%" >>"%LOG%"
"%PY%" -X utf8 "%REPO%\scripts\run_video.py" --rgb "%PF%\preflight_test.mp4" --output-root "%PF%" >"%TMPF%" 2>&1
set "RC=%ERRORLEVEL%"
type "%TMPF%" & type "%TMPF%" >>"%LOG%"
if "%RC%"=="0" (set "R5=PASS") else (set "R5=FAIL" & set "FAILED=1")
goto :summary
:skiprun
echo [5/5] tiny tracking run: skipped (check mode)
set "R5=SKIPPED"

:summary
if exist "%TMPF%" del "%TMPF%"
echo.
echo ============================ SUMMARY ============================
echo  1 nvidia-smi        %R1%
echo  2 Python / conda    %R2%
echo  3 setup             %R3%
echo  4 self-test         %R4%
echo  5 tiny run          %R5%
>>"%LOG%" echo. & >>"%LOG%" echo SUMMARY: nvidia-smi %R1% / python %R2% / setup %R3% / selftest %R4% / run %R5%
if defined FAILED goto :fail
echo  PREFLIGHT: PASS
>>"%LOG%" echo PREFLIGHT: PASS
if "%~1"=="" pause
exit /b 0
:fail
echo  PREFLIGHT: FAIL - see ..\docs\RUN_STEPS.md and the log above
>>"%LOG%" echo PREFLIGHT: FAIL
if "%~1"=="" pause
exit /b 1
