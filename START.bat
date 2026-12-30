<# :
@echo off
rem ======================================================================
rem  START.bat - the only file you need. Just double-click it.
rem
rem  The first time, it sets everything up (about 15-30 minutes).
rem  After that, a window with big buttons opens. You never need to type
rem  anything in this black window - it only shows what is happening.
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
#    2. First time only: set up Python, the Microsoft Visual C++ files, the
#       AI libraries, ffmpeg and the model files (each step is skipped when
#       it is already done).
#    3. Show the main window with buttons.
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
$SetupDone = Join-Path $Venv 'setup_complete.txt'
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
    Stop-Friendly ("Could not download $what.`n`nPlease check your internet connection and try again with 'Check / Repair Setup'.")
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
    Say-Step 'Step 1 of 7: Python 3.10'
    if ((Test-Path -LiteralPath $Py) -and ((Get-PythonVersion $Py) -eq '3.10')) {
        Say-Good 'the project already has its own Python environment (.venv)'
        return
    }
    $base = Find-Python310
    if (-not $base) {
        $ok = Ask-YesNo ("This project needs Python 3.10, and it was not found on this PC.`n`n" +
            "May I download the official Python 3.10 installer from python.org (about 28 MB) and install it?`n`n" +
            "It is installed only for your Windows user. No administrator rights are needed.")
        if (-not $ok) { Stop-Friendly "Setup was stopped because Python 3.10 is needed.`n`nYou can install Python 3.10 yourself from python.org, or run 'Check / Repair Setup' again and click Yes." }
        $exe = Join-Path $Downloads 'python-3.10.11-amd64.exe'
        Get-VerifiedDownload @($Config['python_url']) $exe $Config['python_sha256'].ToUpper() 'the Python 3.10 installer'
        Say '  Installing Python 3.10 (this takes 1-3 minutes, no windows will open) ...'
        $p = Start-Process -FilePath $exe -ArgumentList '/quiet InstallAllUsers=0 PrependPath=0 Include_test=0 Include_doc=0 Include_launcher=0 Shortcuts=0 AssociateFiles=0' -Wait -PassThru
        $base = Find-Python310
        if (-not $base) { Stop-Friendly ("Python 3.10 could not be installed (installer code $($p.ExitCode)).`n`nPlease install Python 3.10 from python.org yourself, then click 'Check / Repair Setup'.") }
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
    Say-Step 'Step 2 of 7: Microsoft Visual C++ runtime'
    if (Test-VcRuntime) { Say-Good 'it is already installed on this PC'; return }
    $ok = Ask-OkCancel ("The AI libraries need the Microsoft Visual C++ runtime, and it is missing on this PC.`n`n" +
        "I will download the official installer from Microsoft (about 25 MB) and start it.`n`n" +
        "Windows will ask for permission: please click Yes.`nThis is the only step that needs administrator rights.")
    if (-not $ok) { Stop-Friendly "Setup was stopped because the Microsoft Visual C++ runtime is needed.`n`nClick 'Check / Repair Setup' to continue later." }
    $exe = Join-Path $Downloads 'vc_redist.x64.exe'
    New-Item -ItemType Directory -Force -Path $Downloads | Out-Null
    $rc = Invoke-Live $Curl @('-L', '--fail', '--retry', '3', '--retry-delay', '5', '--progress-bar', '-o', $exe, $Config['vcredist_url'])
    if ($rc -ne 0 -or -not (Test-Path -LiteralPath $exe)) { Stop-Friendly "Could not download the Microsoft Visual C++ runtime.`n`nPlease check your internet connection, then click 'Check / Repair Setup'." }
    # Microsoft updates this file, so its digital signature is checked instead of a fixed fingerprint.
    $sig = Get-AuthenticodeSignature -LiteralPath $exe
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') {
        Remove-Item -LiteralPath $exe -Force
        Stop-Friendly "The downloaded Visual C++ installer is not signed by Microsoft, so it was deleted.`n`nPlease try again later with 'Check / Repair Setup'."
    }
    Say '  Installing it (about one minute) ...'
    $code = -1
    try { $code = (Start-Process -FilePath $exe -ArgumentList '/install /passive /norestart' -Verb RunAs -Wait -PassThru).ExitCode }
    catch { Say-Warn 'Windows did not start the installer (permission was not given)' }
    if (-not (Test-VcRuntime)) {
        Stop-Friendly ("The Microsoft Visual C++ runtime was not installed (code $code).`n`n" +
            "Please click 'Check / Repair Setup' and answer Yes when Windows asks for permission.`n" +
            "If you have no administrator rights, ask the person who manages this PC to install it.")
    }
    Remove-Item -LiteralPath $exe -Force -ErrorAction SilentlyContinue
    Say-Good 'Visual C++ runtime installed'
    if ($code -eq 3010) { Say-Warn 'Windows wants a restart. If the final test fails, restart the PC and open START.bat again.' }
}

