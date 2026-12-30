<# :
@echo off
rem ======================================================================
rem  INSTALL.bat - makes the portable version. Just double-click it.
rem
rem  It asks where to put the folder "mmuav_portable", downloads the newest
rem  version of the project into it, and lets the project download the
rem  installation files of everything it can use. This is the only step
rem  that needs the internet. Then open START.bat in that folder.
rem
rem  Start it again to update or repair the folder. Your results stay.
rem
rem  Optional:  INSTALL.bat [branch] [place]     for example  INSTALL.bat main D:\
rem ======================================================================
setlocal
title Drone Tracker - portable version
set "DT_SELF=%~f0"
set "DT_BRANCH=%~1"
set "DT_PLACE=%~2"
rem A PowerShell 7 setting can confuse Windows PowerShell 5.1, so clear it.
set "PSModulePath="
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -STA -Command "Invoke-Expression ([IO.File]::ReadAllText($env:DT_SELF))"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" if "%~2"=="" pause
exit /b %RC%
#>

# Everything below is PowerShell (Windows PowerShell 5.1, ASCII only).
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
Add-Type -AssemblyName System.Windows.Forms

$Project = 'ShlomiGanon/drones_tracker'
$Branch = $env:DT_BRANCH; if (-not $Branch) { $Branch = 'main' }
$Place = $env:DT_PLACE
$Ask = -not $Place
$Curl = Join-Path $env:SystemRoot 'System32\curl.exe'
$Tar = Join-Path $env:SystemRoot 'System32\tar.exe'

function Show-Box([string]$text, [string]$buttons = 'OK', [string]$icon = 'Information') {
    $owner = New-Object System.Windows.Forms.Form
    $owner.TopMost = $true
    try { return [string][System.Windows.Forms.MessageBox]::Show($owner, $text, 'Drone Tracker - portable version', $buttons, $icon) } finally { $owner.Dispose() }
}
function Stop-Install([string]$text) {
    Write-Host "`nThis did not work: $text" -ForegroundColor Red
    if ($Ask) { [void](Show-Box "This did not work:`n`n$text`n`nThe details are in the black window. You can start INSTALL.bat again and choose the same place: it continues where it stopped." 'OK' 'Error') }
    exit 1
}

# ---------------------------------------------------------------- 1. where?
if ($Ask) {
    if ((Show-Box "This makes the folder 'mmuav_portable' with everything the Drone Tracker needs.`n`nIt downloads about 4 GB and needs about 12 GB of free space. In the next window, choose where to put the folder, for example C:\ or D:\") -ne 'OK') { exit 0 }
    $d = New-Object System.Windows.Forms.FolderBrowserDialog
    $d.Description = "Where should the folder 'mmuav_portable' be made?"
    $owner = New-Object System.Windows.Forms.Form
    $owner.TopMost = $true
    if ($d.ShowDialog($owner) -ne [System.Windows.Forms.DialogResult]::OK) { Write-Host 'Cancelled. Nothing was changed.'; exit 0 }
    $Place = $d.SelectedPath
}
$Folder = Join-Path ([IO.Path]::GetFullPath($Place)) 'mmuav_portable'
if ($Folder -match '[^\x21-\x7E]' -or $Folder -match '(?i)rgb') { Stop-Install "The path must have no spaces, only English letters, and not the letters 'rgb':`n$Folder" }
Write-Host "Folder: $Folder"
New-Item -ItemType Directory -Force -Path $Folder | Out-Null

# ---------------------------------------------------------------- 2. the newest version of the project
Write-Host "`n=== The project: newest version of the branch '$Branch' ===" -ForegroundColor Cyan
$refs = (& $Curl -sL --fail --retry 3 "https://github.com/$Project.git/info/refs?service=git-upload-pack") -join "`n"
if ($LASTEXITCODE -ne 0) { Stop-Install 'GitHub could not be reached. Please check your internet connection.' }
if ($refs -notmatch ('([0-9a-f]{40}) refs/heads/' + [regex]::Escape($Branch) + '(\n|$)')) { Stop-Install "The project has no branch '$Branch'." }
$commit = $Matches[1]
Write-Host "commit $commit"
$zip = Join-Path $Folder 'project.zip'
& $Curl -L --fail --retry 3 --progress-bar -o $zip "https://codeload.github.com/$Project/zip/$commit"
if ($LASTEXITCODE -ne 0) { Stop-Install 'The project could not be downloaded from GitHub.' }
$new = @(& $Tar -tf $zip | ForEach-Object { $_.Substring($_.IndexOf('/') + 1) } | Where-Object { $_ -and -not $_.EndsWith('/') })
if ($LASTEXITCODE -ne 0 -or $new -notcontains 'setup/download.ps1') { Stop-Install "The downloaded project is damaged, or the branch '$Branch' cannot be used for the portable version." }
# Files that an older version had and this one does not. Nothing else is deleted.
$list = Join-Path $Folder 'version_files.txt'
if (Test-Path -LiteralPath $list) {
    $keep = New-Object 'System.Collections.Generic.HashSet[string]' (, [string[]]$new)
    foreach ($f in [IO.File]::ReadAllLines($list)) { if (-not $keep.Contains($f)) { Remove-Item -LiteralPath (Join-Path $Folder $f) -Force -ErrorAction SilentlyContinue } }
}
& $Tar -xf $zip -C $Folder --strip-components=1
if ($LASTEXITCODE -ne 0) { Stop-Install 'The project could not be unpacked. Is the disk full, or is the program still open?' }
Remove-Item -LiteralPath $zip -Force
[IO.File]::WriteAllLines($list, [string[]]$new)
Set-Content -LiteralPath (Join-Path $Folder 'version.txt') -Encoding ASCII -Value "commit $commit", "branch $Branch", "downloaded $(Get-Date -Format 'yyyy-MM-dd HH:mm')"

# ---------------------------------------------------------------- 3. its download step, for all dependencies
Write-Host "`n=== The installation files ===" -ForegroundColor Cyan
$env:DT_FOLDER = $Folder
& (Join-Path $PSHOME 'powershell.exe') -NoProfile -ExecutionPolicy Bypass -Command '$Root = $env:DT_FOLDER; Invoke-Expression ([IO.File]::ReadAllText((Join-Path $Root ''setup\download.ps1'')))'
if ($LASTEXITCODE -ne 0) { Stop-Install 'Some installation files could not be downloaded. The black window shows which ones.' }

Write-Host "`nFinished. From now on no internet is needed. Open $Folder\START.bat" -ForegroundColor Green
if ($Ask -and (Show-Box "Everything is in the folder:`n`n    $Folder`n`nFrom now on no internet is needed. Open START.bat in that folder, and click 'Install Dependencies' the first time.`n`nOpen it now?" 'YesNo') -eq 'Yes') {
    Start-Process -FilePath (Join-Path $Folder 'START.bat') -WorkingDirectory $Folder
}
exit 0
