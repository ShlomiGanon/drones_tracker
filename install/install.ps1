# install.ps1 - puts the portable version into one folder (called by ..\INSTALL.bat). Windows PowerShell 5.1, ASCII only.
#
#   INSTALL.bat                                        asks where to put the folder
#   INSTALL.bat <place> [-Torch cu124]                 the same without any window; the folder is <place>\mmuav_portable
#
#   -Torch   the PyTorch build: cpu, cu118, cu121, cu124 or cu128 (default: the right one for this PC)
#
# It downloads the project and the installation files of all parts, required and optional, and installs none of them.
# That is done later by START.bat in the new folder, without the internet, when the user chooses it there.
# Every download is pinned and SHA-verified (install\external_tools.lock). If the folder already exists, only missing
# or damaged files are downloaded again. offline\files.txt lists all files with their SHA256.
[CmdletBinding()]
param(
    [Parameter(Position = 0)][string]$Target = "",
    [string]$Torch = "",
    [ValidateSet("auto", "github", "codeload", "fork", "bundle")][string]$CodeSource = "auto"   # test switch
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$script:T0 = Get-Date
$script:Interactive = [string]::IsNullOrEmpty($Target)
$script:Master = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path.TrimEnd("\")
$script:Inst = Join-Path $script:Master "install"
$script:LogFile = $null
$script:Pending = New-Object System.Collections.Generic.List[string]
$script:LastOutput = New-Object System.Collections.Generic.List[string]
$script:Curl = Join-Path $env:SystemRoot "System32\curl.exe"      # the programs of Windows itself: the ones that come with
$script:Tar = Join-Path $env:SystemRoot "System32\tar.exe"        # Git read Windows paths differently
Add-Type -AssemblyName System.Windows.Forms

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class MmuavDisk {
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    public static extern bool GetDiskFreeSpaceEx(string dir, out ulong freeForUser, out ulong total, out ulong totalFree);
}
"@

# ------------------------------------------------------------------ logging
function Log([string]$msg, [string]$color = "") {
    $line = "{0}  {1}" -f (Get-Date -Format "HH:mm:ss"), $msg
    if ($color) { Write-Host $msg -ForegroundColor $color } else { Write-Host $msg }
    if ($script:LogFile) { Add-Content -LiteralPath $script:LogFile -Value $line -Encoding UTF8 }
    else { $script:Pending.Add($line) }
}
function Step([string]$msg) { Log ""; Log "=== $msg ===" "Cyan" }
function Warn([string]$msg) { Log "WARNING: $msg" "Yellow" }

function Show-Box([string]$text, [string]$buttons = "OK", [string]$icon = "Information") {
    $owner = New-Object System.Windows.Forms.Form
    $owner.TopMost = $true
    try { return [string][System.Windows.Forms.MessageBox]::Show($owner, $text, "Drone Tracker - portable version", $buttons, $icon) }
    finally { $owner.Dispose() }
}
function Ask-OkCancel([string]$text) { return ((Show-Box $text "OKCancel") -eq "OK") }

function Fail([string]$msg) {
    Log ""
    Log "INSTALL FAILED: $msg" "Red"
    if ($script:Interactive) { [void](Show-Box "This did not work:`n`n$msg`n`nThe details are in the black window. You can start INSTALL.bat again: it continues where it stopped." "OK" "Error") }
    exit 1
}

# Copies a folder over another one. Files that are only in the second folder stay.
function Copy-Tree([string]$from, [string]$to) {
    $rc = Invoke-Logged "robocopy.exe" @($from, $to, "/E", "/IS", "/IT", "/R:2", "/W:2", "/NP", "/NFL", "/NDL", "/NJH", "/NJS", "/XD", ".git", "__pycache__")
    if ($rc -ge 8) { Fail "copying to $to failed (robocopy $rc)" }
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
        $rc = Invoke-Logged $script:Curl @("-fL", "-sS", "--retry", "3", "--retry-delay", "5", "-o", $file, $url)
        if ($rc -ne 0 -or -not (Test-Path -LiteralPath $file)) { Warn "download failed (curl exit $rc): $url"; continue }
        $hash = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLower()
        if ($hash -ne $t.sha256.ToLower()) {
            Remove-Item -LiteralPath $file -Force
            Warn "SHA256 MISMATCH for $url : got $hash, expected $($t.sha256)"
            continue
        }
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
                    $rc = Invoke-Logged $script:Curl @("-fL", "-sS", "--retry", "3", "-o", $zip, $r.codeload)
                    if ($rc -ne 0) { throw "codeload download failed" }
                    $tmp = Join-Path $script:Dl "x_$name"; Clear-Dir $tmp
                    $targs = @("-xf", $zip, "-C", $tmp)
                    if ($r.exclude) { $targs += @("--exclude", "*/$($r.exclude)/*") }
                    if ((Invoke-Logged $script:Tar $targs) -ne 0) { throw "zip extraction failed" }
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

# The list of an earlier INSTALL.bat run: files that are still correct are kept.
$script:Old = @{}
function Test-Kept([string]$rel) {
    $e = $script:Old[$rel]; $f = Join-Path $script:Pkg ($rel -replace "/", "\")
    return ($e -and (Test-Path -LiteralPath $f) -and (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash -eq $e)
}

# Downloads one pinned file into offline\<part>\, or keeps the correct file that is already there.
function Get-Pinned([hashtable]$t, [string]$part) {
    $dir = Join-Path $script:Off $part
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $f = Join-Path $dir $t.file
    if ((Test-Path -LiteralPath $f) -and (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash -eq $t.sha256) { Log "already here: $($t.file)" }
    else { [void](Get-Verified $t $dir) }
    return $f
}

# pip checks the SHA256 of every file, and keeps the correct files that are already there.
function Get-Wheels([string]$part, [string[]]$lists) {
    $dir = Join-Path $script:Off $part
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $a = @("-m", "pip", "download", "--no-deps", "--require-hashes", "--only-binary", ":all:", "--no-cache-dir", "--no-input", "--progress-bar", "off", "-d", $dir)
    foreach ($l in $lists) { $a += @("-r", (Join-Path $script:Inst $l)) }
    if ((Invoke-Logged $py $a) -eq 0) { return }
    Warn "the download failed; trying once more, PyTorch from $($lock['python']['torch_fallback_host'])"
    foreach ($l in $lists) {
        $alt = Join-Path $script:Dl $l
        (Get-Content -LiteralPath (Join-Path $script:Inst $l)) -replace "https://download\.pytorch\.org", $lock["python"]["torch_fallback_host"] | Set-Content -LiteralPath $alt -Encoding ASCII
        $a = $a -replace [regex]::Escape((Join-Path $script:Inst $l)), $alt
    }
    if ((Invoke-Logged $py $a) -ne 0) { Fail "the Python packages could not be downloaded. This is usually a short internet problem or a full disk." }
}

# ================================================================== 1. the folder
Step "Drone Tracker, portable version: download everything into one folder"
if ($script:Interactive) {
    if (-not (Ask-OkCancel ("This puts the portable version of the Drone Tracker into one folder, with the installation files of everything it needs.`n`n" +
        "It downloads about 4 GB. This is the only step that needs the internet.`nAt the end the folder needs about 11 GB, with everything installed.`n`n" +
        "Click OK and choose a place. A folder 'mmuav_portable' is made there."))) { Log "Cancelled. Nothing was downloaded."; exit 3 }
    $dlg = New-Object System.Windows.Forms.FolderBrowserDialog
    $dlg.Description = "Choose a place (a folder 'mmuav_portable' will be made inside it)"
    $dlg.SelectedPath = "C:\"
    $owner = New-Object System.Windows.Forms.Form; $owner.TopMost = $true
    $res = $dlg.ShowDialog($owner); $owner.Dispose()
    if ($res -ne [System.Windows.Forms.DialogResult]::OK) { Log "Cancelled: no folder was chosen. Nothing was downloaded."; exit 3 }
    $Target = $dlg.SelectedPath
}
$Target = [System.IO.Path]::GetFullPath($Target)
$script:Pkg = Join-Path $Target.TrimEnd("\") "mmuav_portable"
if ($script:Pkg -match '[^\x20-\x7E]') { Fail "the path must have only English letters: $script:Pkg" }
if ($script:Pkg -match ' ') { Fail "the path must not contain spaces: $script:Pkg" }
if ($script:Pkg -match '(?i)rgb') { Fail "the path must not contain the letters 'rgb' (the authors' code replaces them in every path): $script:Pkg" }
$mFull = $script:Master.ToLower() + "\"; $pFull = $script:Pkg.ToLower() + "\"
if ($pFull.StartsWith($mFull) -or $mFull.StartsWith($pFull)) { Fail "the folder must not be inside the folder of INSTALL.bat: $script:Pkg" }
$script:Off = Join-Path $script:Pkg "offline"
$listFile = Join-Path $script:Off "files.txt"
$again = Test-Path -LiteralPath $script:Off
if (-not $again -and (Test-Path -LiteralPath $script:Pkg) -and (Get-ChildItem -LiteralPath $script:Pkg -Force | Select-Object -First 1)) { Fail "$script:Pkg already exists and was not made by this program. Choose another place." }
$free = Get-FreeBytes $Target
if (-not $again -and $free -ge 0 -and $free -lt 12GB) { Fail ("not enough free space at {0}: {1} free, 12 GB needed" -f $Target, (Fmt $free)) }
$script:Dl = Join-Path $script:Off "tmp"
if (Test-Path -LiteralPath $script:Dl) { Remove-Item -LiteralPath $script:Dl -Recurse -Force }
New-Item -ItemType Directory -Force -Path $script:Dl | Out-Null
$script:LogFile = Join-Path $script:Pkg "install_log.txt"
Add-Content -LiteralPath $script:LogFile -Value $script:Pending -Encoding UTF8
Log "Folder: $script:Pkg"
if (Test-Path -LiteralPath $listFile) {
    Log "This folder already exists. Only missing or damaged files are downloaded again."
    foreach ($line in [IO.File]::ReadAllLines($listFile)) { $p = $line -split " ", 3; if ($p.Count -eq 3) { $script:Old[$p[2]] = $p[0] } }
}
foreach ($v in "PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "PIP_REQUIRE_VIRTUALENV", "PIP_NO_INDEX", "PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL", "PIP_CONFIG_FILE") { Remove-Item -Path "Env:$v" -ErrorAction SilentlyContinue }
$env:PYTHONNOUSERSITE = "1"
$env:PIP_DISABLE_PIP_VERSION_CHECK = "1"
$lock = Read-Lock (Join-Path $script:Inst "external_tools.lock")

# ================================================================== 2. installation files
Step "1 of 6: Python, ffmpeg, Git"
$f = Get-Pinned $lock["python"] "python"
[void](Get-Pinned $lock["ffmpeg"] "ffmpeg")
$git = Get-Pinned $lock["git"] "claude"
# Python and Git are also needed here for the downloads: a temporary copy, deleted at the end.
if ((Invoke-Logged $script:Tar @("-xf", $f, "-C", $script:Dl)) -ne 0) { Fail "could not unpack Python" }
$py = Join-Path $script:Dl "python\python.exe"
$p = Start-Process -FilePath $git -ArgumentList @("-y", "-o$script:Dl\git") -Wait -PassThru -WindowStyle Hidden
$script:GitExe = Join-Path $script:Dl "git\cmd\git.exe"
if (-not (Test-Path -LiteralPath $script:GitExe)) { Fail "could not unpack Git (code $($p.ExitCode))" }

Step "2 of 6: PyTorch and the Python packages (the longest step)"
$detect = Join-Path $script:Master "overlay\repo\scripts\detect_gpu.py"
if (-not $Torch) {
    [void](Invoke-Logged $py @($detect))
    $Torch = "$(& $py $detect --variant)".Trim()
}
if ($Torch -notin "cpu", "cu118", "cu121", "cu124", "cu128") { Fail "unknown PyTorch build '$Torch'" }
Log "PyTorch build: $Torch. It also runs without a graphics card, only slower."
Log "Up to 3 GB. This window can stay still for several minutes." "Yellow"
$deps = "torchdeps_torch251.lock"; if ($Torch -eq "cu128") { $deps = "torchdeps_torch271.lock" }
$tag = Join-Path $script:Off "pytorch_build.txt"
if ((Test-Path -LiteralPath $tag) -and (Get-Content -LiteralPath $tag) -ne $Torch) { Clear-Dir (Join-Path $script:Off "packages") }
Get-Wheels "packages" @("torch_$Torch.lock", $deps, "requirements_common.lock", "msvc_runtime.lock")
Get-Wheels "filterpy" @("filterpy.lock")

Step "3 of 6: Model files (445 MB)"
$checksums = Join-Path $script:Master "overlay\repo\checksums.txt"
$n = 0
foreach ($line in Get-Content -LiteralPath $checksums) {
    if (-not $line -or $line.StartsWith("#")) { continue }
    $parts = $line -split "\s+", 3
    $asset = ($parts[2] -replace "^weights/", "") -replace "/", "__"
    [void](Get-Pinned @{ file = $asset; size = $parts[1]; sha256 = $parts[0]; url = "$($lock['weights'].base_url)/$asset"; fallback = "" } "weights")
    $n++
}
if ($n -ne 5) { Fail "expected 5 model files in checksums.txt, found $n" }

Step "4 of 6: The project"
$repo = Join-Path $script:Pkg "repo"
$list = Join-Path $script:Master $lock["repo_benchmark"].verify
if ((Test-Path -LiteralPath $repo) -and (Test-Sha1List $repo $list).Bad.Count -eq 0) { Log "the authors' code is complete" }
else {
    $new = Join-Path $script:Dl "code"
    [void](Get-UpstreamCode "benchmark" $lock["repo_benchmark"] $new)
    Copy-Tree $new $repo
}
foreach ($line in Get-Content -LiteralPath $list -Encoding UTF8) {
    if ($line -and (Test-Path -LiteralPath (Join-Path $script:Master ("overlay\repo\" + $line.Substring($line.IndexOf(" ") + 1))))) { Fail "our file would replace an authors' file: $line" }
}
Copy-Tree (Join-Path $script:Master "overlay") $script:Pkg
Copy-Tree (Join-Path $script:Master "docs") (Join-Path $script:Pkg "docs")
Copy-Item -LiteralPath (Join-Path $script:Master "README.md") -Destination $script:Pkg -Force
foreach ($r in "repo_benchmark", "repo_toolkit") { Copy-Item -LiteralPath (Join-Path $script:Master $lock[$r].verify) -Destination (Join-Path $script:Pkg "setup") -Force }
foreach ($d in "data\input", "data\output", "data\work") { New-Item -ItemType Directory -Force -Path (Join-Path $script:Pkg $d) | Out-Null }
Copy-Item -LiteralPath (Join-Path $script:Master "data\input\README.txt") -Destination (Join-Path $script:Pkg "data\input") -Force

Step "5 of 6: Evaluation toolkit (optional part)"
if (Test-Kept "offline/toolkit/toolkit.zip") { Log "already here: toolkit.zip" }
else {
    $new = Join-Path $script:Dl "toolkit"
    [void](Get-UpstreamCode "toolkit" $lock["repo_toolkit"] $new)
    New-Item -ItemType Directory -Force -Path (Join-Path $script:Off "toolkit") | Out-Null
    Copy-Item -LiteralPath (Join-Path $script:Master "overlay\repo\evaluation\evaluate_one_sequence.py") -Destination $new
    if ((Invoke-Logged $script:Tar @("-a", "-cf", (Join-Path $script:Off "toolkit\toolkit.zip"), "--exclude", "./.git", "-C", $new, ".")) -ne 0) { Fail "could not pack the evaluation toolkit" }
}

Step "6 of 6: Claude Code (optional part)"
if (Test-Kept "offline/claude/claude.exe") { Log "already here: claude.exe" }
else {
    # Not pinned: the current version of the official "stable" channel, checked with the SHA256 from its own list.
    $base = $lock["claude_code"].base_url
    $info = Join-Path $script:Dl "claude.json"
    [void](Invoke-Logged $script:Curl @("-fsSL", "--retry", "3", "-o", $info, "$base/stable"))
    $ver = "$(Get-Content -LiteralPath $info -ErrorAction SilentlyContinue)".Trim()
    if ($ver -notmatch '^\d+\.\d+\.\d+$') { Fail "the version of Claude Code could not be read from $base" }
    [void](Invoke-Logged $script:Curl @("-fsSL", "--retry", "3", "-o", $info, "$base/$ver/manifest.json"))
    $m = (Get-Content -LiteralPath $info -Raw | ConvertFrom-Json).platforms.'win32-x64'
    [void](Get-Pinned @{ file = "claude.exe"; size = "$($m.size)"; sha256 = $m.checksum; url = "$base/$ver/win32-x64/claude.exe"; fallback = "" } "claude")
}

# ================================================================== 3. the list of all files
Step "Writing the list of all files with their fingerprints"
Remove-Item -LiteralPath $script:Dl -Recurse -Force -ErrorAction SilentlyContinue
Set-Content -LiteralPath $tag -Value $Torch -Encoding ASCII
$rows = New-Object System.Collections.Generic.List[string]
$rels = @(Get-ChildItem -LiteralPath $script:Off -Recurse -File | Where-Object { $_.FullName -ne $listFile } | ForEach-Object { $_.FullName.Substring($script:Pkg.Length + 1) })
$rels += @(Get-Content -LiteralPath $list -Encoding UTF8 | Where-Object { $_ } | ForEach-Object { "repo\" + ($_.Substring($_.IndexOf(" ") + 1) -replace "/", "\") })
foreach ($s in @(@("overlay", ""), @("docs", "docs\"))) {
    $from = Join-Path $script:Master $s[0]
    # The evaluation script belongs to the optional toolkit, which brings its own copy.
    $rels += @(Get-ChildItem -LiteralPath $from -Recurse -File -Force | ForEach-Object { $s[1] + $_.FullName.Substring($from.Length + 1) } | Where-Object { $_ -notlike "repo\evaluation\*" -and $_ -notlike "*__pycache__*" })
}
foreach ($r in $rels) {
    $f = Join-Path $script:Pkg $r
    $rows.Add(("{0} {1} {2}" -f (Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash, (Get-Item -LiteralPath $f -Force).Length, ($r -replace "\\", "/")))
}
[IO.File]::WriteAllLines($listFile, $rows)
$size = Fmt (Get-ChildItem -LiteralPath $script:Off -Recurse -File | Measure-Object Length -Sum).Sum
Log ("INSTALL: PASS in {0:mm\:ss}. {1} files, installation files: {2}, PyTorch build {3}" -f ((Get-Date) - $script:T0), $rows.Count, $size, $Torch) "Green"
Log "Open the program with $script:Pkg\START.bat"
if ($script:Interactive) {
    $r = Show-Box ("Everything is in the folder:`n`n    $script:Pkg`n`nFrom now on no internet is needed. Open START.bat in that folder, and click 'Install Dependencies' the first time.`n`nOpen it now?") "YesNo" "Information"
    if ($r -eq "Yes") { Start-Process -FilePath (Join-Path $script:Pkg "START.bat") -WorkingDirectory $script:Pkg }
}
exit 0
