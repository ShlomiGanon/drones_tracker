<# :
@echo off
rem ======================================================================
rem  START.bat - the only file you need. Just double-click it.
rem
rem  A window with big buttons opens. The first time, click
rem  "Install Dependencies" there (about 15-30 minutes). You never need to
rem  type anything in this black window - it only shows what is happening.
rem
rem  How this file works: the few lines here start Windows PowerShell
rem  (built into Windows), which then runs the rest of this same file.
rem ======================================================================
setlocal
title Drone Tracker
set "DT_ROOT=%~dp0"
set "DT_SELF=%~f0"
rem A PowerShell 7 setting can confuse Windows PowerShell 5.1, so clear it.
set "PSModulePath="
set "PSEXE=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%PSEXE%" (
  echo Windows PowerShell was not found on this PC. It is part of Windows 10 and 11.
  pause
  exit /b 1
)
"%PSEXE%" -NoProfile -ExecutionPolicy Bypass -STA -Command "Invoke-Expression ([IO.File]::ReadAllText($env:DT_SELF))"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo Something went wrong. The details are shown above and in the "logs" folder.
  pause
)
exit /b %RC%
#>

# ==========================================================================
#  Everything below is PowerShell. Plain-English summary:
#    1. Check that the project folder is in a usable place.
#    2. Show the main window with buttons. It works on a PC without Python.
#    3. "Install Dependencies" shows a checklist and installs what you choose.
#       Nothing is installed without that choice.
#    4. Every other button first checks that the parts it needs are there.
# ==========================================================================

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

# ---------------------------------------------------------------- folders
$Root      = $env:DT_ROOT.TrimEnd('\')
$Repo      = Join-Path $Root 'repo'
$Venv      = Join-Path $Root '.venv'
$Py        = Join-Path $Venv 'Scripts\python.exe'
$Tools     = Join-Path $Root 'tools'
$Downloads = Join-Path $Tools 'downloads'
$FfmpegDir = Join-Path $Tools 'ffmpeg'
$Weights   = Join-Path $Repo 'weights'
$EvalDir   = Join-Path $Repo 'evaluation'
$InputDir  = Join-Path $Root 'data\input'
$OutputDir = Join-Path $Root 'data\output'
$LogDir    = Join-Path $Root 'logs'
$TokenFile = Join-Path $Root 'github_token.dat'
$ToolkitOk = Join-Path $EvalDir 'toolkit_ok.txt'
$Readme    = Join-Path $Root 'README.md'
$AppTitle  = 'Drone Tracker'

# Always use the curl and tar programs that come with Windows. Other copies on the PATH
# (for example the ones that come with Git) can read Windows folder names the wrong way.
$Curl = Join-Path $env:SystemRoot 'System32\curl.exe'
$Tar  = Join-Path $env:SystemRoot 'System32\tar.exe'
if (-not (Test-Path -LiteralPath $Curl)) { $Curl = 'curl.exe' }
if (-not (Test-Path -LiteralPath $Tar)) { $Tar = 'tar.exe' }

# ---------------------------------------------------------------- log file
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogFile = Join-Path $LogDir ('start_{0}.txt' -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
try { Start-Transcript -Path $LogFile -Append | Out-Null } catch { }

function Say([string]$text, [string]$color = 'Gray') { Write-Host $text -ForegroundColor $color }
function Say-Step([string]$text) { Write-Host ''; Write-Host ('=== ' + $text + ' ===') -ForegroundColor Cyan }
function Say-Good([string]$text) { Write-Host ('  OK: ' + $text) -ForegroundColor Green }
function Say-Warn([string]$text) { Write-Host ('  NOTE: ' + $text) -ForegroundColor Yellow }

# A friendly error that is shown in a window (not a crash).
function Stop-Friendly([string]$text) { throw (New-Object System.Exception ('FRIENDLY:' + $text)) }

# ---------------------------------------------------------------- settings (setup\config.txt)
$Config = @{}
foreach ($line in Get-Content -LiteralPath (Join-Path $Root 'setup\config.txt')) {
    $l = $line.Trim()
    if ($l -and -not $l.StartsWith('#') -and $l -match '^([^=]+?)\s*=\s*(.*)$') { $Config[$Matches[1]] = $Matches[2].Trim() }
}

# ==========================================================================
#  Windows dialog helpers (all windows stay on top of other windows)
# ==========================================================================
function New-TopOwner {
    $o = New-Object System.Windows.Forms.Form
    $o.TopMost = $true
    return $o
}

function Show-Message([string]$text, [string]$icon = 'Information', [string]$buttons = 'OK', [string]$default = 'Button1') {
    $owner = New-TopOwner
    try {
        return [string][System.Windows.Forms.MessageBox]::Show($owner, $text, $AppTitle,
            [System.Windows.Forms.MessageBoxButtons]::$buttons,
            [System.Windows.Forms.MessageBoxIcon]::$icon,
            [System.Windows.Forms.MessageBoxDefaultButton]::$default)
    } finally { $owner.Dispose() }
}
function Show-Info([string]$text)  { [void](Show-Message $text 'Information') }
function Show-Error([string]$text) { [void](Show-Message $text 'Error') }

# Yes/No question. Returns $true for Yes. Closing the window counts as No.
function Ask-YesNo([string]$text, [bool]$defaultNo = $false) {
    $d = 'Button1'; if ($defaultNo) { $d = 'Button2' }
    $r = Show-Message $text 'Question' 'YesNo' $d
    Say ('  Question: ' + ($text -split "`n")[0] + ' -> ' + $r)
    return ($r -eq 'Yes')
}

# OK/Cancel question. Returns $true for OK.
function Ask-OkCancel([string]$text, [string]$icon = 'Information') {
    return ((Show-Message $text $icon 'OKCancel') -eq 'OK')
}

# Retry/Cancel question. Returns $true for Retry.
function Ask-Retry([string]$text) {
    return ((Show-Message $text 'Warning' 'RetryCancel') -eq 'Retry')
}

# A small window with a text box. Returns the text, or $null if the user clicks Cancel or closes it.
# $links: list of @('label text', 'what to open') shown as clickable links.
function Show-InputDialog([string]$title, [string]$text, [string]$default = '', [bool]$masked = $false, $links = @()) {
    $f = New-Object System.Windows.Forms.Form
    $f.Text = $title
    $f.StartPosition = 'CenterScreen'
    $f.TopMost = $true
    $f.FormBorderStyle = 'FixedDialog'
    $f.MaximizeBox = $false
    $f.MinimizeBox = $false
    $f.Font = New-Object System.Drawing.Font('Segoe UI', 10)
    $f.BackColor = [System.Drawing.Color]::White
    $f.ClientSize = New-Object System.Drawing.Size(520, 10)

    $lbl = New-Object System.Windows.Forms.Label
    $lbl.Text = $text
    $lbl.Location = New-Object System.Drawing.Point(20, 18)
    $lbl.MaximumSize = New-Object System.Drawing.Size(480, 0)
    $lbl.AutoSize = $true
    $f.Controls.Add($lbl)
    $y = 18 + $lbl.GetPreferredSize((New-Object System.Drawing.Size(480, 0))).Height + 12

    foreach ($ln in $links) {
        $ll = New-Object System.Windows.Forms.LinkLabel
        $ll.Text = $ln[0]
        $ll.Tag = $ln[1]
        $ll.AutoSize = $true
        $ll.Location = New-Object System.Drawing.Point(20, $y)
        $ll.Add_LinkClicked({
            $target = [string]$this.Tag
            try {
                if ($target -like '*.md') { Start-Process -FilePath 'notepad.exe' -ArgumentList ('"' + $target + '"') }
                else { Start-Process -FilePath $target }
            } catch { }
        })
        $f.Controls.Add($ll)
        $y += 28
    }

    $tb = New-Object System.Windows.Forms.TextBox
    $tb.Location = New-Object System.Drawing.Point(20, ($y + 6))
    $tb.Width = 480
    $tb.Text = $default
    $tb.UseSystemPasswordChar = $masked
    $f.Controls.Add($tb)
    $y += 44

    if ($masked) {
        $cb = New-Object System.Windows.Forms.CheckBox
        $cb.Text = 'Show what I pasted'
        $cb.AutoSize = $true
        $cb.Location = New-Object System.Drawing.Point(20, $y)
        $cb.Tag = $tb
        $cb.Add_CheckedChanged({ $this.Tag.UseSystemPasswordChar = -not $this.Checked })
        $f.Controls.Add($cb)
        $y += 32
    }

    $ok = New-Object System.Windows.Forms.Button
    $ok.Text = 'OK'
    $ok.Size = New-Object System.Drawing.Size(110, 34)
    $ok.Location = New-Object System.Drawing.Point(274, ($y + 8))
    $ok.DialogResult = [System.Windows.Forms.DialogResult]::OK
    $cancel = New-Object System.Windows.Forms.Button
    $cancel.Text = 'Cancel'
    $cancel.Size = New-Object System.Drawing.Size(110, 34)
    $cancel.Location = New-Object System.Drawing.Point(390, ($y + 8))
    $cancel.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
    $f.Controls.Add($ok)
    $f.Controls.Add($cancel)
    $f.AcceptButton = $ok
    $f.CancelButton = $cancel
    $f.ClientSize = New-Object System.Drawing.Size(520, ($y + 60))
    $f.Add_Shown({ $this.Activate() })

    $result = $f.ShowDialog()
    $value = $tb.Text
    $f.Dispose()
    if ($result -ne [System.Windows.Forms.DialogResult]::OK) { return $null }
    return $value.Trim()
}

# Standard Windows "Open file" window. Returns the chosen path, or $null on Cancel.
function Pick-File([string]$title, [string]$filter, [string]$startDir) {
    $owner = New-TopOwner
    $d = New-Object System.Windows.Forms.OpenFileDialog
    $d.Title = $title
    $d.Filter = $filter
    $d.Multiselect = $false
    if ($startDir -and (Test-Path -LiteralPath $startDir)) { $d.InitialDirectory = $startDir }
    try {
        if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { return $d.FileName }
        return $null
    } finally { $d.Dispose(); $owner.Dispose() }
}

# Standard Windows "Choose folder" window. Returns the folder, or $null on Cancel.
function Pick-Folder([string]$title, [string]$startDir) {
    $owner = New-TopOwner
    $d = New-Object System.Windows.Forms.FolderBrowserDialog
    $d.Description = $title
    $d.ShowNewFolderButton = $false
    if ($startDir -and (Test-Path -LiteralPath $startDir)) { $d.SelectedPath = $startDir }
    try {
        if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { return $d.SelectedPath }
        return $null
    } finally { $d.Dispose(); $owner.Dispose() }
}

$VideoFilter = 'Video files (*.mp4;*.avi;*.mov;*.mkv)|*.mp4;*.avi;*.mov;*.mkv|All files (*.*)|*.*'

# ==========================================================================
#  Helpers for running programs
# ==========================================================================

# Put quotes around an argument when it has spaces (Start-Process needs one string).
function Join-Args([string[]]$list) {
    $parts = foreach ($a in $list) {
        if ($a -eq '' -or $a -match '[\s"]') { '"' + ($a -replace '(\\*)"', '$1$1\"' -replace '(\\+)$', '$1$1') + '"' } else { $a }
    }
    return ($parts -join ' ')
}

# Run a program in this window so its live progress (like download bars) is visible.
# Returns the exit code (0 = success).
function Invoke-Live([string]$exe, [string[]]$arguments) {
    Say ('  > ' + (Split-Path $exe -Leaf) + ' ' + ($arguments -join ' ')) 'DarkGray'
    $p = Start-Process -FilePath $exe -ArgumentList (Join-Args $arguments) -NoNewWindow -PassThru -WorkingDirectory $Root
    $null = $p.Handle   # needed so the exit code can be read later
    $p.WaitForExit()
    return $p.ExitCode
}

# Run a program and copy every line it prints into the log file too.
# Returns the exit code; the printed lines are kept in $script:LastLines.
function Invoke-Logged([string]$exe, [string[]]$arguments) {
    Say ('  > ' + (Split-Path $exe -Leaf) + ' ' + ($arguments -join ' ')) 'DarkGray'
    $script:LastLines = New-Object System.Collections.Generic.List[string]
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $exe @arguments 2>&1 | ForEach-Object {
            $s = "$_"
            $script:LastLines.Add($s)
            Write-Host ('    ' + $s)
        }
        $rc = $LASTEXITCODE
    } finally { $ErrorActionPreference = $old }
    if ($null -eq $rc) { $rc = 0 }
    return $rc
}

# Run a program quietly and return the last line it prints (its error messages are ignored).
# Returns $null if the program is missing or fails. (Windows PowerShell 5.1 would stop the whole
# script on any error message from a program, so this switches that off just for this call.)
function Get-ProgramOutput([string]$exe, [string[]]$arguments) {
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        # Catch the program's error messages and throw them away, so they are not shown in red.
        $out = & $exe @arguments 2>&1 | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] }
        if ($LASTEXITCODE -ne 0) { return $null }
        $last = @($out | Where-Object { "$_".Trim() }) | Select-Object -Last 1
        if ($null -eq $last) { return $null }
        return ([string]$last).Trim()
    } catch { return $null }
    finally { $ErrorActionPreference = $old }
}

