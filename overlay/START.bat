<# :
@echo off
rem ======================================================================
rem  START.bat - opens the Drone Tracker, portable version. Just double-click it.
rem  Everything it needs is in this folder. It works without the internet.
rem
rem  A window with big buttons opens. The first time, click
rem  "Install Dependencies" there (about 5-10 minutes). You never need to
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
#    3. "Install Dependencies" shows a checklist and installs what you choose,
#       from the files in the folder "offline" into this folder. Nothing is
#       downloaded, and nothing is installed without that choice.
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
$Offline   = Join-Path $Root 'offline'
$Tools     = Join-Path $Root 'tools'
$PyDir     = Join-Path $Tools 'python'
$Py        = Join-Path $PyDir 'python.exe'
$Downloads = Join-Path $Tools 'downloads'
$FfmpegDir = Join-Path $Tools 'ffmpeg'
$Weights   = Join-Path $Repo 'weights'
$EvalDir   = Join-Path $Repo 'evaluation'
$InputDir  = Join-Path $Root 'data\input'
$OutputDir = Join-Path $Root 'data\output'
$LogDir    = Join-Path $Root 'logs'
$ClaudeExe = Join-Path $Tools 'claude\claude.exe'
$GitBash   = Join-Path $Tools 'git\bin\bash.exe'
$ToolkitOk = Join-Path $EvalDir 'toolkit_ok.txt'
$AppTitle  = 'Drone Tracker - portable version'

# Always use the tar program that comes with Windows. Other copies on the PATH
# (for example the one that comes with Git) can read Windows folder names the wrong way.
$Tar  = Join-Path $env:SystemRoot 'System32\tar.exe'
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

# Run a program in this window so its live progress is visible.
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

# Clean environment for Python, ffmpeg on the PATH.
function Set-RunEnvironment {
    foreach ($v in 'PYTHONHOME', 'PYTHONPATH', 'VIRTUAL_ENV', 'CONDA_PREFIX', 'CONDA_DEFAULT_ENV', 'CONDA_SHLVL', 'PIP_REQUIRE_VIRTUALENV', 'PIP_INDEX_URL', 'PIP_EXTRA_INDEX_URL', 'PIP_CONFIG_FILE') {
        Remove-Item -Path "Env:$v" -ErrorAction SilentlyContinue
    }
    $env:PYTHONNOUSERSITE = '1'
    $env:PIP_DISABLE_PIP_VERSION_CHECK = '1'
    $env:PYTHONIOENCODING = 'utf-8'
    $env:PIP_NO_INDEX = '1'          # pip never looks on the internet
    $env:PATH = "$PyDir;$PyDir\Scripts;$FfmpegDir;$env:PATH"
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
            "What to do: move the whole folder to a simple place, for example`n`n    C:\mmuav_portable`n`n" +
            "and then double-click START.bat again.")
        exit 1
    }
}

# ==========================================================================
#  Setup steps
# ==========================================================================

# Every installation file is already in the folder "offline". Nothing here uses the internet.
# offline\files.txt lists all files that INSTALL.bat put into this folder: SHA256, size and path.
function Get-FileList {
    if ($script:FileList) { return $script:FileList }
    $file = Join-Path $Offline 'files.txt'
    if (-not (Test-Path -LiteralPath $file)) { return @() }
    $script:FileList = @(foreach ($line in [IO.File]::ReadAllLines($file)) {
        $p = $line -split ' ', 3
        if ($p.Count -eq 3) { [pscustomobject]@{ Sha256 = $p[0]; Size = [int64]$p[1]; Rel = $p[2] } }
    })
    return $script:FileList
}