# ---- PyTorch + other packages
function Install-Packages([bool]$force) {
    Say-Step 'Step 3 of 7: AI libraries and other Python packages'
    [void](Invoke-Logged $Py @((Join-Path $Repo 'scripts\detect_gpu.py')))
    $build = Get-ProgramOutput $Py @((Join-Path $Repo 'scripts\detect_gpu.py'), '--variant')
    if ($build -notin 'cpu', 'cu118', 'cu121', 'cu124', 'cu128') { $build = 'cpu' }
    $installed = Get-ProgramOutput $Py @((Join-Path $Repo 'scripts\detect_gpu.py'), '--installed')
    if (-not $installed) { $installed = 'none' }
    if ($build -eq 'cpu') { Say-Warn 'no NVIDIA graphics card found - the tracker will work, but slowly' }

    $importsOk = ($null -ne (Get-ProgramOutput $Py @('-c', 'import torch, torchvision, cv2, numpy, scipy, lap, filterpy, loguru, thop, pycocotools, matplotlib, tabulate, tqdm, PIL; print(1)')))
    if ($importsOk -and $installed -eq $build -and -not $force) {
        Say-Good "all packages are installed (PyTorch build: $build)"
        return $build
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
    if ($rc -ne 0) { Stop-Friendly "Installing the Python packages failed.`n`nThis is usually a short internet problem or a full disk. Please check both, then click 'Check / Repair Setup'." }
    [void](Invoke-Logged $Py @('-c', "import torch; print('PyTorch', torch.__version__, '- graphics card (CUDA) available:', torch.cuda.is_available())"))
    Say-Good 'packages installed'
    return $build
}

# ---- ffmpeg
function Install-Ffmpeg {
    Say-Step 'Step 4 of 7: ffmpeg (video tool)'
    if ((Test-Path -LiteralPath (Join-Path $FfmpegDir 'ffmpeg.exe')) -and (Test-Path -LiteralPath (Join-Path $FfmpegDir 'ffprobe.exe'))) {
        Say-Good 'ffmpeg is ready (tools\ffmpeg)'
        return
    }
    $a = Get-Command ffmpeg.exe -ErrorAction SilentlyContinue
    $b = Get-Command ffprobe.exe -ErrorAction SilentlyContinue
    if ($a -and $b) { Say-Good "ffmpeg is already installed on this PC: $($a.Source)"; return }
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
    Say-Step 'Step 5 of 7: Model files (about 445 MB)'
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
            Stop-Friendly "The model files are not complete, so the tracker cannot run yet.`n`nClick 'Check / Repair Setup' to continue later."
        }
        if ($how -eq 'No') { $access = Get-WorkingToken }
    }
    if (-not $access) {
        Stop-Friendly ("The model files were not downloaded, so the tracker cannot run yet.`n`n" +
            "Click 'Check / Repair Setup' to try again.`nSee 'Getting the model files' in README.md.")
    }
    $assets = @($access.Release.assets)
    $n = 0
    foreach ($w in $missing) {
        $n++
        $asset = $assets | Where-Object { $_.name -eq $w.Asset } | Select-Object -First 1
        if (-not $asset) { Stop-Friendly ("The GitHub release '$($Config['weights_release_tag'])' does not contain the file '$($w.Asset)'.`n`nPlease tell the project owner (see 'For the project owner' in README.md).") }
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
        if (-not $done) { Stop-Friendly ("Could not download the model file '$($w.Asset)'.`n`nPlease check your internet connection, then click 'Check / Repair Setup' to try again.") }
    }
    Say-Good 'all model files are ready'
}