# Download a public file with a progress bar, then check its SHA256 fingerprint.
function Get-VerifiedDownload([string[]]$urls, [string]$file, [string]$sha256, [string]$what) {
    New-Item -ItemType Directory -Force -Path (Split-Path $file -Parent) | Out-Null
    if ((Test-Path -LiteralPath $file) -and (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -eq $sha256) {
        Say-Good "$what was already downloaded"
        return
    }
    foreach ($u in $urls) {
        if (-not $u) { continue }
        Say "  Downloading $what ..."
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file -Force }
        $rc = Invoke-Live $Curl @('-L', '--fail', '--retry', '3', '--retry-delay', '5', '--progress-bar', '-o', $file, $u)
        if ($rc -ne 0 -or -not (Test-Path -LiteralPath $file)) { Say-Warn "download failed from $u"; continue }
        $h = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash
        if ($h -eq $sha256) { Say-Good "$what downloaded and checked"; return }
        Say-Warn "the downloaded file did not pass the safety check (wrong fingerprint) - trying again"
        Remove-Item -LiteralPath $file -Force
    }
    Stop-Friendly "Could not download $what. Please check your internet connection."
}

# Git-style SHA-1 of a file (used to check the authors' code files).
$Sha1 = [System.Security.Cryptography.SHA1]::Create()
function Get-BlobSha1([string]$path) {
    $bytes = [System.IO.File]::ReadAllBytes($path)
    $hdr = [System.Text.Encoding]::ASCII.GetBytes("blob $($bytes.Length)`0")
    [void]$Sha1.TransformBlock($hdr, 0, $hdr.Length, $null, 0)
    [void]$Sha1.TransformFinalBlock($bytes, 0, $bytes.Length)
    $h = ([System.BitConverter]::ToString($Sha1.Hash) -replace '-', '').ToLower()
    $Sha1.Initialize()
    return $h
}

# Clean environment for Python, ffmpeg on the PATH.
function Set-RunEnvironment {
    foreach ($v in 'PYTHONHOME', 'PYTHONPATH', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CONDA_DEFAULT_ENV', 'CONDA_SHLVL', 'PIP_REQUIRE_VIRTUALENV', 'PIP_INDEX_URL', 'PIP_EXTRA_INDEX_URL', 'PIP_CONFIG_FILE') {
        Remove-Item -Path "Env:$v" -ErrorAction SilentlyContinue
    }
    $env:PYTHONNOUSERSITE = '1'
    $env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
    $env:PYTHONIOENCODING = 'utf-8'
    $env:PATH = "$Venv\Scripts;$FfmpegDir;$env:PATH"
}

# ==========================================================================
#  Step 0: is the project folder in a usable place?
# ==========================================================================
function Test-ProjectFolder {
    if (-not [Environment]::Is64BitOperatingSystem) {
        Show-Error "This project needs 64-bit Windows 10 or 11.`n`nThis PC runs 32-bit Windows, so it cannot be used."
        exit 1
    }
    if ($Root -match '\.zip\\' -or $Root -match '\\Temp\d*_[^\\]*\.zip') {
        Show-Error "It looks like START.bat was opened from inside a ZIP file.`n`nPlease right-click the ZIP file, choose 'Extract All...', and then run START.bat from the extracted folder."
        exit 1
    }
    $problem = $null
    if ($Root -match ' ') { $problem = 'it contains a space' }
    elseif ($Root -match '[^\x21-\x7E]') { $problem = 'it contains a special or non-English letter' }
    elseif ($Root -match '(?i)rgb') { $problem = "it contains the letters 'rgb'" }
    if ($problem) {
        Show-Error ("This project cannot run from its current folder, because $problem`n`n    $Root`n`n" +
            "The tracking code (written by the paper's authors) only works from simple folder names.`n`n" +
            "What to do: move the whole project folder to a simple place, for example`n`n    C:\drone-tracker`n`n" +
            "and then double-click START.bat again.")
        exit 1
    }
}

# ==========================================================================
#  Setup steps
# ==========================================================================

# ---- Python 3.10
function Find-Python310 {
    $candidates = New-Object System.Collections.Generic.List[string]
    $candidates.Add((Join-Path $env:LOCALAPPDATA 'Programs\Python\Python310\python.exe'))
    $candidates.Add((Join-Path $env:ProgramFiles 'Python310\python.exe'))
    $p = Get-ProgramOutput 'py' @('-3.10', '-c', 'import sys; print(sys.executable)')
    if ($p) { $candidates.Insert(0, $p) }
    foreach ($c in $candidates) {
        if ($c -and (Test-Path -LiteralPath $c)) {
            if ((Get-PythonVersion $c) -eq '3.10') { return $c }
        }
    }
    return $null
}

# Returns for example '3.10' (no double quotes in the code: Windows PowerShell 5.1 would drop them).
function Get-PythonVersion([string]$exe) {
    return (Get-ProgramOutput $exe @('-c', "import sys; print('%d.%d' % sys.version_info[:2])"))
}

function Install-Python {
    Say-Step 'Python 3.10'
    if ((Test-Path -LiteralPath $Py) -and ((Get-PythonVersion $Py) -eq '3.10')) {
        Say-Good 'the project already has its own Python environment (.venv)'
        return
    }
    $base = Find-Python310
    if (-not $base) {
        $exe = Join-Path $Downloads 'python-3.10.11-amd64.exe'
        Get-VerifiedDownload @($Config['python_url']) $exe $Config['python_sha256'].ToUpper() 'the Python 3.10 installer'
        Say '  Installing Python 3.10 (this takes 1-3 minutes, no windows will open) ...'
        $p = Start-Process -FilePath $exe -ArgumentList '/quiet InstallAllUsers=0 PrependPath=0 Include_test=0 Include_doc=0 Include_launcher=0 Shortcuts=0 AssociateFiles=0' -Wait -PassThru
        $base = Find-Python310
        if (-not $base) { Stop-Friendly "The Python installer did not finish (code $($p.ExitCode)). You can also install Python 3.10 from python.org yourself." }
        Remove-Item -LiteralPath $exe -Force -ErrorAction SilentlyContinue
    }
    Say-Good "found Python 3.10: $base"
    if (Test-Path -LiteralPath $Venv) {
        Say '  The old Python environment is broken - making a new one.'
        Remove-Item -LiteralPath $Venv -Recurse -Force
    }
    Say '  Creating the project''s own Python environment in .venv ...'
    $rc = Invoke-Logged $base @('-m', 'venv', $Venv)
    if ($rc -ne 0 -or -not (Test-Path -LiteralPath $Py)) { Stop-Friendly 'Could not create the Python environment (.venv). See the log for details.' }
    Say-Good 'Python environment created'
}