# Returns the files of the list that are missing or damaged. $files: entries of the list.
function Get-BadFiles($files) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    foreach ($e in $files) {
        $i = New-Object IO.FileInfo (Join-Path $Root ($e.Rel -replace '/', '\'))
        if (-not $i.Exists) { "$($e.Rel)  (missing)"; continue }
        if ($i.Length -eq $e.Size) {
            $s = $i.OpenRead()
            try { $h = [BitConverter]::ToString($sha.ComputeHash($s)) -replace '-', '' } finally { $s.Dispose() }
            if ($h -eq $e.Sha256) { continue }
        }
        "$($e.Rel)  (damaged)"
    }
}

function Get-RepairText($bad) {
    $bad = @($bad)
    $names = ($bad | Select-Object -First 6 | ForEach-Object { '    ' + $_ }) -join "`n"
    if ($bad.Count -gt 6) { $names += "`n    ... and $($bad.Count - 6) more" }
    return ("These files of the folder are missing or damaged:`n`n$names`n`n" +
        "Run INSTALL.bat again (it needs the internet) and choose the same place: $(Split-Path $Root -Parent)`nIt downloads only what is missing.")
}

# The installation files of one part: all there and undamaged? Returns their full paths, or stops.
function Get-OfflineFiles([string]$name) {
    $files = @(Get-FileList | Where-Object { $_.Rel.StartsWith("offline/$name/") })
    if ($files.Count -eq 0) { Stop-Friendly (Get-RepairText @("offline/$name  (missing)")) }
    Say '  Checking the installation files ...'
    $bad = @(Get-BadFiles $files)
    if ($bad.Count) { Stop-Friendly (Get-RepairText $bad) }
    return @($files | ForEach-Object { Join-Path $Root ($_.Rel -replace '/', '\') })
}

# The program files (everything that is not an installation file). About one second.
function Test-ProgramFiles {
    $files = @(Get-FileList | Where-Object { -not $_.Rel.StartsWith('offline/') })
    if ($files.Count -eq 0) { $bad = @('offline/files.txt  (missing)') } else { $bad = @(Get-BadFiles $files) }
    if ($bad.Count -eq 0) { return $true }
    Say ('  Missing or damaged: ' + ($bad -join ', ')) 'Yellow'
    Show-Error (Get-RepairText $bad)
    return $false
}

# Puts a big file in its place without using the space twice (falls back to a copy, for example on a USB stick).
function Copy-Linked([string]$from, [string]$to) {
    New-Item -ItemType Directory -Force -Path (Split-Path $to -Parent) | Out-Null
    if (Test-Path -LiteralPath $to) { Remove-Item -LiteralPath $to -Force }
    try { New-Item -ItemType HardLink -Path $to -Value $from -ErrorAction Stop | Out-Null }
    catch { Copy-Item -LiteralPath $from -Destination $to }
}

# ---- Python 3.10: unpacked into tools\python, nothing is registered in Windows
function Install-Python {
    Say-Step 'Python 3.10'
    if ((Test-Path -LiteralPath $Py) -and ((Get-PythonVersion $Py) -eq '3.10')) { Say-Good 'Python is already installed'; return }
    $file = @(Get-OfflineFiles 'python')[0]
    if (Test-Path -LiteralPath $PyDir) { Remove-Item -LiteralPath $PyDir -Recurse -Force }
    Say '  Unpacking Python into tools\python ...'
    if ((Invoke-Logged $Tar @('-xf', $file, '-C', $Tools)) -ne 0) { Stop-Friendly 'Could not unpack Python. Is the disk full?' }
    Say-Good 'Python installed in tools\python'
}

# ---- PyTorch + other packages, from the files in offline\packages
function Install-Wheels([string]$name) {
    $files = @(Get-OfflineFiles $name | ForEach-Object { '.\' + $_.Substring($Root.Length + 1) })
    $rc = Invoke-Live $Py (@('-m', 'pip', 'install', '--no-index', '--no-deps', '--no-input') + $files)
    if ($rc -ne 0) { Stop-Friendly 'Installing the packages failed. Is the disk full? The details are in the black window.' }
}

function Install-Packages {
    Say-Step 'PyTorch and other Python packages'
    if (Test-Packages) { Say-Good 'all packages are installed'; return }
    Say '  This is the longest step (a few minutes).' 'Yellow'
    Install-Wheels 'packages'
    $rc = Invoke-Logged $Py @('-c', "import torch; print('PyTorch', torch.__version__, '- graphics card (CUDA) available:', torch.cuda.is_available())")
    if ($rc -ne 0) { Stop-Friendly 'PyTorch was installed but does not start. The details are in the black window.' }
    Say-Good 'packages installed'
}

function Test-Packages { return ((Test-Requirements 'requirements.txt') -and (Test-Path -LiteralPath (Join-Path $PyDir 'msvcp140.dll'))) }

# ---- filterpy: only the OC-SORT tracker of the comparison uses it
function Install-Filterpy {
    Say-Step 'filterpy (for the comparison of the trackers)'
    Install-Wheels 'filterpy'
    Say-Good 'filterpy installed'
}

# ---- ffmpeg
function Test-Ffmpeg { return ((Test-Path -LiteralPath (Join-Path $FfmpegDir 'ffmpeg.exe')) -and (Test-Path -LiteralPath (Join-Path $FfmpegDir 'ffprobe.exe'))) }

function Install-Ffmpeg {
    Say-Step 'ffmpeg (video tool)'
    if (Test-Ffmpeg) { Say-Good 'ffmpeg is already installed'; return }
    $zip = @(Get-OfflineFiles 'ffmpeg')[0]
    $tmp = Join-Path $Downloads 'ffmpeg_unpacked'
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $tmp, $FfmpegDir | Out-Null
    if ((Invoke-Logged $Tar @('-xf', $zip, '-C', $tmp)) -ne 0) { Stop-Friendly 'Could not unpack ffmpeg. Is the disk full?' }
    foreach ($e in 'ffmpeg.exe', 'ffprobe.exe') {
        Get-ChildItem -LiteralPath $tmp -Recurse -Filter $e | Select-Object -First 1 | Move-Item -Destination $FfmpegDir -Force
    }
    Say-Good 'ffmpeg installed in tools\ffmpeg'
}

# ---- Model files
function Install-Weights {
    Say-Step 'Model files (445 MB)'
    [void](Get-OfflineFiles 'weights')
    foreach ($w in Get-WeightList) { Copy-Linked (Join-Path $Offline "weights\$($w.Asset)") $w.Path }
    Say-Good 'all 5 model files are ready'
}

# ---- Optional evaluation toolkit (public code from the paper's authors)
function Install-Toolkit {
    Say-Step 'Evaluation toolkit'
    if (Test-Path -LiteralPath $ToolkitOk) { Say-Good 'the evaluation toolkit is ready'; return }
    $zip = @(Get-OfflineFiles 'toolkit')[0]
    New-Item -ItemType Directory -Force -Path $EvalDir | Out-Null
    Say '  Unpacking (about 8,900 small files) ...'
    if ((Invoke-Logged $Tar @('-xf', $zip, '-C', $EvalDir)) -ne 0) { Stop-Friendly 'Could not unpack the evaluation toolkit. Is the disk full?' }
    Set-Content -LiteralPath $ToolkitOk -Encoding ASCII -Value "unpacked on $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
    Say-Good 'evaluation toolkit installed'
}

# ---- Claude Code (optional AI assistant), with a private Git that it uses for its commands
function Find-Claude {
    foreach ($f in $ClaudeExe, $GitBash) { if (-not (Test-Path -LiteralPath $f)) { return $null } }
    return $ClaudeExe
}

function Install-Claude {
    Say-Step 'Claude Code'
    if (Find-Claude) { Say-Good 'Claude Code is already installed'; return }
    $files = Get-OfflineFiles 'claude'
    Say '  Unpacking Git into tools\git ...'
    $git = $files | Where-Object { $_ -like '*PortableGit*' } | Select-Object -First 1
    $p = Start-Process -FilePath $git -ArgumentList @('-y', ('-o"' + (Join-Path $Tools 'git') + '"')) -Wait -PassThru -WindowStyle Hidden
    if (-not (Test-Path -LiteralPath $GitBash)) { Stop-Friendly "Could not unpack Git (code $($p.ExitCode)). Is the disk full?" }
    Copy-Linked ($files | Where-Object { $_ -like '*claude.exe' } | Select-Object -First 1) $ClaudeExe
    Say-Good 'Claude Code installed in tools\claude'
}

# Returns for example '3.10' (no double quotes in the code: Windows PowerShell 5.1 would drop them).
function Get-PythonVersion([string]$exe) {
    return (Get-ProgramOutput $exe @('-c', "import sys; print('%d.%d' % sys.version_info[:2])"))
}

# Are all packages of this list installed in .venv, in the right versions? (fast: nothing is loaded)
function Test-Requirements([string]$file) {
    return ($null -ne (Get-ProgramOutput $Py @((Join-Path $Root 'setup\check_packages.py'), (Join-Path $Root $file))))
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
        What = 'Runs the program. A private copy, only inside this folder.'
        Test = { (Test-Path -LiteralPath $Py) -and ((Get-PythonVersion $Py) -eq '3.10') }; Install = { Install-Python } }
    [pscustomobject]@{ Id = 'packages'; Name = 'PyTorch and the Python packages'; Required = $true; Needs = @('python')
        What = 'The AI library, the other packages and the Microsoft Visual C++ files. The longest step.'
        Test = { Test-Packages }; Install = { Install-Packages } }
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
        What = 'An AI assistant that can explain this project. Needs a Claude account and the internet.'
        Test = { $null -ne (Find-Claude) }; Install = { Install-Claude } }
)
$Tracking = @('python', 'packages', 'ffmpeg', 'weights')
$Actions = @{
    track       = @{ Title = 'Track Drones in a Video'; Needs = $Tracking }
    results     = @{ Title = 'Open Results Folder'; Needs = @() }
    install     = @{ Title = 'Install Dependencies'; Needs = @() }
    claude      = @{ Title = 'Open Claude Code'; Needs = @('claude') }
    mmuav       = @{ Title = 'Run MMA-SORT'; Needs = $Tracking }
    systems     = @{ Title = 'Run with Selected Systems'; Needs = $Tracking }
    experiments = @{ Title = 'Repeat the Experiments'; Needs = $Tracking + @('toolkit', 'filterpy') }
    score       = @{ Title = 'Score Results'; Needs = @('python', 'packages', 'toolkit') }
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
        if (Ask-OkCancel ("These will be installed:`n`n$list`n`nEverything comes from the files in this folder. The first time this takes about 5-10 minutes and needs about 7 GB of disk space.`nThe progress is shown in the black window.`n`nStart now?")) { break }
    }
    Install-Chosen $chosen
}

function Install-Chosen($chosen) {
    try {
        $free = [math]::Round((New-Object System.IO.DriveInfo ($Root.Substring(0, 1))).AvailableFreeSpace / 1GB, 1)
        Say "  Free disk space: $free GB"
        if ($chosen.Id -contains 'packages' -and -not (Test-Part (Get-Part 'packages')) -and $free -lt 7) {
            if (-not (Ask-YesNo "There is only $free GB of free disk space, and about 7 GB are needed.`n`nContinue anyway?" $true)) { return }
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
    $env:CLAUDE_CODE_GIT_BASH_PATH = $GitBash
    $env:DISABLE_AUTOUPDATER = '1'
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
            if ($choice -notin 'results', 'claude' -and -not (Test-ProgramFiles)) { continue }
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
