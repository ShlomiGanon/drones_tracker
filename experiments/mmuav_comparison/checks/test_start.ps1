$env:DT_ROOT = 'D:\mmuav_work\drones_tracker\'; $env:PYTHONDONTWRITEBYTECODE = '1'
$src = [IO.File]::ReadAllText('D:\mmuav_work\drones_tracker\START.bat')
$old = [IO.File]::ReadAllText('D:\mmuav_work\temp\START.before.bat')
function Get-Funcs($t) { $e = $null; $k = $null; $a = [Management.Automation.Language.Parser]::ParseInput($t, [ref]$k, [ref]$e); if ($e) { "PARSE ERRORS: $e" | Out-Host }
  $h = @{}; foreach ($f in $a.FindAll({ $args[0] -is [Management.Automation.Language.FunctionDefinitionAst] }, $true)) { $h[$f.Name] = $f.Extent.Text }; $h }
$a = Get-Funcs $old; $b = Get-Funcs $src
"PowerShell $($PSVersionTable.PSVersion); functions changed: " + (($a.Keys | ? { $a[$_] -cne $b[$_] } | sort) -join ', ') + '; new: ' + (($b.Keys | ? { -not $a.ContainsKey($_) } | sort) -join ', ')
$i = $src.IndexOf("#  Start`r`n"); Invoke-Expression ($src.Substring(0, $i) + "`r`n")
try { Stop-Transcript | Out-Null } catch { }; Remove-Item $LogFile -EA SilentlyContinue
Set-RunEnvironment
# --- real menu: click every button, take a picture
$script:shot = $null; $script:act = $null
$tm = New-Object System.Windows.Forms.Timer; $tm.Interval = 250
$tm.Add_Tick({ if ([System.Windows.Forms.Application]::OpenForms.Count -eq 0) { return }; $f = [System.Windows.Forms.Application]::OpenForms[0]
  if ($script:shot) { $bm = New-Object System.Drawing.Bitmap $f.Width, $f.Height; $f.DrawToBitmap($bm, (New-Object System.Drawing.Rectangle 0, 0, $f.Width, $f.Height)); $bm.Save($script:shot); $bm.Dispose(); $script:shot = $null }
  $x = $script:act; if ($x) { $script:act = $null; & $x $f } })
$tm.Start()
$script:shot = 'D:\mmuav_work\notes\img\menu.png'
foreach ($t in 'track', 'results', 'score', 'claude', 'repair', 'mmuav', 'systems', 'exit') { $script:want = $t
  $script:act = { param($f) foreach ($c in $f.Controls) { if ($c.Tag -eq $script:want) { $c.PerformClick() } } }; $got = Show-MainMenu; "button $t -> $got " + $(if ($got -eq $t) { 'OK' } else { 'WRONG' }) }
# --- systems form
$sys = (Get-ProgramOutput $Py @('-X', 'utf8', '-m', 'mmuav_eval.custom', 'systems', '--json')) | ConvertFrom-Json
$script:shot = 'D:\mmuav_work\notes\img\systems.png'
$script:act = { param($f) foreach ($c in $f.Controls) { if ($c.Tag -in 'KF', 'TB', 'DET') { if ($c.Enabled) { $c.Checked = $false } } }; $f.AcceptButton.PerformClick() }
'form, KF and TB off: ' + ((Show-SystemsForm $sys) -join ',')
$script:act = { param($f) foreach ($c in $f.Controls) { if ($c -is [System.Windows.Forms.CheckBox] -and $c.Enabled) { $c.Checked = $false } }; $f.AcceptButton.PerformClick() }
'form, all off: ' + ((Show-SystemsForm $sys) -join ',')
$script:act = { param($f) foreach ($c in $f.Controls) { if ($c -is [System.Windows.Forms.CheckBox] -and $c.Enabled) { $c.Checked = $false } }; foreach ($c in $f.Controls) { if ($c.Text -eq 'All on') { $c.PerformClick() } }; $f.AcceptButton.PerformClick() }
'form, all off then All on: ' + ((Show-SystemsForm $sys) -join ',')
$script:act = { param($f) $f.CancelButton.PerformClick() }; 'form, Cancel gives null: ' + ($null -eq (Show-SystemsForm $sys))
$tm.Stop()
# --- the whole action with a Hebrew file name; answers instead of windows
$SetupDone = 'D:\mmuav_work\manifest.json'
function Say([string]$text, [string]$color) { }
function Ask-YesNo([string]$t, [bool]$d) { "   ASK $($t -replace "`n", ' | ')" | Out-Host; return $script:yes }
function Show-Error([string]$t) { "   ERROR WINDOW $($t -replace "`n", ' | ')" | Out-Host }
function Ask-OkCancel([string]$t) { "   PLAN $($t -replace "`n", ' | ')" | Out-Host; return $script:go }
function Show-Message([string]$t) { return $script:kind }
$vid = Get-ChildItem 'D:\mmuav_work\temp\pick' -Filter '*.mp4' | sort Name
function Pick-File([string]$t) { return ($vid | ? { $_.Name -like '* rgb*' }).FullName }
function Pick-Folder([string]$t) { return $script:folder }
$script:yes = $false; $script:kind = 'No'
function Show-SystemsForm($s) { return $script:on }
'--- only A2 and A3 without AREID'; $script:on = 'DET', 'KF', 'A2', 'A3'; $script:go = $true; Invoke-Mmuav $true
'--- cancel at the plan'; $script:go = $false; Invoke-Mmuav $false
'--- folder without sequences'; $script:kind = 'Yes'; $script:folder = 'D:\mmuav_work\notes'; Invoke-Mmuav $false
'--- real run'; $script:kind = 'No'; $script:go = $true; $script:on = 'DET', 'OGAA', 'ADFM', 'KF', 'AREID', 'A1', 'A2', 'A3', 'TB'; Invoke-Mmuav $true
'input list removed: ' + (-not (Test-Path "$Root\data\work\picked.txt"))