# ---- Microsoft Visual C++ runtime (PyTorch cannot start without it)
function Test-VcRuntime {
    foreach ($d in 'vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll') {
        if (-not (Test-Path -LiteralPath (Join-Path $env:SystemRoot "System32\$d"))) { return $false }
    }
    return $true
}

function Install-VcRuntime {
    Say-Step 'Microsoft Visual C++ runtime'
    if (Test-VcRuntime) { Say-Good 'it is already installed on this PC'; return }
    $exe = Join-Path $Downloads 'vc_redist.x64.exe'
    New-Item -ItemType Directory -Force -Path $Downloads | Out-Null
    $rc = Invoke-Live $Curl @('-L', '--fail', '--retry', '3', '--retry-delay', '5', '--progress-bar', '-o', $exe, $Config['vcredist_url'])
    if ($rc -ne 0 -or -not (Test-Path -LiteralPath $exe)) { Stop-Friendly 'Could not download it from Microsoft. Please check your internet connection.' }
    # Microsoft updates this file, so its digital signature is checked instead of a fixed fingerprint.
    $sig = Get-AuthenticodeSignature -LiteralPath $exe
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') {
        Remove-Item -LiteralPath $exe -Force
        Stop-Friendly 'The downloaded installer is not signed by Microsoft, so it was deleted.'
    }
    Say '  Installing it (about one minute) ...'
    $code = -1
    try { $code = (Start-Process -FilePath $exe -ArgumentList '/install /passive /norestart' -Verb RunAs -Wait -PassThru).ExitCode }
    catch { Say-Warn 'Windows did not start the installer (permission was not given)' }
    if (-not (Test-VcRuntime)) {
        Stop-Friendly "It was not installed (code $code). Windows asks for permission: answer Yes, or ask the person who manages this PC."
    }
    Remove-Item -LiteralPath $exe -Force -ErrorAction SilentlyContinue
    Say-Good 'Visual C++ runtime installed'
    if ($code -eq 3010) { Say-Warn 'Windows wants a restart. If the test run fails, restart the PC.' }
}

# ---- PyTorch + other packages
function Install-Packages {
    Say-Step 'AI libraries and other Python packages'
    [void](Invoke-Logged $Py @((Join-Path $Repo 'scripts\detect_gpu.py')))
    $build = Get-ProgramOutput $Py @((Join-Path $Repo 'scripts\detect_gpu.py'), '--variant')
    if ($build -notin 'cpu', 'cu118', 'cu121', 'cu124', 'cu128') { $build = 'cpu' }
    $installed = Get-ProgramOutput $Py @((Join-Path $Repo 'scripts\detect_gpu.py'), '--installed')
    if (-not $installed) { $installed = 'none' }
    if ($build -eq 'cpu') { Say-Warn 'no NVIDIA graphics card found - the tracker will work, but slowly' }

    $importsOk = ($null -ne (Get-ProgramOutput $Py @('-c', 'import torch, torchvision, cv2, numpy, scipy, lap, loguru, thop, pycocotools, matplotlib, tabulate, tqdm, PIL; print(1)')))
    if ($importsOk -and $installed -eq $build -and (Test-Requirements 'requirements.txt')) {
        Say-Good "all packages are installed (PyTorch build: $build)"
        return
    }

    if ($installed -ne 'none' -and $installed -ne $build) {
        Say "  Replacing the PyTorch build '$installed' with '$build' ..."
        [void](Invoke-Live $Py @('-m', 'pip', 'uninstall', '-y', 'torch', 'torchvision'))
    }
    $torch = $Config['torch_default']; if ($build -eq 'cu128') { $torch = $Config['torch_cu128'] }
    $size = '2.5 GB'; if ($build -eq 'cpu') { $size = '0.3 GB' } elseif ($build -eq 'cu128') { $size = '3.3 GB' }
    Say "  Downloading and installing PyTorch ($build, about $size) and the other packages."
    Say '  This is the longest step. You can watch the progress below.' 'Yellow'
    $pipArgs = @('-m', 'pip', 'install', '--no-input') + ($torch -split '\s+') +
        @('-r', (Join-Path $Root 'requirements.txt'), '--index-url', ($Config['torch_index'] + '/' + $build), '--extra-index-url', 'https://pypi.org/simple')
    $rc = Invoke-Live $Py $pipArgs
    if ($rc -ne 0) {
        Say-Warn 'the first try failed - trying once more'
        $rc = Invoke-Live $Py $pipArgs
    }
    if ($rc -ne 0) { Stop-Friendly 'Installing the packages failed. This is usually a short internet problem or a full disk.' }
    $rc = Invoke-Logged $Py @('-c', "import torch; print('PyTorch', torch.__version__, '- graphics card (CUDA) available:', torch.cuda.is_available())")
    if ($rc -ne 0) { Stop-Friendly 'PyTorch was installed but does not start. The Microsoft Visual C++ runtime may be missing.' }
    Say-Good 'packages installed'
}

# Are all packages of this list installed in .venv, in the right versions? (fast: nothing is loaded)
function Test-Requirements([string]$file) {
    return ($null -ne (Get-ProgramOutput $Py @((Join-Path $Root 'setup\check_packages.py'), (Join-Path $Root $file))))
}

# ---- filterpy: only the OC-SORT tracker of the comparison uses it
function Install-Filterpy {
    Say-Step 'filterpy (for the comparison of the trackers)'
    $rc = Invoke-Live $Py @('-m', 'pip', 'install', '--no-input', '-r', (Join-Path $Root 'requirements-experiments.txt'))
    if ($rc -ne 0) { Stop-Friendly 'Installing filterpy failed. Please check your internet connection.' }
    Say-Good 'filterpy installed'
}

# ---- ffmpeg
function Test-Ffmpeg {
    foreach ($e in 'ffmpeg.exe', 'ffprobe.exe') {
        if (-not (Test-Path -LiteralPath (Join-Path $FfmpegDir $e)) -and -not (Get-Command $e -ErrorAction SilentlyContinue)) { return $false }
    }
    return $true
}

function Install-Ffmpeg {
    Say-Step 'ffmpeg (video tool)'
    if (Test-Ffmpeg) { Say-Good 'ffmpeg is already installed'; return }
    $zip = Join-Path $Downloads 'ffmpeg.zip'
    Get-VerifiedDownload @($Config['ffmpeg_url'], $Config['ffmpeg_fallback']) $zip $Config['ffmpeg_sha256'].ToUpper() 'ffmpeg (about 115 MB)'
    $tmp = Join-Path $Downloads 'ffmpeg_unpacked'
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $tmp, $FfmpegDir | Out-Null
    Say '  Unpacking ffmpeg ...'
    $rc = Invoke-Logged $Tar @('-xf', $zip, '-C', $tmp)
    if ($rc -ne 0) { Stop-Friendly 'Could not unpack ffmpeg. See the log for details.' }
    foreach ($e in 'ffmpeg.exe', 'ffprobe.exe') {
        $src = Get-ChildItem -LiteralPath $tmp -Recurse -Filter $e | Select-Object -First 1
        if (-not $src) { Stop-Friendly "$e was not found inside the ffmpeg download." }
        Copy-Item -LiteralPath $src.FullName -Destination $FfmpegDir -Force
    }
    Remove-Item -LiteralPath $tmp -Recurse -Force
    Remove-Item -LiteralPath $zip -Force
    Say-Good 'ffmpeg installed in tools\ffmpeg'
}