# ---- Optional evaluation toolkit (public code from the paper's authors)
function Install-Toolkit {
    if (Test-Path -LiteralPath $ToolkitOk) { Say-Good 'the evaluation toolkit is ready'; return $true }
    $zip = Join-Path $Downloads 'toolkit.zip'
    Say '  Downloading the evaluation toolkit (public code from the paper''s authors) ...'
    New-Item -ItemType Directory -Force -Path $Downloads | Out-Null
    $rc = Invoke-Live $Curl @('-L', '--fail', '--retry', '3', '--retry-delay', '5', '--progress-bar', '-o', $zip, $Config['toolkit_url'])
    if ($rc -ne 0) { Show-Error "The evaluation toolkit could not be downloaded.`n`nPlease check your internet connection and try again."; return $false }
    $tmp = Join-Path $Downloads 'toolkit_unpacked'
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    Say '  Unpacking ...'
    if ((Invoke-Logged $Tar @('-xf', $zip, '-C', $tmp)) -ne 0) { Show-Error 'Could not unpack the evaluation toolkit. See the log.'; return $false }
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
    if ($bad -gt 0) { Show-Error "$bad of $count toolkit files did not pass the safety check.`n`nPlease try again later."; return $false }
    Set-Content -LiteralPath $ToolkitOk -Encoding ASCII -Value "toolkit commit $($Config['toolkit_commit']) - $count files checked on $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
    Say-Good "evaluation toolkit installed and checked ($count files)"
    return $true
}

