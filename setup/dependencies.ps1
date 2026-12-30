# dependencies.ps1 - reads setup\dependencies.json, and checks, downloads and installs what is in it.
#
#   Installing always has two steps: Save-Dependencies downloads what is missing into dependencies\<id>\ and checks it,
#   then Install-Dependency installs from there. A file that is already in the folder and correct is not downloaded again,
#   so with a full folder no internet is needed.
#
#   Used by START.bat and by setup\download.ps1. The caller sets $Root first. Windows PowerShell 5.1, ASCII only.

$Store     = Join-Path $Root 'dependencies'
$Tools     = Join-Path $Root 'tools'
$Py        = Join-Path $Tools 'python\python.exe'
$BuildFile = Join-Path $Store 'pytorch_build.txt'
# Always the programs that come with Windows. Copies that come with Git read Windows folder names in another way.
$Curl = Join-Path $env:SystemRoot 'System32\curl.exe'
$Tar  = Join-Path $env:SystemRoot 'System32\tar.exe'

function Say([string]$text, [string]$color = 'Gray') { Write-Host $text -ForegroundColor $color }
function Say-Step([string]$text) { Write-Host ''; Write-Host ('=== ' + $text + ' ===') -ForegroundColor Cyan }
function Say-Good([string]$text) { Write-Host ('  OK: ' + $text) -ForegroundColor Green }
function Say-Warn([string]$text) { Write-Host ('  NOTE: ' + $text) -ForegroundColor Yellow }

# A friendly error that is shown in a window (not a crash).
function Stop-Friendly([string]$text) { throw (New-Object System.Exception ('FRIENDLY:' + $text)) }

# ---------------------------------------------------------------- running programs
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
    $line = $arguments -join ' '
    if ($line.Length -gt 300) { $line = $line.Substring(0, 300) + ' ...' }
    Say ('  > ' + (Split-Path $exe -Leaf) + ' ' + $line) 'DarkGray'
    $p = Start-Process -FilePath $exe -ArgumentList (Join-Args $arguments) -NoNewWindow -PassThru -WorkingDirectory $Root
    $null = $p.Handle   # needed so the exit code can be read later
    $p.WaitForExit()
    return $p.ExitCode
}

# ---------------------------------------------------------------- the list
function Read-Dependencies { return (Get-Content -LiteralPath (Join-Path $Root 'setup\dependencies.json') -Raw -Encoding UTF8 | ConvertFrom-Json).dependencies }

# The PyTorch build for the graphics card of this PC: cpu, cu118, cu121, cu124 or cu128 (RTX 50 series).
# It is chosen once and written to dependencies\pytorch_build.txt. Delete that file after a change of the graphics card.
function Get-TorchBuild {
    if ($script:TorchBuild) { return $script:TorchBuild }
    if (Test-Path -LiteralPath $BuildFile) { $script:TorchBuild = "$(Get-Content -LiteralPath $BuildFile)".Trim(); return $script:TorchBuild }
    $build = 'cpu'
    $smi = Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue
    if ($smi) {
        $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
        try {
            $head = (& $smi.Source 2>$null) -join "`n"
            $cards = @(& $smi.Source '--query-gpu=compute_cap' '--format=csv,noheader' 2>$null | ForEach-Object { "$_".Trim() } | Where-Object { $_ -match '^\d+(\.\d+)?$' } | ForEach-Object { [version]$(if ($_ -like '*.*') { $_ } else { "$_.0" }) })
        } finally { $ErrorActionPreference = $old }
        if ($head -match 'CUDA Version:\s*(\d+\.\d+)' -and $cards.Count) {
            $cuda = [version]$Matches[1]
            if (@($cards | Where-Object { $_ -ge [version]'12.0' }).Count) { $build = 'cu128' }
            elseif ($cuda -ge [version]'12.4') { $build = 'cu124' }
            elseif ($cuda -ge [version]'12.1') { $build = 'cu121' }
            elseif ($cuda -ge [version]'11.8') { $build = 'cu118' }
            else { Say-Warn 'the NVIDIA driver is too old for PyTorch. Update it to use the graphics card.' }
        }
    }
    $script:TorchBuild = $build
    return $build
}

# The files of one entry that this PC needs.
function Get-DependencyFiles($dep) { return @($dep.files | Where-Object { -not $_.for -or ($_.for -split ' ') -contains (Get-TorchBuild) }) }

function Get-SizeText($deps) {
    $sum = ($deps | ForEach-Object { Get-DependencyFiles $_ } | Measure-Object -Property size -Sum).Sum
    if ($sum -ge 1GB) { return ('{0:N1} GB' -f ($sum / 1GB)) }
    return ('{0:N0} MB' -f [math]::Max(1, $sum / 1MB))
}