# ---- Model files (weights) from the GitHub Release
function Get-WeightList {
    $list = @()
    foreach ($line in Get-Content -LiteralPath (Join-Path $Repo 'checksums.txt')) {
        $l = $line.Trim()
        if (-not $l -or $l.StartsWith('#')) { continue }
        $p = $l -split '\s+', 3
        $rel = $p[2]
        $list += [pscustomobject]@{
            Sha256 = $p[0].ToUpper()
            Size   = [int64]$p[1]
            Rel    = $rel
            Path   = Join-Path $Repo ($rel -replace '/', '\')
            Asset  = (($rel -replace '^weights/', '') -replace '/', '__')
        }
    }
    return $list
}

function Test-WeightFile($w) {
    if (-not (Test-Path -LiteralPath $w.Path)) { return $false }
    if ((Get-Item -LiteralPath $w.Path).Length -ne $w.Size) { return $false }
    return ((Get-FileHash -LiteralPath $w.Path -Algorithm SHA256).Hash -eq $w.Sha256)
}

function Read-SavedToken {
    if (-not (Test-Path -LiteralPath $TokenFile)) { return $null }
    try {
        $sec = (Get-Content -LiteralPath $TokenFile -Raw).Trim() | ConvertTo-SecureString
        $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
        try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
    } catch { return $null }
}

function Save-Token([string]$token) {
    # Encrypted with Windows' built-in protection: only your Windows user on this PC can read it.
    ConvertTo-SecureString $token -AsPlainText -Force | ConvertFrom-SecureString | Set-Content -LiteralPath $TokenFile -Encoding ASCII
}

function Invoke-GitHub([string]$path, [string]$token) {
    $h = @{ 'Accept' = 'application/vnd.github+json'; 'X-GitHub-Api-Version' = '2022-11-28'; 'User-Agent' = 'drone-tracker-setup' }
    if ($token) { $h['Authorization'] = "Bearer $token" }
    try {
        $r = Invoke-WebRequest -Uri ('https://api.github.com' + $path) -Headers $h -UseBasicParsing
        return @{ Status = [int]$r.StatusCode; Body = ($r.Content | ConvertFrom-Json) }
    } catch {
        $resp = $_.Exception.Response
        if ($resp) { return @{ Status = [int]$resp.StatusCode; Body = $null } }
        return @{ Status = 0; Body = $null }
    }
}

# Checks a token. Returns @{ Ok = $true; Release = ... } or @{ Ok = $false; Why = 'plain English' }.
function Test-Token([string]$token) {
    $o = $Config['github_owner']; $r = $Config['github_repo']; $t = $Config['weights_release_tag']
    $repoAns = Invoke-GitHub "/repos/$o/$r" $token
    switch ($repoAns.Status) {
        200 { }
        0   { return @{ Ok = $false; Kind = 'net'; Why = "Could not reach GitHub.`n`nPlease check your internet connection." } }
        401 { return @{ Ok = $false; Kind = 'token'; Why = "GitHub did not accept this token.`n`nIt may be mistyped, cut off when copying, or expired.`nPlease make a new token (see 'Getting your GitHub token' in README.md) and paste it again." } }
        403 { return @{ Ok = $false; Kind = 'token'; Why = "GitHub refused the request.`n`nIf the project belongs to an organization, an owner may still need to approve your token.`nIt can also mean too many tries in a short time - wait a few minutes and try again." } }
        404 { return @{ Ok = $false; Kind = 'token'; Why = "This token cannot see the project '$o/$r'.`n`nPlease check that:`n  - under 'Repository access' you chose 'Public repositories'`n  - the token has not expired" } }
        default { return @{ Ok = $false; Kind = 'net'; Why = "GitHub answered with an unexpected error (code $($repoAns.Status)). Please try again in a few minutes." } }
    }
    $relAns = Invoke-GitHub "/repos/$o/$r/releases/tags/$t" $token
    if ($relAns.Status -eq 200) { return @{ Ok = $true; Release = $relAns.Body } }
    if ($relAns.Status -eq 404) { return @{ Ok = $false; Kind = 'release'; Why = "Your token works, but the project has no release called '$t' with the model files.`n`nPlease tell the project owner (see 'For the project owner' in README.md)." } }
    return @{ Ok = $false; Kind = 'net'; Why = "Could not read the release from GitHub (code $($relAns.Status)). Please try again in a few minutes." }
}

function Get-GhCliToken {
    $gh = Get-Command gh.exe -ErrorAction SilentlyContinue
    if (-not $gh) { return $null }
    return (Get-ProgramOutput $gh.Source @('auth', 'token', '--hostname', 'github.com'))
}

# Finds a working token. Returns @{ Token; Release } or $null if the user gives up.
function Get-WorkingToken {
    $sources = @(
        @('the token saved on this PC', (Read-SavedToken)),
        @('the GITHUB_TOKEN setting', $env:GITHUB_TOKEN),
        @('the GH_TOKEN setting', $env:GH_TOKEN),
        @('the GitHub CLI (gh)', (Get-GhCliToken))
    )
    foreach ($s in $sources) {
        if (-not $s[1]) { continue }
        Say "  Trying $($s[0]) ..."
        $check = Test-Token $s[1]
        if ($check.Ok) { Say-Good "GitHub access works ($($s[0]))"; return @{ Token = $s[1]; Release = $check.Release } }
        Say-Warn ("it did not work: " + ($check.Why -split "`n")[0])
        if ($check.Kind -eq 'release') { Show-Error $check.Why; return $null }
        if ($s[0] -like '*saved*' -and $check.Kind -eq 'token') {
            Remove-Item -LiteralPath $TokenFile -Force -ErrorAction SilentlyContinue
            Say-Warn 'the saved token no longer works, so it was removed'
        }
    }

    $intro = ("The model files cannot be seen on GitHub without a login, so GitHub needs to know it is you.`n`n" +
        "For that you need a 'token' - a long password-like code that starts with github_pat_ .`n" +
        "The guide 'Getting your GitHub token' in README.md shows how to make one in about 2 minutes.`n`n" +
        "Paste your token below (right-click > Paste, or Ctrl+V), then click OK.")
    $links = @(
        @('Open the step-by-step guide (README.md)', $Readme),
        @('Open the GitHub page for making a new token', 'https://github.com/settings/personal-access-tokens/new')
    )
    for ($try = 1; $try -le 3; $try++) {
        $token = Show-InputDialog 'GitHub token needed' $intro '' $true $links
        if ($null -eq $token) { return $null }
        $token = ($token -replace '\s', '')
        if (-not $token) { Show-Error 'The box was empty. Please paste your token.'; $try--; continue }
        Say '  Checking the token with GitHub ...'
        $check = Test-Token $token
        if ($check.Ok) {
            Say-Good 'the token works'
            if (Ask-YesNo "Your token works.`n`nSave token securely on this PC so you don't have to enter it again?`n`n(It is stored encrypted in 'github_token.dat'. Only your Windows user on this PC can read it, and it is never uploaded to Git.)") {
                Save-Token $token
                Say-Good 'token saved (encrypted) in github_token.dat'
            }
            return @{ Token = $token; Release = $check.Release }
        }
        if ($check.Kind -eq 'release') { Show-Error $check.Why; return $null }
        if ($try -lt 3) {
            if (-not (Ask-Retry ($check.Why + "`n`nClick Retry to paste a token again, or Cancel to stop."))) { return $null }
        } else { Show-Error $check.Why }
    }
    return $null
}

# Is the release with the model files visible without a login? Returns the release or $null.
function Get-PublicRelease {
    $a = Invoke-GitHub "/repos/$($Config['github_owner'])/$($Config['github_repo'])/releases/tags/$($Config['weights_release_tag'])" ''
    if ($a.Status -eq 200) { return $a.Body }
    return $null
}

# The user downloads the files from the authors' page and puts them anywhere inside repo\weights.
# Every file is recognised by its size and fingerprint and moved to its place. Returns $true when all are correct.
function Get-WeightsFromAuthors {
    New-Item -ItemType Directory -Force -Path $Weights | Out-Null
    Start-Process $Config['weights_authors_url']
    Start-Process explorer.exe -ArgumentList ('"' + $Weights + '"')
    while ($true) {
        $missing = @(Get-WeightList | Where-Object { -not (Test-WeightFile $_) })
        if ($missing.Count -eq 0) { return $true }
        $names = ($missing | ForEach-Object { '  ' + ($_.Rel -replace '^weights/', '') + ('  ({0:N0} MB)' -f ($_.Size / 1MB)) }) -join "`n"
        if (-not (Ask-OkCancel ("The authors' page was opened in your browser, and the folder for the files in another window:`n`n    $Weights`n`n" +
            "Please download these files from the authors' page and put them into that folder:`n`n$names`n`n" +
            "The sub-folders do not matter: every file is checked and put in the right place.`n`nClick OK when the files are there."))) { return $false }
        Say '  Checking the files ...'
        $found = @(Get-ChildItem -LiteralPath $Weights -Recurse -File)
        foreach ($w in $missing) {
            $hit = $found | Where-Object { $_.Length -eq $w.Size -and (Test-Path -LiteralPath $_.FullName) } |
                Where-Object { (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash -eq $w.Sha256 } | Select-Object -First 1
            if (-not $hit) { Say-Warn "not found or not correct: $($w.Rel)"; continue }
            if ($hit.FullName -ne $w.Path) {
                New-Item -ItemType Directory -Force -Path (Split-Path $w.Path -Parent) | Out-Null
                Move-Item -LiteralPath $hit.FullName -Destination $w.Path -Force
            }
            Say-Good "$($w.Asset) is correct"
        }
    }
}

function Install-Weights {
    Say-Step 'Model files (about 445 MB)'
    $all = Get-WeightList
    Say '  Checking the model files that are already here ...'
    $missing = @($all | Where-Object { -not (Test-WeightFile $_) })
    if ($missing.Count -eq 0) { Say-Good 'all 5 model files are present and correct'; return }
    Say "  $($missing.Count) of 5 model files must be downloaded."

    Say '  Looking for the files on GitHub, without a login ...'
    $access = $null
    $public = Get-PublicRelease
    if ($public) { Say-Good 'the files can be downloaded without a login'; $access = @{ Token = ''; Release = $public } }
    else {
        $how = Show-Message ("The $($missing.Count) missing model file(s) cannot be downloaded from GitHub without a login.`n`n" +
            "Yes = Get the files from the authors' page`n" +
            "No = I have a GitHub token`n" +
            "Cancel = stop here") 'Question' 'YesNoCancel'
        Say ('  Choice: ' + $how)
        if ($how -eq 'Yes') {
            if (Get-WeightsFromAuthors) { Say-Good 'all model files are ready'; return }
            Stop-Friendly 'The model files are not complete yet.'
        }
        if ($how -eq 'No') { $access = Get-WorkingToken }
    }
    if (-not $access) {
        Stop-Friendly "The model files were not downloaded. See 'Getting the model files' in README.md."
    }
    $assets = @($access.Release.assets)
    $n = 0
    foreach ($w in $missing) {
        $n++
        $asset = $assets | Where-Object { $_.name -eq $w.Asset } | Select-Object -First 1
        if (-not $asset) { Stop-Friendly "The GitHub release '$($Config['weights_release_tag'])' does not contain the file '$($w.Asset)'. Please tell the project owner." }
        New-Item -ItemType Directory -Force -Path (Split-Path $w.Path -Parent) | Out-Null
        $part = $w.Path + '.part'
        $done = $false
        for ($attempt = 1; $attempt -le 2 -and -not $done; $attempt++) {
            Say ("  Downloading file {0} of {1}: {2} ({3:N0} MB)" -f $n, $missing.Count, $w.Asset, ($w.Size / 1MB))
            if (Test-Path -LiteralPath $part) { Remove-Item -LiteralPath $part -Force }
            # The token is handed to curl through its input, so it never shows up in the list of running programs.
            $cfg = "header = `"Accept: application/octet-stream`"`nheader = `"User-Agent: drone-tracker-setup`"`n"
            if ($access.Token) { $cfg = "header = `"Authorization: Bearer $($access.Token)`"`n" + $cfg }
            $url = "https://api.github.com/repos/$($Config['github_owner'])/$($Config['github_repo'])/releases/assets/$($asset.id)"
            $cfg | & $Curl -K - -L --fail --retry 3 --retry-delay 5 --progress-bar -o $part $url | Out-Host
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $part)) { Say-Warn "download problem (curl code $LASTEXITCODE)"; continue }
            if (Test-Path -LiteralPath $w.Path) { Remove-Item -LiteralPath $w.Path -Force }
            Move-Item -LiteralPath $part -Destination $w.Path
            if (Test-WeightFile $w) { $done = $true; Say-Good "$($w.Asset) downloaded and checked" }
            else { Say-Warn 'the file did not pass the safety check (wrong size or fingerprint)'; Remove-Item -LiteralPath $w.Path -Force }
        }
        if (-not $done) { Stop-Friendly "Could not download the model file '$($w.Asset)'. Please check your internet connection." }
    }
    Say-Good 'all model files are ready'
}

# ---- Optional evaluation toolkit (public code from the paper's authors)
function Install-Toolkit {
    Say-Step 'Evaluation toolkit'
    if (Test-Path -LiteralPath $ToolkitOk) { Say-Good 'the evaluation toolkit is ready'; return }
    $zip = Join-Path $Downloads 'toolkit.zip'
    Say '  Downloading the evaluation toolkit (public code from the paper''s authors) ...'
    New-Item -ItemType Directory -Force -Path $Downloads | Out-Null
    $rc = Invoke-Live $Curl @('-L', '--fail', '--retry', '3', '--retry-delay', '5', '--progress-bar', '-o', $zip, $Config['toolkit_url'])
    if ($rc -ne 0) { Stop-Friendly 'The evaluation toolkit could not be downloaded. Please check your internet connection.' }
    $tmp = Join-Path $Downloads 'toolkit_unpacked'
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    Say '  Unpacking ...'
    if ((Invoke-Logged $Tar @('-xf', $zip, '-C', $tmp)) -ne 0) { Stop-Friendly 'Could not unpack the evaluation toolkit. See the log.' }
    $top = Get-ChildItem -LiteralPath $tmp -Directory | Select-Object -First 1
    New-Item -ItemType Directory -Force -Path $EvalDir | Out-Null
    foreach ($item in Get-ChildItem -LiteralPath $top.FullName -Force) {
        $dst = Join-Path $EvalDir $item.Name
        if (Test-Path -LiteralPath $dst) { Remove-Item -LiteralPath $dst -Recurse -Force }
        Move-Item -LiteralPath $item.FullName -Destination $dst
    }
    Remove-Item -LiteralPath $tmp -Recurse -Force
    Remove-Item -LiteralPath $zip -Force
    Say '  Checking every toolkit file (this takes a moment) ...'
    $bad = 0; $count = 0
    foreach ($line in Get-Content -LiteralPath (Join-Path $Root 'setup\upstream_toolkit.sha1') -Encoding UTF8) {
        if (-not $line.Trim()) { continue }
        $i = $line.IndexOf(' ')
        $want = $line.Substring(0, $i); $rel = $line.Substring($i + 1).Trim()
        $f = Join-Path $EvalDir ($rel -replace '/', '\')
        $count++
        if (-not (Test-Path -LiteralPath $f -PathType Leaf) -or (Get-BlobSha1 $f) -ne $want) { $bad++ }
    }
    if ($bad -gt 0) { Stop-Friendly "$bad of $count toolkit files did not pass the safety check. Please try again later." }
    Set-Content -LiteralPath $ToolkitOk -Encoding ASCII -Value "toolkit commit $($Config['toolkit_commit']) - $count files checked on $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
    Say-Good "evaluation toolkit installed and checked ($count files)"
}

# ---- Claude Code (optional AI assistant)
function Find-Claude {
    $claude = Join-Path $env:USERPROFILE '.local\bin\claude.exe'
    if (Test-Path -LiteralPath $claude) { return $claude }
    $c = Get-Command claude.exe -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    return $null
}

function Install-Claude {
    Say-Step 'Claude Code'
    if (Find-Claude) { Say-Good 'Claude Code is already installed'; return }
    $rc = Invoke-Live (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', '& ([scriptblock]::Create((Invoke-RestMethod https://claude.ai/install.ps1))) stable')
    if (-not (Find-Claude)) { Stop-Friendly "The installer of Claude Code did not finish (code $rc). See also https://claude.com/claude-code" }
    Say-Good 'Claude Code installed'
}

# ---- Test run after an installation
function Test-Installation {
    Say-Step 'Test run'
    New-Item -ItemType Directory -Force -Path $InputDir, $OutputDir | Out-Null
    Say '  Test 1: loading the AI models ...'
    $rc = Invoke-Logged $Py @('-X', 'utf8', (Join-Path $Repo 'scripts\selftest.py'), '--variant', 'both')
    if ($rc -ne 0) { Stop-Friendly 'The AI models could not be loaded.' }
    Say '  Test 2: tracking a tiny made-up video ...'
    $testDir = Join-Path $OutputDir 'setup_test'
    if (Test-Path -LiteralPath $testDir) { Remove-Item -LiteralPath $testDir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $testDir | Out-Null
    $video = Join-Path $testDir 'test_video.mp4'
    $rc = Invoke-Logged $Py @((Join-Path $Repo 'scripts\make_test_video.py'), $video, '--seconds', '2')
    if ($rc -eq 0) { $rc = Invoke-Logged $Py @('-X', 'utf8', (Join-Path $Repo 'scripts\run_video.py'), '--rgb', $video, '--output-root', $testDir) }
    if ($rc -ne 0) { Stop-Friendly 'Tracking a tiny test video failed.' }
    Say-Good 'both tests passed'
}

# ==========================================================================
#  The parts that can be installed, and what each button needs
# ==========================================================================
# Required = tracking drones in a video needs it. Needs = other parts that must be there first.
$Parts = @(
    [pscustomobject]@{ Id = 'python'; Name = 'Python 3.10'; Required = $true; Needs = @()
        What = 'Runs the program (28 MB). Installed only for your Windows user.'
        Test = { (Test-Path -LiteralPath $Py) -and ((Get-PythonVersion $Py) -eq '3.10') }; Install = { Install-Python } }
    [pscustomobject]@{ Id = 'vcredist'; Name = 'Microsoft Visual C++ runtime'; Required = $true; Needs = @()
        What = 'Windows files that PyTorch needs (25 MB). Windows asks for administrator permission.'
        Test = { Test-VcRuntime }; Install = { Install-VcRuntime } }
    [pscustomobject]@{ Id = 'packages'; Name = 'PyTorch and the Python packages'; Required = $true; Needs = @('python', 'vcredist')
        What = 'The AI library for your graphics card and the other packages. The longest step (up to 3.3 GB).'
        Test = { Test-Requirements 'requirements.txt' }; Install = { Install-Packages } }
    [pscustomobject]@{ Id = 'ffmpeg'; Name = 'ffmpeg'; Required = $true; Needs = @()
        What = 'Reads and writes the videos (115 MB).'
        Test = { Test-Ffmpeg }; Install = { Install-Ffmpeg } }
    [pscustomobject]@{ Id = 'weights'; Name = 'Model files'; Required = $true; Needs = @()
        What = 'The trained detector and tracker, 5 files (445 MB).'
        Test = { @(Get-WeightList | Where-Object { -not (Test-Path -LiteralPath $_.Path) -or (Get-Item -LiteralPath $_.Path).Length -ne $_.Size }).Count -eq 0 }
        Install = { Install-Weights } }
    [pscustomobject]@{ Id = 'toolkit'; Name = 'Evaluation toolkit'; Required = $false; Needs = @()
        What = 'The official MM-UAV answers (130 MB), for "Score Results" and "Repeat the Experiments".'
        Test = { Test-Path -LiteralPath $ToolkitOk }; Install = { Install-Toolkit } }
    [pscustomobject]@{ Id = 'filterpy'; Name = 'filterpy'; Required = $false; Needs = @('python')
        What = 'A Python package of the OC-SORT tracker, for "Repeat the Experiments".'
        Test = { Test-Requirements 'requirements-experiments.txt' }; Install = { Install-Filterpy } }
    [pscustomobject]@{ Id = 'claude'; Name = 'Claude Code'; Required = $false; Needs = @()
        What = 'An AI assistant that can explain this project. Needs a Claude account.'
        Test = { $null -ne (Find-Claude) }; Install = { Install-Claude } }
)
$Tracking = @('python', 'vcredist', 'packages', 'ffmpeg', 'weights')
$Actions = @{
    track       = @{ Title = 'Track Drones in a Video'; Needs = $Tracking }
    results     = @{ Title = 'Open Results Folder'; Needs = @() }
    install     = @{ Title = 'Install Dependencies'; Needs = @() }
    claude      = @{ Title = 'Open Claude Code'; Needs = @('claude') }
    mmuav       = @{ Title = 'Run MMA-SORT'; Needs = $Tracking }
    systems     = @{ Title = 'Run with Selected Systems'; Needs = $Tracking }
    experiments = @{ Title = 'Repeat the Experiments'; Needs = $Tracking + @('toolkit', 'filterpy') }
    score       = @{ Title = 'Score Results'; Needs = @('python', 'vcredist', 'packages', 'toolkit') }
}

function Get-Part([string]$id) { return ($Parts | Where-Object { $_.Id -eq $id }) }
function Test-Part($part) { try { return [bool](& $part.Test) } catch { return $false } }
function Get-Missing($ids) { return @($ids | ForEach-Object { Get-Part $_ } | Where-Object { -not (Test-Part $_) }) }

# Before a button starts its work: is everything there that this button needs? Never installs anything.
function Confirm-Dependencies([string]$action) {
    $missing = @(Get-Missing $Actions[$action].Needs)
    if ($missing.Count -eq 0) { return $true }
    $names = ($missing | ForEach-Object { '    ' + $_.Name }) -join "`n"
    Say ("  '$($Actions[$action].Title)' did not start. Missing: " + (($missing | ForEach-Object { $_.Name }) -join ', ')) 'Yellow'
    Show-Error ("'$($Actions[$action].Title)' cannot start, because this is missing:`n`n$names`n`n" +
        "Nothing was installed. To add it, click 'Install Dependencies' in the menu, tick it there and click Install.")
    return $false
}

# The checklist. $ticked: the ids that are ticked at the start. Returns the chosen ids, or $null on Cancel.
function Show-Checklist($ticked) {
    $f = New-Object System.Windows.Forms.Form
    $f.Text = 'Install Dependencies'
    $f.StartPosition = 'CenterScreen'
    $f.TopMost = $true
    $f.FormBorderStyle = 'FixedDialog'
    $f.MaximizeBox = $false
    $f.MinimizeBox = $false
    $f.Font = New-Object System.Drawing.Font('Segoe UI', 10)
    $f.BackColor = [System.Drawing.Color]::White
    $bold = New-Object System.Drawing.Font('Segoe UI', 10, [System.Drawing.FontStyle]::Bold)
    $small = New-Object System.Drawing.Font('Segoe UI', 9)
    $panel = New-Object System.Windows.Forms.Panel
    $panel.AutoScroll = $true
    $f.Controls.Add($panel)
    $y = 12
    foreach ($group in @(@($true, 'Required - tracking drones in a video needs all of these'), @($false, 'Optional - not required for tracking'))) {
        $h = New-Object System.Windows.Forms.Label
        $h.Text = $group[1]
        $h.Font = $bold
        $h.ForeColor = [System.Drawing.Color]::DimGray
        $h.SetBounds(20, $y, 640, 24)
        $panel.Controls.Add($h)
        $y += 28
        foreach ($p in ($Parts | Where-Object { $_.Required -eq $group[0] })) {
            $c = New-Object System.Windows.Forms.CheckBox
            $c.Text = $p.Name
            if (-not $p.Required) { $c.Text += '  (optional)' }
            $c.Tag = $p.Id
            $c.Font = $bold
            $c.Checked = ($ticked -contains $p.Id)
            $c.SetBounds(24, $y, 440, 24)
            $s = New-Object System.Windows.Forms.Label
            $s.TextAlign = 'MiddleRight'
            if (Test-Part $p) { $s.Text = 'installed'; $s.ForeColor = [System.Drawing.Color]::DarkGreen }
            else { $s.Text = 'not installed'; $s.ForeColor = [System.Drawing.Color]::DarkRed }
            $s.SetBounds(480, $y, 180, 24)
            $d = New-Object System.Windows.Forms.Label
            $d.Text = $p.What
            $d.Font = $small
            $d.SetBounds(42, ($y + 24), 625, 20)
            $panel.Controls.AddRange(@($c, $s, $d))
            $y += 50
        }
        $y += 6
    }
    $height = [math]::Min($y + 4, [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea.Height - 150)
    $panel.SetBounds(0, 0, 700, $height)
    $ok = New-Object System.Windows.Forms.Button
    $ok.Text = 'Install'
    $ok.DialogResult = [System.Windows.Forms.DialogResult]::OK
    $ok.SetBounds(440, ($height + 12), 110, 36)
    $cancel = New-Object System.Windows.Forms.Button
    $cancel.Text = 'Cancel'
    $cancel.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
    $cancel.SetBounds(560, ($height + 12), 110, 36)
    $f.Controls.AddRange(@($ok, $cancel))
    $f.AcceptButton = $ok
    $f.CancelButton = $cancel
    $f.ClientSize = New-Object System.Drawing.Size(700, ($height + 62))
    $f.Add_Shown({ $this.Activate() })
    try {
        if ($f.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { return $null }
        return , @($panel.Controls | Where-Object { $_ -is [System.Windows.Forms.CheckBox] -and $_.Checked } | ForEach-Object { $_.Tag })
    } finally { $f.Dispose() }
}

# The button "Install Dependencies": choose, confirm, install, report.
function Invoke-Install {
    $ids = @($Parts | Where-Object { $_.Required } | ForEach-Object { $_.Id })
    while ($true) {
        $ids = Show-Checklist $ids
        if ($null -eq $ids) { Say '  Cancelled. Nothing was installed.'; return }
        if ($ids.Count -eq 0) { Show-Info 'Nothing is ticked. Tick what you want to install, or click Cancel.'; continue }
        $chosen = @($Parts | Where-Object { $ids -contains $_.Id })
        $gaps = @()
        foreach ($p in $chosen) {
            foreach ($m in (Get-Missing @($p.Needs | Where-Object { $ids -notcontains $_ }))) { $gaps += "    $($p.Name) needs $($m.Name)" }
        }
        if ($gaps.Count) { Show-Error ("Please also tick what these need:`n`n" + ($gaps -join "`n")); continue }
        $list = ($chosen | ForEach-Object { '    ' + $_.Name + $(if (Test-Part $_) { '  (already installed, will be checked)' }) }) -join "`n"
        if (Ask-OkCancel ("These will be installed:`n`n$list`n`nThe first time this takes about 15-30 minutes and needs about 12 GB of disk space.`nThe progress is shown in the black window.`n`nStart now?")) { break }
    }
    Install-Chosen $chosen
}

function Install-Chosen($chosen) {
    try {
        $free = [math]::Round((New-Object System.IO.DriveInfo ($Root.Substring(0, 1))).AvailableFreeSpace / 1GB, 1)
        Say "  Free disk space: $free GB"
        if ($chosen.Id -contains 'packages' -and -not (Test-Part (Get-Part 'packages')) -and $free -lt 12) {
            if (-not (Ask-YesNo "There is only $free GB of free disk space, and about 12 GB are needed.`n`nContinue anyway?" $true)) { return }
        }
    } catch { Say-Warn 'could not measure the free disk space (network folder?)' }
    New-Item -ItemType Directory -Force -Path $Tools, $Downloads, $InputDir, $OutputDir | Out-Null
    $good = @(); $bad = @()
    foreach ($p in $chosen) {
        $before = Test-Part $p
        try {
            $gap = @(Get-Missing $p.Needs)
            if ($gap.Count) { Stop-Friendly ('Skipped, because this is missing: ' + (($gap | ForEach-Object { $_.Name }) -join ', ')) }
            & $p.Install | Out-Null
            if (-not (Test-Part $p)) { Stop-Friendly 'The installation ended, but the part is still not complete.' }
            $good += "    $($p.Name)" + $(if ($before) { '  (was already installed)' })
        } catch {
            $m = $_.Exception.Message -replace '^FRIENDLY:', ''
            Say "  FAILED: $($p.Name): $m" 'Red'
            $bad += "    $($p.Name): $m"
        }
    }
    # Everything for tracking is there: prove it with a tiny test video.
    if (($chosen | Where-Object { $_.Required }) -and @(Get-Missing $Tracking).Count -eq 0) {
        try { Test-Installation; $good += '    Test run with a tiny video: passed' }
        catch { $bad += '    Test run: ' + ($_.Exception.Message -replace '^FRIENDLY:', '') }
    }
    Remove-Item -LiteralPath $Downloads -Recurse -Force -ErrorAction SilentlyContinue
    $text = ''
    if ($good.Count) { $text += "Installed and ready:`n`n" + ($good -join "`n") + "`n`n" }
    if ($bad.Count) { $text += "Failed:`n`n" + ($bad -join "`n") + "`n`nThe details are in the black window and in the 'logs' folder. You can try again with 'Install Dependencies'." }
    Say ("`n" + $text)
    if ($bad.Count) { Show-Error $text } else { Show-Info $text.TrimEnd() }
}

# ==========================================================================
#  Main window actions
# ==========================================================================
function Invoke-Track {
    $rgb = Pick-File 'Step 1: choose the normal colour (RGB) video' $VideoFilter $InputDir
    if (-not $rgb) { return }
    $args2 = @('--rgb', $rgb)
    if (Ask-YesNo "Do you ALSO have a thermal (IR) video of the same flight?`n`nClick No if you only have the normal video (this is the usual case)." $true) {
        $ir = Pick-File 'Step 2: choose the thermal (IR) video of the same flight' $VideoFilter (Split-Path $rgb -Parent)
        if ($ir) { $args2 += @('--ir', $ir) }
    }
    if (Ask-YesNo "Do you ALSO have EVENT camera frames of the same flight?`n`nThis is rare - click No if you are not sure." $true) {
        $kind = Show-Message "Are the event frames one video file?`n`nYes = a video file`nNo = a folder of images" 'Question' 'YesNoCancel'
        $ev = $null
        if ($kind -eq 'Yes') { $ev = Pick-File 'Step 3: choose the EVENT video' $VideoFilter (Split-Path $rgb -Parent) }
        elseif ($kind -eq 'No') { $ev = Pick-Folder 'Step 3: choose the folder with the EVENT images' (Split-Path $rgb -Parent) }
        if ($ev) { $args2 += @('--event', $ev) }
    }
    Say-Step 'Tracking drones'
    Say '  A window will ask you to confirm. Then the progress is shown here.'
    Say '  Long videos can take a while (much longer without an NVIDIA graphics card).' 'Yellow'
    $before = @(Get-ChildItem -LiteralPath $OutputDir -Directory -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
    $rc = Invoke-Live $Py (@('-X', 'utf8', (Join-Path $Repo 'scripts\run_video.py')) + $args2 + @('--confirm'))
    switch ($rc) {
        0 {
            $new = Get-ChildItem -LiteralPath $OutputDir -Directory -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.FullName } |
                Sort-Object LastWriteTime -Descending | Select-Object -First 1
            $where = $OutputDir; if ($new) { $where = $new.FullName }
            Say-Good "finished - results are in $where"
            if (Ask-YesNo "Finished! The results are in:`n`n$where`n`nOpen this folder now?") { Start-Process explorer.exe -ArgumentList ('"' + $where + '"') }
        }
        3 { Say '  Cancelled.' }
        2 { Show-Error "The tracker could not use the chosen video(s).`n`nThe reason is shown in the black window (for example: the videos have very different lengths, or a file cannot be read)." }
        default { Show-Error "The tracking run stopped with an error.`n`nThe details are shown in the black window. A full log is in the results folder and in the 'logs' folder." }
    }
}

function Invoke-Score {
    $mode = Show-Message ("Scoring compares a tracking result with the official answers of the MM-UAV test set.`n" +
        "It only makes sense for videos that come from that test set.`n`n" +
        "Yes = score MY result file (tracks_....txt from a results folder)`n" +
        "No = quick check: score the authors' own published result`n" +
        "Cancel = go back") 'Question' 'YesNoCancel'
    if ($mode -eq 'Cancel') { return }
    $seq = Show-InputDialog 'Score results' "Which MM-UAV test sequence is it? Type its number, for example 0001." '0001'
    if (-not $seq) { return }
    $isRgb = Ask-YesNo "Is the result for the normal colour (RGB) video?`n`nYes = RGB`nNo = thermal (IR)"
    $modality = 'ir'; if ($isRgb) { $modality = 'rgb' }
    $evalArgs = @('-X', 'utf8', (Join-Path $EvalDir 'evaluate_one_sequence.py'), '--seq', $seq, '--modality', $modality)
    if ($mode -eq 'Yes') {
        $res = Pick-File 'Choose the result file (tracks_....txt)' 'Result files (*.txt)|*.txt|All files (*.*)|*.*' $OutputDir
        if (-not $res) { return }
        $evalArgs += @('--result', $res)
    }
    Say-Step 'Scoring'
    $rc = Invoke-Logged $Py $evalArgs
    $summary = ($script:LastLines | Where-Object { $_ -match 'HOTA|official|ERROR' }) -join "`n"
    if ($rc -eq 0) { Show-Info ("Score for sequence $seq ($modality):`n`n" + $summary + "`n`nHOTA, MOTA and IDF1 go from 0 to 1 - higher is better.") }
    else { Show-Error ("Scoring did not work:`n`n" + $summary + "`n`nMore details are in the black window.") }
}

function Invoke-Claude {
    $claude = Find-Claude
    Say '  Opening Claude Code in a new window ...'
    Start-Process -FilePath 'cmd.exe' -WorkingDirectory $Root -ArgumentList ('/k title Claude Code - Drone Tracker && "' + $claude + '"')
}

# ---- MM-UAV: MMA-SORT on picked folders or videos (the work is done by mmuav_eval\custom.py)

# Asks for the input. Returns the lines of the input list, or $null.
function Pick-MmuavInput {
    $kind = Show-Message ("What do you want to run?`n`n" +
        "Yes = a folder (one MM-UAV sequence, or a folder with several sequences)`n" +
        "No = video files`n" +
        "Cancel = go back") 'Question' 'YesNoCancel'
    if ($kind -eq 'Yes') {
        $dir = Pick-Folder 'Choose a sequence folder (with rgb_frame, ir_frame, event_frame) or a folder of such folders' $InputDir
        if (-not $dir) { return $null }
        return @("folder=$dir")
    }
    if ($kind -ne 'No') { return $null }
    $rgb = Pick-File 'Step 1: choose the normal colour (RGB) video' $VideoFilter $InputDir
    if (-not $rgb) { return $null }
    $list = @("rgb=$rgb")
    foreach ($c in @(@('ir', 'thermal (IR)', 'Step 2'), @('event', 'EVENT camera', 'Step 3'))) {
        if (Ask-YesNo "Do you ALSO have the $($c[1]) video of the same flight?`n`nIt must have the same number of frames. Click No to skip it." $true) {
            $f = Pick-File "$($c[2]): choose the $($c[1]) video of the same flight" $VideoFilter (Split-Path $rgb -Parent)
            if ($f) { $list += "$($c[0])=$f" }
        }
    }
    return $list
}

# One checkbox for each part of the tracker. Returns the codes that are on, or $null on Cancel.
function Show-SystemsForm($systems) {
    $f = New-Object System.Windows.Forms.Form
    $f.Text = 'MM-UAV: choose the systems'
    $f.StartPosition = 'CenterScreen'
    $f.TopMost = $true
    $f.FormBorderStyle = 'FixedDialog'
    $f.MaximizeBox = $false
    $f.MinimizeBox = $false
    $f.Font = New-Object System.Drawing.Font('Segoe UI', 10)
    $f.BackColor = [System.Drawing.Color]::White
    $boxes = @()
    $y = 16
    foreach ($s in $systems) {
        $b = New-Object System.Windows.Forms.CheckBox
        $b.Text = $s.text
        if ($s.locked) { $b.Text += '  (always on)' }
        $b.Tag = $s.code
        $b.Checked = $true
        $b.Enabled = -not $s.locked
        $b.SetBounds(20, $y, 640, 28)
        $f.Controls.Add($b)
        $boxes += $b
        $y += 32
    }
    $y += 12
    $all = New-Object System.Windows.Forms.Button
    $all.Text = 'All on'
    $all.SetBounds(20, $y, 110, 36)
    $all.Add_Click({ foreach ($c in $this.FindForm().Controls) { if ($c -is [System.Windows.Forms.CheckBox]) { $c.Checked = $true } } })
    $ok = New-Object System.Windows.Forms.Button
    $ok.Text = 'OK'
    $ok.DialogResult = [System.Windows.Forms.DialogResult]::OK
    $ok.SetBounds(430, $y, 110, 36)
    $cancel = New-Object System.Windows.Forms.Button
    $cancel.Text = 'Cancel'
    $cancel.DialogResult = [System.Windows.Forms.DialogResult]::Cancel
    $cancel.SetBounds(550, $y, 110, 36)
    $f.Controls.AddRange(@($all, $ok, $cancel))
    $f.AcceptButton = $ok
    $f.CancelButton = $cancel
    $f.ClientSize = New-Object System.Drawing.Size(680, ($y + 52))
    $f.Add_Shown({ $this.Activate() })
    try {
        if ($f.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { return $null }
        return @($boxes | Where-Object { $_.Checked } | ForEach-Object { $_.Tag })
    } finally { $f.Dispose() }
}

function Invoke-Mmuav([bool]$choose) {
    $base = @('-X', 'utf8', '-m', 'mmuav_eval.custom')
    $extra = @()
    Push-Location -LiteralPath $Root
    $listFile = Join-Path $Root 'data\work\picked.txt'
    try {
        if ($choose) {
            $json = Get-ProgramOutput $Py ($base + @('systems', '--json'))
            if (-not $json) { Show-Error 'The list of systems could not be read. The details are in the black window.'; return }
            $systems = $json | ConvertFrom-Json
            $on = Show-SystemsForm $systems
            if ($null -eq $on) { return }
            $extra = @('--systems', ($on -join ','))
        }
        $list = Pick-MmuavInput
        if (-not $list) { return }
        New-Item -ItemType Directory -Force -Path (Split-Path $listFile -Parent) | Out-Null
        [IO.File]::WriteAllLines($listFile, [string[]]$list, (New-Object System.Text.UTF8Encoding $false))
        $rest = @('--input-list', $listFile) + $extra
        Say '  Looking at the chosen files ...'
        [void](Invoke-Logged $Py ($base + @('plan', '--json') + $rest))
        $plan = $null
        try { $plan = ($script:LastLines | Where-Object { $_.StartsWith('{') } | Select-Object -Last 1) | ConvertFrom-Json } catch { }
        if (-not $plan) { Show-Error 'The chosen files could not be checked. The details are in the black window.'; return }
        if (-not $plan.ok) { Show-Error $plan.text; return }
        if (-not (Ask-OkCancel ($plan.text + "`n`nStart now?"))) { Say '  Cancelled.'; return }
        Say-Step 'MM-UAV: running MMA-SORT'
        $rc = Invoke-Logged $Py ($base + @('run') + $rest)
        $where = ($script:LastLines | Where-Object { $_.StartsWith('RESULTS=') } | Select-Object -Last 1) -replace '^RESULTS=', ''
        if (-not $where) { Show-Error "The run stopped with an error.`n`nThe details are in the black window and in the 'logs' folder."; return }
        $scores = ($script:LastLines | Where-Object { $_ -match 'HOTA|NO SCORES|FAILED' } | Select-Object -First 12) -join "`n"
        $head = 'Finished!'
        if ($rc -ne 0) { $head = 'Finished, but some items failed.' }
        if (Ask-YesNo "$head`n`n$scores`n`nThe results are in:`n$where`n`nOpen this folder now?") { Start-Process explorer.exe -ArgumentList ('"' + $where + '"') }
    } finally {
        Pop-Location
        Remove-Item -LiteralPath $listFile -Force -ErrorAction SilentlyContinue
    }
}

# ---- MM-UAV: the tracker comparison and the ablation (the work is done by mmuav_eval\experiments.py)
function Invoke-Experiments {
    $seqs = Show-InputDialog 'Repeat the experiments' ("Which sequences of the MM-UAV test set?`n`n" +
        "Type one or more numbers with commas between them, for example  0335  or  0335,0408`n`n" +
        "Or type  40  for the first 40 sequences of our list, or  121  for the whole test set.") '0335'
    if (-not $seqs) { return }
    $what = Show-Message ("What do you want to run?`n`n" +
        "Yes = everything: the comparison of the trackers and the ablation (8 runs)`n" +
        "No = only the comparison of the trackers`n" +
        "Cancel = go back") 'Question' 'YesNoCancel'
    if ($what -eq 'Cancel') { return }
    $steps = 'compare,ablation'; if ($what -eq 'No') { $steps = 'compare' }
    $rest = @('--seqs', $seqs, '--steps', $steps)
    $base = @('-u', '-X', 'utf8', '-m', 'mmuav_eval.experiments')
    Push-Location -LiteralPath $Root
    try {
        [void](Invoke-Logged $Py ($base + @('plan', '--json') + $rest))
        $plan = $null
        try { $plan = ($script:LastLines | Where-Object { $_.StartsWith('{') } | Select-Object -Last 1) | ConvertFrom-Json } catch { }
        if (-not $plan) { Show-Error 'The experiments could not be prepared. The details are in the black window.'; return }
        if (-not $plan.ok) { Show-Error $plan.text; return }
        if (-not (Ask-OkCancel ($plan.text + "`n`nIf you stop it, the same choice continues where it stopped.`n`nStart now?"))) { Say '  Cancelled.'; return }
        Say-Step 'MM-UAV: repeating the experiments'
        $rc = Invoke-Logged $Py ($base + @('run') + $rest)
        $where = ($script:LastLines | Where-Object { $_.StartsWith('RESULTS=') } | Select-Object -Last 1) -replace '^RESULTS=', ''
        $why = $script:LastLines | Where-Object { $_.StartsWith('STOP: ') } | Select-Object -Last 1
        if ($why) { $why = "`n`n" + $why.Substring(6) }
        if ($rc -ne 0 -or -not $where) { Show-Error "The experiments stopped with an error.$why`n`nThe details are in the black window and in the 'logs' folder. Finished parts are kept: click the button again to continue."; return }
        if (Ask-YesNo "Finished!`n`nThe tables are in COMPARISON.md and ABLATION.md in:`n$where`n`nOpen this folder now?") { Start-Process explorer.exe -ArgumentList ('"' + $where + '"') }
    } finally { Pop-Location }
}

function Show-MainMenu {
    $f = New-Object System.Windows.Forms.Form
    $f.Text = $AppTitle
    $f.StartPosition = 'CenterScreen'
    $f.TopMost = $true
    $f.FormBorderStyle = 'FixedDialog'
    $f.MaximizeBox = $false
    $f.Font = New-Object System.Drawing.Font('Segoe UI', 11)
    $f.BackColor = [System.Drawing.Color]::White
    $f.ClientSize = New-Object System.Drawing.Size(780, 460)
    $f.Tag = 'exit'

    $title = New-Object System.Windows.Forms.Label
    $title.Text = 'Drone Tracker'
    $title.Font = New-Object System.Drawing.Font('Segoe UI', 18, [System.Drawing.FontStyle]::Bold)
    $title.AutoSize = $false
    $title.TextAlign = 'MiddleCenter'
    $title.SetBounds(20, 14, 740, 40)
    $f.Controls.Add($title)

    $status = New-Object System.Windows.Forms.Label
    if (@(Get-Missing $Actions['track'].Needs).Count -eq 0) { $status.Text = 'Ready. What would you like to do?'; $status.ForeColor = [System.Drawing.Color]::DarkGreen }
    else { $status.Text = 'Before the first use, click "Install Dependencies".'; $status.ForeColor = [System.Drawing.Color]::DarkRed }
    $status.Font = New-Object System.Drawing.Font('Segoe UI', 10)
    $status.AutoSize = $false
    $status.TextAlign = 'MiddleCenter'
    $status.SetBounds(20, 54, 740, 24)
    $f.Controls.Add($status)

    # Two columns: everyday use on the left, the MM-UAV test set on the right.
    $columns = @(
        @('Your own videos', @(
            @('track',   'Track Drones in a Video', 'Choose a video. The drones get a box and an ID number.'),
            @('results', 'Open Results Folder', 'Open data\output in File Explorer.'),
            @('claude',  'Open Claude Code', 'An optional AI assistant that can explain this project.'),
            @('install', 'Install Dependencies', 'See what is installed, and choose what to install.'))),
        @('MM-UAV test set (research)', @(
            @('mmuav',   'Run MMA-SORT', 'Run the tracker with all its parts on MM-UAV folders or videos.'),
            @('systems', 'Run with Selected Systems', 'The same, but you choose which parts are on.'),
            @('experiments', 'Repeat the Experiments', 'The comparison of the trackers and the ablation.'),
            @('score',   'Score Results', 'Compare one result file with the official answers.')))
    )
    $tips = New-Object System.Windows.Forms.ToolTip
    $click = { $form = $this.FindForm(); $form.Tag = $this.Tag; $form.Close() }
    $x = 40
    foreach ($col in $columns) {
        $h = New-Object System.Windows.Forms.Label
        $h.Text = $col[0]
        $h.Font = New-Object System.Drawing.Font('Segoe UI', 10, [System.Drawing.FontStyle]::Bold)
        $h.ForeColor = [System.Drawing.Color]::DimGray
        $h.SetBounds($x, 94, 340, 24)
        $f.Controls.Add($h)
        $y = 122
        foreach ($it in $col[1]) {
            $b = New-Object System.Windows.Forms.Button
            $b.Text = $it[1]
            $b.Tag = $it[0]
            $b.SetBounds($x, $y, 340, 52)
            $b.Cursor = [System.Windows.Forms.Cursors]::Hand
            if ($it[0] -eq 'track') { $b.Font = New-Object System.Drawing.Font('Segoe UI', 12, [System.Drawing.FontStyle]::Bold) }
            $tips.SetToolTip($b, $it[2])
            $b.Add_Click($click)
            $f.Controls.Add($b)
            $y += 64
        }
        $x += 360
    }
    $b = New-Object System.Windows.Forms.Button
    $b.Text = 'Exit'
    $b.Tag = 'exit'
    $b.SetBounds(300, 392, 180, 46)
    $b.Cursor = [System.Windows.Forms.Cursors]::Hand
    $b.Add_Click($click)
    $f.Controls.Add($b)
    $f.Add_Shown({ $this.Activate() })
    [void]$f.ShowDialog()
    $choice = [string]$f.Tag
    $f.Dispose()
    return $choice
}

# ==========================================================================
#  Start
# ==========================================================================
try {
    Say '=================================================================' 'Cyan'
    Say ' Drone Tracker - this window shows progress. You do not need to' 'Cyan'
    Say ' type anything here. Use the window with buttons instead.' 'Cyan'
    Say '=================================================================' 'Cyan'
    Say "Project folder: $Root"
    Say "Log file:       $LogFile"
    Test-ProjectFolder
    Set-RunEnvironment
    while ($true) {
        $choice = Show-MainMenu
        Say ''
        Say ("Button clicked: " + $choice) 'DarkGray'
        if ($choice -eq 'exit') { break }
        try {
            if (-not (Confirm-Dependencies $choice)) { continue }
            switch ($choice) {
                'track'   { Invoke-Track }
                'results' { New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null; Start-Process explorer.exe -ArgumentList ('"' + $OutputDir + '"') }
                'score'   { Invoke-Score }
                'claude'  { Invoke-Claude }
                'install' { Invoke-Install }
                'mmuav'   { Invoke-Mmuav $false }
                'systems' { Invoke-Mmuav $true }
                'experiments' { Invoke-Experiments }
            }
        } catch {
            $m = $_.Exception.Message
            if ($m.StartsWith('FRIENDLY:')) { Show-Error $m.Substring(9) }
            else { Say $_.ScriptStackTrace 'DarkGray'; Show-Error ("Something unexpected went wrong:`n`n$m`n`nThe log file is:`n$LogFile") }
        }
    }
    Say 'Goodbye.'
    try { Stop-Transcript | Out-Null } catch { }
    exit 0
} catch {
    Say ("ERROR: " + $_.Exception.Message) 'Red'
    try { Show-Error ("Something unexpected went wrong:`n`n" + $_.Exception.Message + "`n`nThe log file is:`n$LogFile") } catch { }
    try { Stop-Transcript | Out-Null } catch { }
    exit 1
}
