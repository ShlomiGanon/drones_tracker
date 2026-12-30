# download.ps1 - downloads the files of all dependencies, required and optional, into the folder "dependencies".
# It installs nothing: that is done in the menu of START.bat. INSTALL.bat of the portable version runs this.
# Exit code: 0 = everything is there and correct, 1 = something is missing.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if (-not $Root) { $Root = Split-Path $PSScriptRoot -Parent }
Invoke-Expression ([IO.File]::ReadAllText((Join-Path $Root 'setup\dependencies.ps1')))

$all = @(Read-Dependencies)
Say "  PyTorch build: $(Get-TorchBuild). All files together: $(Get-SizeText $all)"
$failed = Save-Dependencies $all
Say ''
foreach ($d in $all) {
    if ($failed[$d.id]) { Say "  FAILED  $($d.name): $($failed[$d.id])" 'Red' } else { Say "  OK      $($d.name) $($d.version)" 'Green' }
}
if ($failed.Count) { exit 1 }