# ---------------------------------------------------------------- is it installed?
# The mark in tools\installed holds the fingerprints of what was installed, so a new version in the list counts as "not installed".
function Get-Mark($dep) { return ((Get-DependencyFiles $dep | ForEach-Object { if ($_.sha256) { $_.sha256.Substring(0, 16) } else { $_.url } }) -join ' ') }
function Get-MarkFile($dep) { return (Join-Path $Tools "installed\$($dep.id).txt") }

function Test-Dependency($dep) {
    $m = Get-MarkFile $dep
    if (-not (Test-Path -LiteralPath $m) -or "$(Get-Content -LiteralPath $m)".Trim() -ne (Get-Mark $dep)) { return $false }
    foreach ($i in $dep.installed) { if (-not (Test-Path -LiteralPath (Join-Path $Root $i))) { return $false } }
    foreach ($f in Get-DependencyFiles $dep) {
        if ($f.how -eq 'pip') {
            $info = ($f.file -split '-')[0..1] -join '-'
            if (-not (Test-Path -LiteralPath (Join-Path $Tools "python\Lib\site-packages\$info.dist-info\METADATA"))) { return $false }
        } elseif ($f.how -eq 'copy') {
            $i = New-Object IO.FileInfo (Join-Path $Root $f.to)
            if (-not $i.Exists -or $i.Length -ne $f.size) { return $false }
        }
    }
    return $true
}

# ---------------------------------------------------------------- installation files: check and download
# Returns $null when the file is complete and correct, otherwise 'missing' or 'damaged'.
function Get-FileProblem($f, [string]$path) {
    $i = New-Object IO.FileInfo $path
    if (-not $i.Exists) { return 'missing' }
    if ($f.list) { if (Test-ZipList $path (Join-Path $Root $f.list)) { return $null } else { return 'damaged' } }
    if ($i.Length -eq $f.size -and (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -eq $f.sha256) { return $null }
    return 'damaged'
}

# Every file inside the zip against a list of "<git blob SHA-1> <path>" (GitHub does not promise the same zip bytes forever).
function Test-ZipList([string]$zip, [string]$list) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $sha = [System.Security.Cryptography.SHA1]::Create()
    try { $z = [IO.Compression.ZipFile]::OpenRead($zip) } catch { return $false }
    try {
        $have = @{}
        foreach ($e in $z.Entries) { $have[$e.FullName.Substring($e.FullName.IndexOf('/') + 1)] = $e }
        foreach ($line in [IO.File]::ReadAllLines($list)) {
            if (-not $line) { continue }
            $n = $line.IndexOf(' '); $e = $have[$line.Substring($n + 1)]
            if (-not $e) { return $false }
            $m = New-Object IO.MemoryStream
            $head = [Text.Encoding]::ASCII.GetBytes("blob $($e.Length)`0"); $m.Write($head, 0, $head.Length)
            $s = $e.Open(); $s.CopyTo($m); $s.Dispose(); $m.Position = 0
            if (([BitConverter]::ToString($sha.ComputeHash($m)) -replace '-', '') -ne $line.Substring(0, $n)) { return $false }
        }
        return $true
    } catch { return $false } finally { $z.Dispose() }
}

# Step 1: downloads the files of these entries that are missing or damaged. Installs nothing.
# Returns a table: id -> text of what failed (empty = everything is there and correct).
function Save-Dependencies($deps) {
    New-Item -ItemType Directory -Force -Path $Store | Out-Null
    Set-Content -LiteralPath $BuildFile -Value (Get-TorchBuild) -Encoding ASCII
    $failed = @{}
    foreach ($d in $deps) {
        Say-Step "Files of $($d.name)"
        $folder = Join-Path $Store $d.id
        New-Item -ItemType Directory -Force -Path $folder | Out-Null
        $files = Get-DependencyFiles $d
        # Files of older versions are not needed any more.
        $names = @($files | ForEach-Object { $_.file })
        Get-ChildItem -LiteralPath $folder -File | Where-Object { $names -notcontains $_.Name } | Remove-Item -Force
        $bad = @()
        foreach ($f in $files) {
            $path = Join-Path $folder $f.file
            $problem = Get-FileProblem $f $path
            if (-not $problem) { Say "  already here: $($f.file)"; continue }
            $part = "$path.part"
            foreach ($url in $f.url, $f.fallback) {
                if (-not $url -or -not $problem) { continue }
                Say "  downloading $($f.file) ..."
                $rc = Invoke-Live $Curl @('-L', '--fail', '--retry', '3', '--retry-delay', '5', '--progress-bar', '-o', $part, $url)
                if ($rc -ne 0) { Say-Warn "the download failed (curl code $rc)" }
                elseif (Get-FileProblem $f $part) { Say-Warn 'the file arrived incomplete or changed' }
                else { Move-Item -LiteralPath $part -Destination $path -Force; $problem = $null; Say-Good "$($f.file) downloaded and checked" }
                Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
            }
            if ($problem) { $bad += "the file dependencies\$($d.id)\$($f.file) is $problem and could not be downloaded" }
        }
        if ($bad.Count) { $failed[$d.id] = ($bad -join "`n        ") + "`n        Please check your internet connection." }
    }
    return $failed
}

