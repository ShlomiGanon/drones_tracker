# install.ps1 - MM-UAV portable installer (called by ..\INSTALL.bat). Windows PowerShell 5.1, ASCII only.
#
#   INSTALL.bat [<parent folder>] [-ClaudeCode ask|yes|no] [-WithEvaluation | -NoEvaluation] [-CopyInput ask|yes|no]
#
#   <parent folder>   skip the folder picker; the package goes to <parent folder>\mmuav_portable
#   -ClaudeCode       install Claude Code (CLI) after PREFLIGHT passes (default: ask, dialog default No)
#   -WithEvaluation   also install the authors' evaluation toolkit (default: ask, dialog default No)
#   -CopyInput        copy the master's data\input (default: ask, dialog default Yes)
#   -ForceMiniconda   accepted for compatibility; has no effect (the private Miniconda is always used)
#   -CodeSource       test switch: auto (default) | github | codeload | fork | bundle
#
# Everything public is downloaded and SHA-verified (install\external_tools.lock). The master is only read,
# except that the install log is copied to <master>\logs\ at the end.
[CmdletBinding()]
param(
    [Parameter(Position = 0)][string]$Target = "",
    [ValidateSet("ask", "yes", "no")][string]$ClaudeCode = "ask",
    [switch]$WithEvaluation,
    [switch]$NoEvaluation,
    [ValidateSet("ask", "yes", "no")][string]$CopyInput = "ask",
    [switch]$ForceMiniconda,
    [ValidateSet("auto", "github", "codeload", "fork", "bundle")][string]$CodeSource = "auto"
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$script:T0 = Get-Date
$script:Master = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path.TrimEnd("\")
$script:Inst = Join-Path $script:Master "install"
$script:Interactive = [string]::IsNullOrEmpty($Target)
$script:LogFile = $null
$script:Pending = New-Object System.Collections.Generic.List[string]
$script:Warnings = New-Object System.Collections.Generic.List[string]
$script:Downloaded = [int64]0
$script:LastOutput = New-Object System.Collections.Generic.List[string]

# Files on a network share may carry a "downloaded" mark; clear it on our own files (harmless if none).
try { Get-ChildItem -LiteralPath $script:Inst -Recurse -File -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue } catch { }

Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class MmuavDisk {
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    public static extern bool GetDiskFreeSpaceEx(string dir, out ulong freeForUser, out ulong total, out ulong totalFree);
}
"@

# ------------------------------------------------------------------ logging and dialogs
function Log([string]$msg, [string]$color = "") {
    $line = "{0}  {1}" -f (Get-Date -Format "HH:mm:ss"), $msg
    if ($color) { Write-Host $msg -ForegroundColor $color } else { Write-Host $msg }
    if ($script:LogFile) { Add-Content -LiteralPath $script:LogFile -Value $line -Encoding UTF8 }
    else { $script:Pending.Add($line) }
}
function Step([string]$msg) { Log ""; Log "=== $msg ===" "Cyan" }
function Warn([string]$msg) { $script:Warnings.Add($msg); Log "WARNING: $msg" "Yellow" }

function Show-Box([string]$text, [string]$title, [string]$buttons = "OK", [string]$icon = "Information", [string]$default = "Button1") {
    $owner = New-Object System.Windows.Forms.Form
    $owner.TopMost = $true
    try {
        return [System.Windows.Forms.MessageBox]::Show($owner, $text, $title,
            [System.Windows.Forms.MessageBoxButtons]::$buttons, [System.Windows.Forms.MessageBoxIcon]::$icon,
            [System.Windows.Forms.MessageBoxDefaultButton]::$default)
    } finally { $owner.Dispose() }
}
function Ask-YesNo([string]$text, [bool]$defaultYes) {
    $d = "Button2"; if ($defaultYes) { $d = "Button1" }
    $r = Show-Box $text "MM-UAV install" "YesNo" "Question" $d
    $ans = ($r -eq [System.Windows.Forms.DialogResult]::Yes)
    Log ("Question: {0} -> {1}" -f ($text -replace "`r?`n", " "), $(if ($ans) { "Yes" } else { "No" }))
    return $ans
}

function Save-LogToMaster {
    if (-not $script:LogFile -or -not (Test-Path -LiteralPath $script:LogFile)) { return }
    try {
        $dir = Join-Path $script:Master "logs"
        if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
        $name = "install_{0}_{1}.txt" -f $env:COMPUTERNAME, $script:T0.ToString("yyyyMMdd_HHmmss")
        Copy-Item -LiteralPath $script:LogFile -Destination (Join-Path $dir $name) -Force
        Write-Host "Log copied to $(Join-Path $dir $name)"
    } catch { Write-Host "Could not copy the log to the master: $($_.Exception.Message)" -ForegroundColor Yellow }
}

function Fail([string]$msg) {
    Log ""
    Log "INSTALL FAILED: $msg" "Red"
    $where = $(if ($script:LogFile) { $script:LogFile } else { "(no install folder yet)" })
    Log "Log: $where" "Red"
    Save-LogToMaster
    if ($script:Interactive) { [void](Show-Box "INSTALL FAILED:`n`n$msg`n`nLog: $where" "MM-UAV install" "OK" "Error") }
    exit 1
}

# Run a native program; stream its output to the console and the log. Returns the exit code.
function Invoke-Logged([string]$exe, [string[]]$arguments, [string]$workdir = "") {
    $script:LastOutput.Clear()
    Log ("> {0} {1}" -f $exe, ($arguments -join " "))
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    if ($workdir) { Push-Location -LiteralPath $workdir; [Environment]::CurrentDirectory = $workdir }
    try {
        & $exe @arguments 2>&1 | ForEach-Object {
            $l = "$_"
            $script:LastOutput.Add($l)
            Write-Host "    $l"
            if ($script:LogFile) { Add-Content -LiteralPath $script:LogFile -Value "    $l" -Encoding UTF8 }
        }
        $rc = $LASTEXITCODE
    } finally {
        if ($workdir) { Pop-Location; [Environment]::CurrentDirectory = (Get-Location -PSProvider FileSystem).ProviderPath }
        $ErrorActionPreference = $old
    }
    if ($null -eq $rc) { $rc = 0 }
    return $rc
}

function Get-FreeBytes([string]$path) {
    $p = $path
    while ($p -and -not (Test-Path -LiteralPath $p)) { $p = Split-Path $p -Parent }
    $free = [uint64]0; $tot = [uint64]0; $tf = [uint64]0
    if ($p -and [MmuavDisk]::GetDiskFreeSpaceEx($p, [ref]$free, [ref]$tot, [ref]$tf)) { return [int64]$free }
    return [int64]-1
}
function Get-FolderBytes([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) { return [int64]0 }
    $s = (Get-ChildItem -LiteralPath $path -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
    if ($null -eq $s) { return [int64]0 } else { return [int64]$s }
}
function Fmt([int64]$b) { if ($b -ge 1GB) { "{0:N2} GB" -f ($b / 1GB) } else { "{0:N1} MB" -f ($b / 1MB) } }

# ------------------------------------------------------------------ lock file
function Read-Lock([string]$file) {
    $lock = @{}; $sec = $null
    foreach ($raw in Get-Content -LiteralPath $file) {
        $line = $raw.Trim()
        if (-not $line -or $line.StartsWith("#")) { continue }
        if ($line -match '^\[(.+)\]$') { $sec = $Matches[1]; $lock[$sec] = @{}; continue }
        if ($sec -and $line -match '^([^=]+?)\s*=\s*(.*)$') { $lock[$sec][$Matches[1].Trim()] = $Matches[2].Trim() }
    }
    return $lock
}

function Get-Verified([hashtable]$t, [string]$destDir) {
    $file = Join-Path $destDir $t.file
    foreach ($url in @($t.url, $t.fallback)) {
        if (-not $url) { continue }
        Log "Downloading $($t.file) ($(Fmt ([int64]$t.size))) from $url"
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file -Force }
        $rc = Invoke-Logged "curl.exe" @("-fL", "-sS", "--retry", "3", "--retry-delay", "5", "-o", $file, $url)
        if ($rc -ne 0 -or -not (Test-Path -LiteralPath $file)) { Warn "download failed (curl exit $rc): $url"; continue }
        $hash = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLower()
        if ($hash -ne $t.sha256.ToLower()) {
            Remove-Item -LiteralPath $file -Force
            Warn "SHA256 MISMATCH for $url : got $hash, expected $($t.sha256)"
            continue
        }
        $script:Downloaded += (Get-Item -LiteralPath $file).Length
        Log "  SHA256 OK ($hash)"
        return $file
    }
    Fail "could not download $($t.file) with the expected SHA256 from any source (see warnings above). Check the internet connection or update install\external_tools.lock."
}

# ------------------------------------------------------------------ git blob verification
function Test-Sha1List([string]$root, [string]$listFile) {
    $sha = [System.Security.Cryptography.SHA1]::Create()
    $bad = New-Object System.Collections.Generic.List[string]
    $n = 0
    foreach ($line in Get-Content -LiteralPath $listFile -Encoding UTF8) {
        if (-not $line) { continue }
        $i = $line.IndexOf(" ")
        $want = $line.Substring(0, $i); $rel = $line.Substring($i + 1)
        $f = Join-Path $root ($rel -replace "/", "\")
        $n++
        if (-not (Test-Path -LiteralPath $f -PathType Leaf)) { $bad.Add("missing $rel"); continue }
        $bytes = [System.IO.File]::ReadAllBytes($f)
        $hdr = [System.Text.Encoding]::ASCII.GetBytes("blob $($bytes.Length)`0")
        [void]$sha.TransformBlock($hdr, 0, $hdr.Length, $null, 0)
        [void]$sha.TransformFinalBlock($bytes, 0, $bytes.Length)
        $got = ([System.BitConverter]::ToString($sha.Hash) -replace "-", "").ToLower()
        $sha.Initialize()
        if ($got -ne $want) { $bad.Add("changed $rel") }
    }
    return @{ Count = $n; Bad = $bad }
}

# Weights: checksums.txt lines are "<sha256> <size> weights/<...>". The path is relative to a folder that contains
# weights\ - the master root (<master>\weights\) or the install's repo\ (<install>\repo\weights\).
function Test-Weights([string]$base, [string]$checksums) {
    $n = 0
    foreach ($line in Get-Content -LiteralPath $checksums) {
        if (-not $line -or $line.StartsWith("#")) { continue }
        $parts = $line -split "\s+", 3
        $wf = Join-Path $base ($parts[2] -replace "/", "\")
        if (-not (Test-Path -LiteralPath $wf)) { Fail "weight file missing: $wf" }
        $len = (Get-Item -LiteralPath $wf).Length
        if ($len -ne [int64]$parts[1]) { Fail "weight file has the wrong size ($len, expected $($parts[1])): $wf" }
        $h = (Get-FileHash -LiteralPath $wf -Algorithm SHA256).Hash.ToLower()
        if ($h -ne $parts[0].ToLower()) { Fail "weight file damaged (SHA256 mismatch): $wf" }
        Log "  SHA256 + size OK  $wf"
        $n++
    }
    if ($n -ne 5) { Fail "expected 5 weight files in $checksums, found $n" }
}

function Clear-Dir([string]$d) {
    if (Test-Path -LiteralPath $d) { Remove-Item -LiteralPath $d -Recurse -Force }
    New-Item -ItemType Directory -Path $d | Out-Null
}

function Get-UpstreamCode([string]$name, [hashtable]$r, [string]$dest) {
    $git = $script:GitExe
    $sources = @("github", "codeload", "fork", "bundle")
    if ($CodeSource -ne "auto") { $sources = @($CodeSource) }
    $verify = Join-Path $script:Master $r.verify
    foreach ($src in $sources) {
        Clear-Dir $dest
        $ok = $false
        Log "--- $name from $src"
        try {
            switch ($src) {
                { $_ -in "github", "fork" } {
                    $url = $(if ($src -eq "github") { $r.github } else { $r.fork })
                    if (-not $url) { Log "  (no $src URL in the lock file - skipped)"; continue }
                    $g = @("-c", "core.autocrlf=false", "-C", $dest)
                    if ((Invoke-Logged $git ($g + @("init", "-q"))) -ne 0) { throw "git init failed" }
                    [void](Invoke-Logged $git ($g + @("config", "core.autocrlf", "false")))
                    [void](Invoke-Logged $git ($g + @("remote", "add", "origin", $url)))
                    if ($r.exclude) {
                        [void](Invoke-Logged $git ($g + @("sparse-checkout", "set", "--no-cone", "/*", "!/$($r.exclude)/")))
                    }
                    if ((Invoke-Logged $git ($g + @("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", $r.commit))) -ne 0) { throw "git fetch failed" }
                    if ((Invoke-Logged $git ($g + @("checkout", "-q", "--detach", "FETCH_HEAD"))) -ne 0) { throw "git checkout failed" }
                    $ok = $true
                }
                "codeload" {
                    $zip = Join-Path $script:Dl "$name.zip"
                    $rc = Invoke-Logged "curl.exe" @("-fL", "-sS", "--retry", "3", "-o", $zip, $r.codeload)
                    if ($rc -ne 0) { throw "codeload download failed" }
                    $script:Downloaded += (Get-Item -LiteralPath $zip).Length
                    $tmp = Join-Path $script:Dl "x_$name"; Clear-Dir $tmp
                    $targs = @("-xf", $zip, "-C", $tmp)
                    if ($r.exclude) { $targs += @("--exclude", "*/$($r.exclude)/*") }
                    if ((Invoke-Logged "tar.exe" $targs) -ne 0) { throw "zip extraction failed" }
                    $top = Get-ChildItem -LiteralPath $tmp -Directory | Select-Object -First 1
                    Get-ChildItem -LiteralPath $top.FullName -Force | Move-Item -Destination $dest
                    Remove-Item -LiteralPath $tmp -Recurse -Force; Remove-Item -LiteralPath $zip -Force
                    $ok = $true
                }
                "bundle" {
                    $b = Join-Path $script:Master $r.bundle
                    if (-not (Test-Path -LiteralPath $b)) { Log "  (bundle not found: $b)"; continue }
                    $g = @("-c", "core.autocrlf=false", "-C", $dest)
                    [void](Invoke-Logged $git ($g + @("init", "-q")))
                    [void](Invoke-Logged $git ($g + @("config", "core.autocrlf", "false")))
                    if ((Invoke-Logged $git ($g + @("fetch", "-q", $b, "snapshot"))) -ne 0) { throw "git fetch from bundle failed" }
                    if ((Invoke-Logged $git ($g + @("checkout", "-q", "--detach", "FETCH_HEAD"))) -ne 0) { throw "checkout from bundle failed" }
                    $ok = $true
                }
            }
        } catch { Warn "$name from ${src}: $($_.Exception.Message)" }
        if (-not $ok) { continue }
        $v = Test-Sha1List $dest $verify
        if ($v.Bad.Count -eq 0) { Log "  verified: $($v.Count) files identical to $($r.commit) (source: $src)" "Green"; return $src }
        Warn ("$name from ${src}: {0} of {1} files differ, e.g. {2}" -f $v.Bad.Count, $v.Count, (($v.Bad | Select-Object -First 3) -join "; "))
    }
    Fail "could not obtain the authors' $name code at commit $($r.commit) from any source."
}

# ================================================================== 1. target folder
Step "MM-UAV portable install"
Log "Master: $script:Master"
Log ("Windows PowerShell {0}, user {1}, computer {2}" -f $PSVersionTable.PSVersion, $env:USERNAME, $env:COMPUTERNAME)
if ($ForceMiniconda) { Log "-ForceMiniconda: no effect (the private Miniconda is always used)" }

if (-not $Target) {
    $dlg = New-Object System.Windows.Forms.FolderBrowserDialog
    $dlg.Description = "Choose install folder (a folder 'mmuav_portable' will be created inside it)"
    $dlg.SelectedPath = "C:\"
    $dlg.ShowNewFolderButton = $true
    $owner = New-Object System.Windows.Forms.Form; $owner.TopMost = $true
    $res = $dlg.ShowDialog($owner); $owner.Dispose()
    if ($res -ne [System.Windows.Forms.DialogResult]::OK) { Log "Cancelled: no folder chosen. Nothing was installed."; exit 3 }
    $Target = $dlg.SelectedPath
}
$Target = [System.IO.Path]::GetFullPath($Target)
$script:Pkg = Join-Path $Target.TrimEnd("\") "mmuav_portable"
Log "Install folder: $script:Pkg"

if ($script:Pkg -match '[^\x20-\x7E]') { Fail "the install path must be ASCII-only: $script:Pkg" }
if ($script:Pkg -match ' ') { Fail "the install path must not contain spaces: $script:Pkg" }
if ($script:Pkg -match '(?i)rgb') { Fail "the install path must not contain 'rgb' (the authors' code replaces every 'rgb' in a path): $script:Pkg" }
$mFull = $script:Master.ToLower() + "\"; $pFull = $script:Pkg.ToLower() + "\"
if ($pFull.StartsWith($mFull) -or $mFull.StartsWith($pFull)) { Fail "the install folder must not be inside the master (or contain it): $script:Pkg" }
$isNet = $script:Pkg.StartsWith("\\")
if (-not $isNet) {
    $di = New-Object System.IO.DriveInfo ($script:Pkg.Substring(0, 1))
    if (-not $di.IsReady) { Fail "drive $($di.Name) is not ready" }
    $isNet = ($di.DriveType -eq [System.IO.DriveType]::Network)
}
if ($isNet) {
    if ($script:Interactive) {
        if (-not (Ask-YesNo "The chosen folder is on a NETWORK drive.`nInstalling and running there is slow and may exceed your quota.`n`nContinue anyway?" $false)) { Fail "cancelled: network drive chosen" }
    } else { Warn "the install folder is on a network drive (slow)" }
}
$need = [int64]15GB
$free = Get-FreeBytes $Target
Log ("Free space at the target: {0} (needed: {1})" -f (Fmt $free), (Fmt $need))
if ($free -ge 0 -and $free -lt $need) { Fail ("not enough free space at {0}: {1} free, {2} needed" -f $Target, (Fmt $free), (Fmt $need)) }
if (Test-Path -LiteralPath $script:Pkg) {
    if (Get-ChildItem -LiteralPath $script:Pkg -Force | Select-Object -First 1) {
        Fail "$script:Pkg already exists and is not empty. Run SAVE_RESULTS.bat there first if needed, then delete it or choose another folder."
    }
}
New-Item -ItemType Directory -Force -Path $script:Pkg | Out-Null
$script:LogFile = Join-Path $script:Pkg "install_log.txt"
Set-Content -LiteralPath $script:LogFile -Value $script:Pending -Encoding UTF8
$script:Tools = Join-Path $script:Pkg "tools"
$script:Dl = Join-Path $script:Tools "downloads"
$script:Cache = Join-Path $script:Pkg "cache"
New-Item -ItemType Directory -Force -Path $script:Tools, $script:Dl, (Join-Path $script:Cache "pip"), (Join-Path $script:Cache "conda_pkgs") | Out-Null

# Answers needed later (asked now so the long part can run unattended).
$wantEval = $false
if ($WithEvaluation) { $wantEval = $true } elseif ($NoEvaluation) { $wantEval = $false }
else { $wantEval = Ask-YesNo "Install evaluation toolkit? (~50 MB, only for scoring against ground truth)" $false }
$inputDir = Join-Path $script:Master "data\input"
$inputBytes = Get-FolderBytes $inputDir
$wantInput = $false
if ($CopyInput -eq "yes") { $wantInput = $true } elseif ($CopyInput -eq "no") { $wantInput = $false }
else { $wantInput = Ask-YesNo ("Copy the master's data\input to the install folder?`n{0} ({1})" -f $inputDir, (Fmt $inputBytes)) $true }
Log ("Options: evaluation toolkit={0}, copy data\input={1}, Claude Code={2}, code source={3}" -f $wantEval, $wantInput, $ClaudeCode, $CodeSource)

$lock = Read-Lock (Join-Path $script:Inst "external_tools.lock")

# ================================================================== 2. tools
Step "Tools: Miniconda, ffmpeg, Git (pinned, SHA256-verified)"
$mc = Join-Path $script:Tools "miniconda3"
$f = Get-Verified $lock["miniconda"] $script:Dl
Log "Installing Miniconda silently into $mc (takes a few minutes)"
$p = Start-Process -FilePath $f -ArgumentList @("/InstallationType=JustMe", "/RegisterPython=0", "/AddToPath=0", "/NoShortcuts=1", "/NoRegistry=1", "/S", "/D=$mc") -Wait -PassThru
$condaExe = Join-Path $mc "Scripts\conda.exe"
if (-not (Test-Path -LiteralPath $condaExe)) { Fail "Miniconda installation failed (exit code $($p.ExitCode)); $condaExe not found" }
Remove-Item -LiteralPath $f -Force
Set-Content -LiteralPath (Join-Path $mc ".condarc") -Encoding ASCII -Value @(
    "# written by the MM-UAV installer: conda-forge only (no Anaconda defaults channel, no ToS prompt)",
    "channels:", "  - conda-forge", "auto_update_conda: false", "notify_outdated_conda: false")
Log "Miniconda OK: $condaExe"

$ffDir = Join-Path $script:Tools "ffmpeg"
$f = Get-Verified $lock["ffmpeg"] $script:Dl
$tmp = Join-Path $script:Dl "x_ffmpeg"; Clear-Dir $tmp
if ((Invoke-Logged "tar.exe" @("-xf", $f, "-C", $tmp)) -ne 0) { Fail "could not extract $f" }
New-Item -ItemType Directory -Force -Path $ffDir | Out-Null
foreach ($e in "ffmpeg.exe", "ffprobe.exe") {
    $src = Get-ChildItem -LiteralPath $tmp -Recurse -Filter $e | Select-Object -First 1
    if (-not $src) { Fail "$e not found in $f" }
    Move-Item -LiteralPath $src.FullName -Destination $ffDir
}
Remove-Item -LiteralPath $tmp -Recurse -Force; Remove-Item -LiteralPath $f -Force
if ((Invoke-Logged (Join-Path $ffDir "ffmpeg.exe") @("-hide_banner", "-version")) -ne 0) { Fail "ffmpeg does not run" }

$gitDir = Join-Path $script:Tools "git"
$f = Get-Verified $lock["git"] $script:Dl
Log "Extracting PortableGit into $gitDir"
$p = Start-Process -FilePath $f -ArgumentList @("-y", "-o$gitDir") -Wait -PassThru -WindowStyle Hidden
$script:GitExe = Join-Path $gitDir "cmd\git.exe"
if (-not (Test-Path -LiteralPath $script:GitExe)) { Fail "PortableGit extraction failed (exit $($p.ExitCode))" }
$post = Join-Path $gitDir "post-install.bat"
if (Test-Path -LiteralPath $post) {
    $p = Start-Process -FilePath "cmd.exe" -ArgumentList @("/d", "/c", $post) -WorkingDirectory $gitDir -Wait -PassThru -WindowStyle Hidden
    if (Test-Path -LiteralPath $post) { Warn "PortableGit post-install.bat did not complete (exit $($p.ExitCode))" } else { Log "PortableGit post-install done" }
}
Remove-Item -LiteralPath $f -Force
if ((Invoke-Logged $script:GitExe @("--version")) -ne 0) { Fail "git does not run" }
if (-not (Test-Path -LiteralPath (Join-Path $gitDir "bin\bash.exe"))) { Warn "bin\bash.exe missing in PortableGit" }

# Environment for every child process from here on (and the same in the launchers).
$envDir = Join-Path $mc "envs\mmuav"
$py = Join-Path $envDir "python.exe"
foreach ($v in "CONDA_PREFIX", "CONDA_DEFAULT_ENV", "CONDA_SHLVL", "CONDA_PYTHON_EXE", "CONDA_PROMPT_MODIFIER", "PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "PIP_REQUIRE_VIRTUALENV", "PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL", "PIP_CONFIG_FILE") {
    Remove-Item -Path "Env:$v" -ErrorAction SilentlyContinue
}
$env:CONDA_EXE = $condaExe
$env:CONDA_PKGS_DIRS = Join-Path $script:Cache "conda_pkgs"
$env:PIP_CACHE_DIR = Join-Path $script:Cache "pip"
$env:PIP_DISABLE_PIP_VERSION_CHECK = "1"
$env:PYTHONNOUSERSITE = "1"
$env:PATH = "$envDir;$envDir\Library\bin;$envDir\Scripts;$ffDir;$gitDir\cmd;$env:PATH"
Log "CONDA_EXE=$env:CONDA_EXE"
Log "PATH starts with: $envDir;...;$ffDir;$gitDir\cmd"

# ================================================================== 3. authors' code + overlay
Step "Authors' code at the pinned commits"
$repo = Join-Path $script:Pkg "repo"
$srcBench = Get-UpstreamCode "benchmark" $lock["repo_benchmark"] $repo
if (Test-Path -LiteralPath (Join-Path $repo ".git")) {
    # The tag marks the authors' original commit (used by scripts\check_package.py); a bundle snapshot is not that commit.
    if ($srcBench -in "github", "fork") { [void](Invoke-Logged $script:GitExe @("-C", $repo, "tag", "upstream-original")) }
    Add-Content -LiteralPath (Join-Path $repo ".git\info\exclude") -Encoding ASCII -Value @("/weights/", "/evaluation/", "/python_exe.txt", "__pycache__/", "*.pyc")
}
$srcEval = "not installed"
if ($wantEval) { $srcEval = Get-UpstreamCode "toolkit" $lock["repo_toolkit"] (Join-Path $repo "evaluation") }

Log "Copying our files (overlay) on top"
$ov = Join-Path $script:Master "overlay\repo"
$n = 0
foreach ($file in Get-ChildItem -LiteralPath $ov -Recurse -File -Force) {
    $rel = $file.FullName.Substring($ov.Length + 1)
    if ($rel -like "evaluation\*" -and -not $wantEval) { continue }
    $dst = Join-Path $repo $rel
    if (Test-Path -LiteralPath $dst) { Fail "overlay file would overwrite an authors' file: $rel" }
    $dd = Split-Path $dst -Parent
    if (-not (Test-Path -LiteralPath $dd)) { New-Item -ItemType Directory -Path $dd | Out-Null }
    Copy-Item -LiteralPath $file.FullName -Destination $dst
    $n++
}
Log "  $n overlay files copied"

# ================================================================== 4. docs, weights, data
Step "Docs, weights and data from the master"
$docsDst = Join-Path $script:Pkg "docs"
New-Item -ItemType Directory -Force -Path $docsDst | Out-Null
foreach ($item in Get-ChildItem -LiteralPath (Join-Path $script:Master "docs") -Force) {
    if ($item.Name -eq "archive") { continue }
    Copy-Item -LiteralPath $item.FullName -Destination $docsDst -Recurse -Force
}
Log "  docs copied ($(Fmt (Get-FolderBytes $docsDst)))"
$wSrc = Join-Path $script:Master "weights"
$wDst = Join-Path $repo "weights"
if (Test-Path -LiteralPath $wSrc) {
    Log "Copying weights from $wSrc to $wDst"
    $rc = Invoke-Logged "robocopy.exe" @($wSrc, $wDst, "/E", "/R:2", "/W:2", "/NP", "/NFL", "/NDL", "/NJH")
    if ($rc -ge 8) { Fail "copying the weights failed (robocopy $rc)" }
} else { Log "No weights in the master ($wSrc) - they will be downloaded" }
# Download every weight file that is still missing or has the wrong size (e.g. the master is a git clone).
$wl = $lock["weights"]
foreach ($line in Get-Content -LiteralPath (Join-Path $repo "checksums.txt")) {
    if (-not $line -or $line.StartsWith("#")) { continue }
    $parts = $line -split "\s+", 3
    $wf = Join-Path $repo ($parts[2] -replace "/", "\")
    if ((Test-Path -LiteralPath $wf) -and (Get-Item -LiteralPath $wf).Length -eq [int64]$parts[1]) { continue }
    if (-not $wl -or -not $wl.base_url -or $wl.base_url -match "OWNER/REPO") {
        Fail "weight file missing: $($parts[2]). Put the weights\ folder into the master, or set base_url in the [weights] section of install\external_tools.lock."
    }
    $asset = ($parts[2] -replace "^weights/", "") -replace "/", "__"
    $wd = Split-Path $wf -Parent
    if (-not (Test-Path -LiteralPath $wd)) { New-Item -ItemType Directory -Force -Path $wd | Out-Null }
    $t = @{ file = (Split-Path $wf -Leaf); size = $parts[1]; sha256 = $parts[0]; url = "$($wl.base_url.TrimEnd('/'))/$asset"; fallback = $(if ($wl.fallback) { "$($wl.fallback.TrimEnd('/'))/$asset" } else { "" }) }
    [void](Get-Verified $t $wd)
}
Test-Weights $repo (Join-Path $repo "checksums.txt")
foreach ($d in "data\input", "data\output", "data\work") { New-Item -ItemType Directory -Force -Path (Join-Path $script:Pkg $d) | Out-Null }
if ($wantInput) {
    Log "Copying data\input ($(Fmt $inputBytes))"
    $rc = Invoke-Logged "robocopy.exe" @($inputDir, (Join-Path $script:Pkg "data\input"), "/E", "/R:2", "/W:2", "/NP", "/NFL", "/NDL", "/NJH")
    if ($rc -ge 8) { Fail "copying data\input failed (robocopy $rc)" }
}

# ================================================================== 5. Python environment
Step "Python environment (conda-forge explicit list + hash-locked pip)"
$rc = Invoke-Logged $condaExe @("create", "-y", "-q", "-p", $envDir, "--file", (Join-Path $script:Inst $lock["python"]["conda_explicit"].Replace("install\", "")))
if ($rc -ne 0 -or -not (Test-Path -LiteralPath $py)) { Fail "creating the conda env failed (exit $rc)" }
[void](Invoke-Logged $py @("--version"))
[void](Invoke-Logged $py @((Join-Path $repo "scripts\detect_gpu.py")))
$build = (& $py (Join-Path $repo "scripts\detect_gpu.py") --variant).Trim()
if ($build -notin "cpu", "cu118", "cu121", "cu124", "cu128") { Fail "unknown torch build '$build'" }
Log "Torch build for this PC: $build"
$tdMap = @{}
foreach ($pair in ($lock["python"]["torchdeps_lock"] -split "\s+")) { $k, $v = $pair -split ":", 2; $tdMap[$k] = $v }
$torchLock = Join-Path $script:Inst ("torch_{0}.lock" -f $build)
$depsLock = Join-Path $script:Inst $tdMap[$build]
$commonLock = Join-Path $script:Inst "requirements_common.lock"
$pipArgs = @("-m", "pip", "install", "--no-deps", "--require-hashes", "--no-input", "--progress-bar", "off")
$rc = Invoke-Logged $py ($pipArgs + @("-r", $torchLock, "-r", $depsLock, "-r", $commonLock))
if ($rc -ne 0) {
    Warn "pip install failed (exit $rc); retrying the torch wheels from $($lock['python']['torch_fallback_host'])"
    $alt = Join-Path $script:Dl "torch_fallback.lock"
    (Get-Content -LiteralPath $torchLock) -replace "https://download\.pytorch\.org", $lock["python"]["torch_fallback_host"] | Set-Content -LiteralPath $alt -Encoding ASCII
    $rc = Invoke-Logged $py ($pipArgs + @("-r", $alt, "-r", $depsLock, "-r", $commonLock))
    if ($rc -ne 0) { Fail "pip install failed (exit $rc). A hash mismatch or a network problem is shown above." }
}
if ((Invoke-Logged $py @("-m", "pip", "check")) -ne 0) { Fail "pip check reports inconsistent packages" }
[void](Invoke-Logged $py @("-c", "import torch, torchvision; print('torch', torch.__version__, 'torchvision', torchvision.__version__, 'cuda available:', torch.cuda.is_available())"))
if ($build -ne "cpu" -and -not (($script:LastOutput -join " ") -match "cuda available: True")) { Warn "a GPU build of torch is installed but CUDA is not available" }
$torchLine = ($script:LastOutput | Select-Object -Last 1)

# ================================================================== 6. setup.bat + PREFLIGHT
Step "repo\setup.bat (self-test) and PREFLIGHT"
Set-Content -LiteralPath (Join-Path $repo "python_exe.txt") -Value $py -Encoding ASCII
$rc = Invoke-Logged "cmd.exe" @("/d", "/c", (Join-Path $repo "setup.bat"))
$last = ($script:LastOutput | Where-Object { $_.Trim() } | Select-Object -Last 1)
if ($rc -ne 0 -or $last.Trim() -ne "SETUP: PASS") { Fail "setup.bat did not end with 'SETUP: PASS' (last line: '$last', exit $rc)" }
Log "SETUP: PASS" "Green"
$rc = Invoke-Logged "cmd.exe" @("/d", "/c", "echo.|" + (Join-Path $repo "PREFLIGHT.bat"))
if ($rc -ne 0 -or -not (($script:LastOutput | ForEach-Object { $_.Trim() }) -contains "PREFLIGHT: PASS")) { Fail "PREFLIGHT did not pass (exit $rc). See the summary above and repo\..\data\output\preflight\preflight_log.txt" }
Log "PREFLIGHT: PASS" "Green"
$condaTar = (Get-ChildItem -LiteralPath $env:CONDA_PKGS_DIRS -File -Filter "*.conda" -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
$script:PkgDownloaded = (Get-FolderBytes $env:PIP_CACHE_DIR) + [int64]$(if ($condaTar) { $condaTar } else { 0 })
Log "Python packages downloaded: $(Fmt $script:PkgDownloaded) (pip cache + conda archives)"
if (Test-Path -LiteralPath $env:PIP_CACHE_DIR) { Remove-Item -LiteralPath $env:PIP_CACHE_DIR -Recurse -Force; New-Item -ItemType Directory -Path $env:PIP_CACHE_DIR | Out-Null }
Log "pip cache purged"

# ================================================================== 7. Claude Code (optional)
$claudeExe = Join-Path $env:USERPROFILE ".local\bin\claude.exe"
$claudeState = "not installed"
$wantClaude = $false
if ($ClaudeCode -eq "yes") { $wantClaude = $true } elseif ($ClaudeCode -eq "no") { $wantClaude = $false }
else { $wantClaude = Ask-YesNo "Install Claude Code (CLI)?`n`nOfficial installer, stable channel, installed for your Windows user (on C:).`nIt needs a new login after every reboot." $false }
if ($wantClaude) {
    Step "Claude Code (official installer, stable channel)"
    try {
        $out = Join-Path $script:Dl "claude_install_out.txt"
        $p = Start-Process -FilePath "cmd.exe" -WorkingDirectory $env:TEMP -Wait -PassThru -NoNewWindow -RedirectStandardOutput $out -RedirectStandardError "$out.err" `
            -ArgumentList '/d /c set NoDefaultCurrentDirectoryInExePath=&& curl -fsSL https://claude.ai/install.cmd -o install.cmd && .\install.cmd stable && del install.cmd'
        Get-Content -LiteralPath $out, "$out.err" -ErrorAction SilentlyContinue | ForEach-Object { Log "    $_" }
        if ($p.ExitCode -ne 0 -or -not (Test-Path -LiteralPath $claudeExe)) {
            Warn "CMD installer failed (exit $($p.ExitCode)); trying the PowerShell installer"
            $p = Start-Process -FilePath "powershell.exe" -WorkingDirectory $env:TEMP -Wait -PassThru -NoNewWindow -RedirectStandardOutput $out -RedirectStandardError "$out.err" `
                -ArgumentList '-NoProfile -ExecutionPolicy Bypass -Command "& ([scriptblock]::Create((irm https://claude.ai/install.ps1))) stable"'
            Get-Content -LiteralPath $out, "$out.err" -ErrorAction SilentlyContinue | ForEach-Object { Log "    $_" }
        }
        if (-not (Test-Path -LiteralPath $claudeExe)) { throw "claude.exe not found at $claudeExe after both installers" }
        $bash = Join-Path $gitDir "bin\bash.exe"
        [Environment]::SetEnvironmentVariable("CLAUDE_CODE_GIT_BASH_PATH", $bash, "User")
        $env:CLAUDE_CODE_GIT_BASH_PATH = $bash
        $bin = Join-Path $env:USERPROFILE ".local\bin"
        $up = [Environment]::GetEnvironmentVariable("Path", "User")
        if (-not (($up -split ";") -contains $bin)) {
            [Environment]::SetEnvironmentVariable("Path", ($(if ($up) { "$up;$bin" } else { $bin })), "User")
            Log "  added $bin to the user PATH (new consoles)"
        }
        $rc = Invoke-Logged $claudeExe @("--version")
        $claudeState = "installed: $claudeExe ($(($script:LastOutput | Select-Object -Last 1)))"
        if ($rc -ne 0) { Warn "claude --version returned $rc" }
        Log "  CLAUDE_CODE_GIT_BASH_PATH=$bash (user variable)"
    } catch {
        Warn "Claude Code was not installed: $($_.Exception.Message). The package itself is fine."
        $claudeState = "FAILED (warning only): $($_.Exception.Message)"
    }
}

# ================================================================== 8. launchers, config
Step "Launchers"
foreach ($t in "RUN_VIDEO.bat", "SAVE_RESULTS.bat") { Copy-Item -LiteralPath (Join-Path $script:Inst "templates\$t") -Destination $script:Pkg }
if ($wantClaude -and (Test-Path -LiteralPath $claudeExe)) { Copy-Item -LiteralPath (Join-Path $script:Inst "templates\CLAUDE.bat") -Destination $script:Pkg }
Copy-Item -LiteralPath (Join-Path $script:Inst "templates\mmuav_env.cmd") -Destination $script:Tools
Copy-Item -LiteralPath (Join-Path $script:Inst "templates\save_results.ps1") -Destination $script:Tools
Remove-Item -LiteralPath $script:Dl -Recurse -Force -ErrorAction SilentlyContinue
$elapsed = (Get-Date) - $script:T0
Set-Content -LiteralPath (Join-Path $script:Pkg "install_config.txt") -Encoding ASCII -Value @(
    "# written by INSTALL.bat - read by SAVE_RESULTS.bat",
    "master=$script:Master",
    "installed=$((Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))",
    "computer=$env:COMPUTERNAME",
    "torch_build=$build",
    "torch=$torchLine",
    "benchmark_source=$srcBench",
    "toolkit_source=$srcEval",
    "claude_code=$claudeState")
$size = Get-FolderBytes $script:Pkg

# ================================================================== 9. summary
Step "Summary"
Log ("INSTALL: PASS in {0:mm\:ss} (min:sec)" -f $elapsed) "Green"
Log "Install path:   $script:Pkg  ($(Fmt $size))"
Log "Downloaded:     $(Fmt ($script:Downloaded + $script:PkgDownloaded)) (tools + code: $(Fmt $script:Downloaded); Python packages: $(Fmt $script:PkgDownloaded); Claude Code not counted)"
Log "Torch build:    $build  ($torchLine)"
Log "Authors' code:  benchmark from $srcBench; evaluation toolkit: $srcEval"
Log "Claude Code:    $claudeState"
Log "Warnings:       $($script:Warnings.Count)"
foreach ($w in $script:Warnings) { Log "  - $w" }
Log ""
Log "How to run:     $script:Pkg\RUN_VIDEO.bat   (selection windows; or --help for the command line)"
Log "Save results:   $script:Pkg\SAVE_RESULTS.bat (copies data\output folders back to $script:Master\data\output)"
if (Test-Path -LiteralPath (Join-Path $script:Pkg "CLAUDE.bat")) { Log "Claude Code:    $script:Pkg\CLAUDE.bat" }
Log ""
Log "If this PC clears C: at every restart, run SAVE_RESULTS.bat before shutting down." "Yellow"
if ($wantClaude) { Log "Claude Code needs a new login after every reboot." "Yellow" }
Save-LogToMaster
if ($script:Interactive) {
    [void](Show-Box ("Installation finished in {0:mm\:ss}.`n`nInstalled to: {1}`nRun: RUN_VIDEO.bat`n`nIf this PC clears C: at every restart, run SAVE_RESULTS.bat before shutting down.{2}" -f $elapsed, $script:Pkg, $(if ($wantClaude) { "`nClaude Code needs a new login after every reboot." } else { "" })) "MM-UAV install")
}
exit 0