# ---- Final test
function Test-Installation {
    Say-Step 'Step 7 of 7: Final test'
    New-Item -ItemType Directory -Force -Path $InputDir, $OutputDir | Out-Null
    Say '  Test 1: loading the AI models ...'
    $rc = Invoke-Logged $Py @('-X', 'utf8', (Join-Path $Repo 'scripts\selftest.py'), '--variant', 'both')
    if ($rc -ne 0) { Stop-Friendly 'The self-test failed. The details are in the black window and in the logs folder.' }
    Say '  Test 2: tracking a tiny made-up video ...'
    $testDir = Join-Path $OutputDir 'setup_test'
    if (Test-Path -LiteralPath $testDir) { Remove-Item -LiteralPath $testDir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $testDir | Out-Null
    $video = Join-Path $testDir 'test_video.mp4'
    $rc = Invoke-Logged $Py @((Join-Path $Repo 'scripts\make_test_video.py'), $video, '--seconds', '2')
    if ($rc -eq 0) { $rc = Invoke-Logged $Py @('-X', 'utf8', (Join-Path $Repo 'scripts\run_video.py'), '--rgb', $video, '--output-root', $testDir) }
    if ($rc -ne 0) { Stop-Friendly 'The test tracking run failed. The details are in the black window and in the logs folder.' }
    Say-Good 'both tests passed'
}

# ---- The whole setup
function Invoke-Setup([bool]$repair) {
    $firstTime = -not (Test-Path -LiteralPath $SetupDone)
    if ($firstTime -and -not $repair) {
        $msg = ("Welcome to the Drone Tracker!`n`n" +
            "Before the first use, this PC needs a one-time setup:`n" +
            "  - Python 3.10 (if it is missing)`n" +
            "  - the Microsoft Visual C++ runtime (if it is missing)`n" +
            "  - the AI libraries (PyTorch) and other packages`n" +
            "  - ffmpeg (a video tool), if it is missing`n" +
            "  - the 5 model files, if they are missing`n`n" +
            "It takes about 15-30 minutes and downloads about 3-4 GB.`n" +
            "You need about 12 GB of free disk space.`n`n" +
            "You will be asked a few questions, most of them in the first minutes.`n" +
            "You can watch the progress in the black window. Click OK to start.")
        if (-not (Ask-OkCancel $msg)) { Say 'Setup cancelled.'; return $false }
    }
    Say-Step 'Checking this PC'
    try {
        $drive = New-Object System.IO.DriveInfo ($Root.Substring(0, 1))
        $freeGb = [math]::Round($drive.AvailableFreeSpace / 1GB, 1)
        Say "  Free disk space on $($drive.Name): $freeGb GB"
        if (-not (Test-Path -LiteralPath $Py) -and $freeGb -lt 12) {
            if (-not (Ask-YesNo "There is only $freeGb GB of free space on drive $($drive.Name), and the setup needs about 12 GB.`n`nContinue anyway?" $true)) { return $false }
        }
    } catch { Say-Warn 'could not measure the free disk space (network folder?)' }
    while ($true) {
        try { [void](Invoke-WebRequest -Uri 'https://pypi.org/simple/pip/' -Method Head -UseBasicParsing -TimeoutSec 20); Say-Good 'internet connection works'; break }
        catch {
            if (-not (Ask-Retry "This PC does not seem to be connected to the internet.`n`nThe setup needs the internet to download files. Please check your connection, then click Retry.")) { return $false }
        }
    }
    New-Item -ItemType Directory -Force -Path $Tools, $Downloads, $InputDir, $OutputDir | Out-Null

    Install-Python
    Install-VcRuntime
    $build = Install-Packages $repair
    Install-Ffmpeg
    Install-Weights

    Say-Step 'Step 6 of 7: Optional evaluation toolkit'
    if (Test-Path -LiteralPath $ToolkitOk) { Say-Good 'the evaluation toolkit is ready' }
    elseif ($firstTime) {
        $want = Ask-YesNo ("Optional: do you want to download the Evaluation Toolkit now?`n`n" +
            "You only need it to SCORE results against the official MM-UAV test answers and to repeat the experiments (about 130 MB).`n" +
            "If you just want to track drones in your own videos, click No.`n`n" +
            "You can still get it later with the 'Score Results' button.") $true
        if ($want) { [void](Install-Toolkit) } else { Say '  Skipped (you can get it later with the Score Results button).' }
    } else { Say '  Not installed (optional - use the Score Results button to get it).' }

    Test-Installation
    Set-Content -LiteralPath $SetupDone -Encoding ASCII -Value @("setup completed $(Get-Date -Format 'yyyy-MM-dd HH:mm')", "pytorch build: $build")
    if (Test-Path -LiteralPath $Downloads) { Remove-Item -LiteralPath $Downloads -Recurse -Force -ErrorAction SilentlyContinue }
    Say ''
    Say 'SETUP COMPLETE - everything works.' 'Green'
    Show-Info "Setup is complete and everything works!`n`nClick 'Track Drones in a Video' in the main window to start."
    return $true
}

# ==========================================================================
#  Main window actions
# ==========================================================================
function Test-Ready {
    if (Test-Path -LiteralPath $SetupDone) { return $true }
    if (Ask-YesNo "The setup is not finished yet, so this cannot run.`n`nStart the setup now?") { return (Invoke-Setup $false) }
    return $false
}

function Invoke-Track {
    if (-not (Test-Ready)) { return }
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
    if (-not (Test-Ready)) { return }
    if (-not (Test-Path -LiteralPath $ToolkitOk)) {
        $ok = Ask-YesNo ("Scoring needs the optional Evaluation Toolkit, which is not downloaded yet.`n`n" +
            "It contains the official MM-UAV test answers (about 130 MB on disk).`n`nDownload it now?")
        if (-not $ok) { return }
        Say-Step 'Evaluation toolkit'
        if (-not (Install-Toolkit)) { return }
    }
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
    $claude = Join-Path $env:USERPROFILE '.local\bin\claude.exe'
    if (-not (Test-Path -LiteralPath $claude)) {
        $c = Get-Command claude.exe -ErrorAction SilentlyContinue
        if ($c) { $claude = $c.Source }
    }
    if (-not (Test-Path -LiteralPath $claude)) {
        $ok = Ask-YesNo ("Claude Code is an AI assistant that works in a terminal window. It can explain this project, help you run it and fix problems.`n`n" +
            "It needs a Claude account (you log in the first time you open it).`n`n" +
            "Install it now with the official installer from claude.ai? (no administrator rights needed)") $true
        if (-not $ok) { return }
        Say-Step 'Installing Claude Code'
        $rc = Invoke-Live (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', '& ([scriptblock]::Create((Invoke-RestMethod https://claude.ai/install.ps1))) stable')
        $claude = Join-Path $env:USERPROFILE '.local\bin\claude.exe'
        if (-not (Test-Path -LiteralPath $claude)) { Show-Error "Claude Code could not be installed (code $rc).`n`nThe details are in the black window. You can also follow the instructions at https://claude.com/claude-code"; return }
        Say-Good 'Claude Code installed'
        if (-not (Ask-YesNo "Claude Code is installed.`n`nOpen it now in this project folder?")) { return }
    }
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
    if (-not (Test-Ready)) { return }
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
    if (-not (Test-Ready)) { return }
    if (-not (Test-Path -LiteralPath $ToolkitOk)) {
        if (-not (Ask-YesNo "The experiments need the Evaluation Toolkit with the official test answers (about 130 MB).`n`nDownload it now?")) { return }
        Say-Step 'Evaluation toolkit'
        if (-not (Install-Toolkit)) { return }
    }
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
        if ($rc -ne 0 -or -not $where) { Show-Error "The experiments stopped with an error.`n`nThe details are in the black window and in the 'logs' folder. Finished parts are kept: click the button again to continue."; return }
        if (Ask-YesNo "Finished!`n`nThe tables are in COMPARISON.md and ABLATION.md in:`n$where`n`nOpen this folder now?") { Start-Process explorer.exe -ArgumentList ('"' + $where + '"') }
    } finally { Pop-Location }
}

function Invoke-Repair {
    $ok = Invoke-Setup $true
    if (-not $ok) { Say '  The check did not finish.' }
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
    if (Test-Path -LiteralPath $SetupDone) { $status.Text = 'Ready. What would you like to do?'; $status.ForeColor = [System.Drawing.Color]::DarkGreen }
    else { $status.Text = 'Setup is not finished - click "Check / Repair Setup".'; $status.ForeColor = [System.Drawing.Color]::DarkRed }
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
            @('claude',  'Install / Open Claude Code', 'An optional AI assistant that can explain this project.'),
            @('repair',  'Check / Repair Setup', 'Run the setup steps again and fix what is missing.'))),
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
    if (-not (Test-Path -LiteralPath $SetupDone)) {
        try { [void](Invoke-Setup $false) }
        catch {
            $m = $_.Exception.Message
            if ($m.StartsWith('FRIENDLY:')) { Show-Error $m.Substring(9) }
            else { Say $_.ScriptStackTrace 'DarkGray'; Show-Error ("Something unexpected went wrong during setup:`n`n$m`n`nThe log file is:`n$LogFile") }
        }
    }
    while ($true) {
        $choice = Show-MainMenu
        Say ''
        Say ("Button clicked: " + $choice) 'DarkGray'
        if ($choice -eq 'exit') { break }
        try {
            switch ($choice) {
                'track'   { Invoke-Track }
                'results' { New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null; Start-Process explorer.exe -ArgumentList ('"' + $OutputDir + '"') }
                'score'   { Invoke-Score }
                'claude'  { Invoke-Claude }
                'repair'  { Invoke-Repair }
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