# ---------------------------------------------------------------- installation
# Puts a big file in its place without using the space twice (a copy where that is not possible, for example on a USB stick).
function Copy-Linked([string]$from, [string]$to) {
    New-Item -ItemType Directory -Force -Path (Split-Path $to -Parent) | Out-Null
    if (Test-Path -LiteralPath $to) { Remove-Item -LiteralPath $to -Force }
    try { New-Item -ItemType HardLink -Path $to -Value $from -ErrorAction Stop | Out-Null }
    catch { Copy-Item -LiteralPath $from -Destination $to }
}

# Step 2: installs one entry from its files in the folder "dependencies". Never downloads anything.
function Install-Dependency($dep) {
    Say-Step "Installing $($dep.name)"
    $folder = Join-Path $Store $dep.id
    $files = Get-DependencyFiles $dep
    Remove-Item -LiteralPath (Get-MarkFile $dep) -Force -ErrorAction SilentlyContinue
    if ($dep.clear -and (Test-Path -LiteralPath (Join-Path $Root $dep.clear))) { Remove-Item -LiteralPath (Join-Path $Root $dep.clear) -Recurse -Force }
    foreach ($f in $files | Where-Object { $_.how -ne 'pip' }) {
        $from = Join-Path $folder $f.file
        $to = Join-Path $Root ($f.to -replace '/', '\')
        Say "  Installing $($f.file) ..."
        switch ($f.how) {
            'copy' { Copy-Linked $from $to }
            'self-extract' {
                $p = Start-Process -FilePath $from -ArgumentList @('-y', "-o`"$to`"") -Wait -PassThru -WindowStyle Hidden
                if ($p.ExitCode -ne 0) { Stop-Friendly "could not unpack $($f.file) (code $($p.ExitCode)). Is the disk full?" }
            }
            'unpack' {
                $dir = $to; if ($f.pick) { $dir = Join-Path $Tools "unpacked_$($dep.id)" }
                New-Item -ItemType Directory -Force -Path $dir, $to | Out-Null
                $a = @('-xf', $from, '-C', $dir); if ($f.skip_top) { $a += '--strip-components=1' }
                if ((Invoke-Live $Tar $a) -ne 0) { Stop-Friendly "could not unpack $($f.file). Is the disk full?" }
                foreach ($n in $f.pick) { Get-ChildItem -LiteralPath $dir -Recurse -Filter $n | Select-Object -First 1 | Move-Item -Destination $to -Force }
                if ($f.pick) { Remove-Item -LiteralPath $dir -Recurse -Force }
            }
            default { Stop-Friendly "setup\dependencies.json: unknown 'how' for $($f.file): $($f.how)" }
        }
    }
    $wheels = @($files | Where-Object { $_.how -eq 'pip' } | ForEach-Object { '.\' + (Join-Path $folder $_.file).Substring($Root.Length + 1) })
    if ($wheels.Count) {
        Say '  Installing into Python. This can take several minutes.' 'Yellow'
        if ((Invoke-Live $Py (@('-m', 'pip', 'install', '--no-index', '--no-deps', '--no-input', '--disable-pip-version-check') + $wheels)) -ne 0) { Stop-Friendly 'the installation into Python failed. Is the disk full? The reason is in the black window.' }
    }
    if ($dep.test -and (Invoke-Live $Py @('-c', $dep.test)) -ne 0) { Stop-Friendly 'it was installed, but it does not start. The reason is in the black window.' }
    New-Item -ItemType Directory -Force -Path (Join-Path $Tools 'installed') | Out-Null
    Set-Content -LiteralPath (Get-MarkFile $dep) -Value (Get-Mark $dep) -Encoding ASCII
    if (-not (Test-Dependency $dep)) { Remove-Item -LiteralPath (Get-MarkFile $dep) -Force; Stop-Friendly 'the installation ended, but something is still missing.' }
    Say-Good "$($dep.name) installed"
}
