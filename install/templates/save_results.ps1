# save_results.ps1 - copy data\output folders of this install back to the master (see SAVE_RESULTS.bat).
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest)
$ErrorActionPreference = "Stop"
$All = $false; $NoVideo = $null; $Names = @()
foreach ($a in $Rest) {
    if ($a -ieq "-All") { $All = $true } elseif ($a -ieq "-NoVideo") { $NoVideo = $true } elseif ($a) { $Names += $a }
}
Add-Type -TypeDefinition @"
using System; using System.Runtime.InteropServices;
public static class MmuavDisk2 {
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    public static extern bool GetDiskFreeSpaceEx(string dir, out ulong freeForUser, out ulong total, out ulong totalFree);
}
"@
function Fmt([int64]$b) { if ($b -ge 1GB) { "{0:N2} GB" -f ($b / 1GB) } else { "{0:N1} MB" -f ($b / 1MB) } }
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$cfg = Join-Path $root "install_config.txt"
if (-not (Test-Path $cfg)) { Write-Host "install_config.txt not found in $root" -ForegroundColor Red; exit 1 }
$master = ((Get-Content $cfg | Where-Object { $_ -like "master=*" }) -replace "^master=", "").Trim()
$src = Join-Path $root "data\output"
$dst = Join-Path $master "data\output"
if (-not (Test-Path $master)) { Write-Host "The master is not reachable: $master" -ForegroundColor Red; exit 1 }
$log = Join-Path $root "save_results_log.txt"

$folders = @(Get-ChildItem -LiteralPath $src -Directory -ErrorAction SilentlyContinue | Sort-Object Name)
if (-not $folders) { Write-Host "No result folders in $src"; exit 0 }
function SizeOf($dir, [bool]$noVid) {
    $f = Get-ChildItem -LiteralPath $dir -Recurse -File -Force | Where-Object { $_.Extension -notin ".tmp", ".part" -and -not ($noVid -and $_.Extension -eq ".mp4") }
    $s = ($f | Measure-Object Length -Sum).Sum; if ($null -eq $s) { 0 } else { [int64]$s }
}

$chosen = @()
if ($Names) {
    foreach ($n in $Names) { $m = $folders | Where-Object { $_.Name -eq $n }; if (-not $m) { Write-Host "No such result folder: $n" -ForegroundColor Red; exit 1 }; $chosen += $m }
} elseif ($All) {
    $chosen = @($folders | Where-Object { -not (Test-Path (Join-Path $dst $_.Name)) })
} else {
    Write-Host "Result folders in $src :"
    for ($i = 0; $i -lt $folders.Count; $i++) {
        $on = $(if (Test-Path (Join-Path $dst $folders[$i].Name)) { "already on master" } else { "NEW" })
        Write-Host ("  {0,2}. {1,-50} {2,10}  {3}" -f ($i + 1), $folders[$i].Name, (Fmt (SizeOf $folders[$i].FullName $false)), $on)
    }
    $ans = Read-Host "Numbers to save (e.g. 1 3), A = all NEW, Q = quit"
    if ($ans -match '^\s*[qQ]') { exit 3 }
    if ($ans -match '^\s*[aA]') { $chosen = @($folders | Where-Object { -not (Test-Path (Join-Path $dst $_.Name)) }) }
    else { foreach ($t in ($ans -split '[\s,]+' | Where-Object { $_ })) { $k = [int]$t - 1; if ($k -ge 0 -and $k -lt $folders.Count) { $chosen += $folders[$k] } } }
    if ($null -eq $NoVideo) { $NoVideo = ((Read-Host "Skip the tracked .mp4 videos to save space on the master? (y/N)") -match '^\s*[yY]') }
}
if (-not $chosen) { Write-Host "Nothing to save."; exit 0 }
$NoVideo = [bool]$NoVideo

$total = [int64]0
foreach ($c in $chosen) { $total += SizeOf $c.FullName $NoVideo }
$free = [uint64]0; $t1 = [uint64]0; $t2 = [uint64]0
$probe = $dst; if (-not (Test-Path $probe)) { $probe = $master }
[void][MmuavDisk2]::GetDiskFreeSpaceEx($probe, [ref]$free, [ref]$t1, [ref]$t2)
Write-Host ("To copy: {0} folder(s), {1}{2}. Free on the master: {3}" -f $chosen.Count, (Fmt $total), $(if ($NoVideo) { " (without .mp4)" } else { "" }), (Fmt ([int64]$free)))
if ([int64]$free -lt $total + 50MB) { Write-Host "REFUSED: not enough free space on the master (keeps a 50 MB margin). Try -NoVideo or fewer folders." -ForegroundColor Red; exit 2 }

$xf = @("*.tmp", "*.part"); if ($NoVideo) { $xf += "*.mp4" }
$fail = 0
foreach ($c in $chosen) {
    $d = Join-Path $dst $c.Name
    & robocopy.exe $c.FullName $d /E /R:2 /W:2 /NP /NFL /NDL /NJH /XF @xf | Out-Host
    $rc = $LASTEXITCODE
    $line = "{0}  {1} -> {2}  robocopy {3}{4}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $c.Name, $d, $rc, $(if ($NoVideo) { " (no mp4)" } else { "" })
    Add-Content -LiteralPath $log -Value $line
    if ($rc -ge 8) { $fail++; Write-Host "FAILED: $($c.Name)" -ForegroundColor Red } else { Write-Host "saved: $d" -ForegroundColor Green }
}
if ($fail) { exit 1 } else { Write-Host "SAVE_RESULTS: OK"; exit 0 }
