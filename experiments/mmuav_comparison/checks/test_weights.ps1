$env:DT_ROOT = 'D:\mmuav_work\drones_tracker\'; $src = [IO.File]::ReadAllText('D:\mmuav_work\drones_tracker\START.bat')
Invoke-Expression ($src.Substring(0, $src.IndexOf("#  Start`r`n")) + "`r`n"); try { Stop-Transcript | Out-Null } catch { }; Remove-Item $LogFile -EA SilentlyContinue
function Get-WorkingToken { '   token path reached' | Out-Host; return $null }
function Show-Message([string]$t) { '   CHOICE WINDOW' | Out-Host; return $script:kind }
'1. real files present:'; Install-Weights
$DIR = 'D:\mmuav_work\temp\wtest'; New-Item -ItemType Directory -Force "$DIR\weights\a" | Out-Null; $Repo = $DIR; $Weights = "$DIR\weights"
Set-Content "$DIR\one.bin" 'first file' -NoNewline; Set-Content "$DIR\two.bin" 'second file!' -NoNewline
$l = foreach ($n in 'one', 'two') { $f = Get-Item "$DIR\$n.bin"; "$((Get-FileHash $f.FullName).Hash)  $($f.Length)  weights/a/$n.bin" }; Set-Content "$DIR\checksums.txt" $l
'2. missing, project private (real question to GitHub, no login):'; $pub = Get-PublicRelease; '   visible without login: ' + [bool]$pub
'   No = token:'; $script:kind = 'No'; try { Install-Weights } catch { '   ' + ($_.Exception.Message -replace "`n", ' | ') }
'   Cancel:'; $script:kind = 'Cancel'; try { Install-Weights } catch { '   ' + ($_.Exception.Message -replace "`n", ' | ') }
'3. from the authors page: one good file, one damaged, then complete'
function Start-Process { "   open $args" | Out-Host }
$script:step = 0; function Ask-OkCancel([string]$t) { $script:step++; if ($script:step -eq 1) { Copy-Item "$DIR\one.bin" "$DIR\weights\renamed (1).bin"; Set-Content "$DIR\weights\two.bin" 'second fileX' -NoNewline }
  else { "   asked again for: " + (($t -split "`n" | ? { $_ -match 'MB' }) -join ' ') | Out-Host; Copy-Item "$DIR\two.bin" "$DIR\weights\two.bin" -Force }; return $true }
$script:kind = 'Yes'; Install-Weights; '   in place: ' + ((Get-ChildItem "$DIR\weights\a").Name -join ', ')
'4. public release: download without a login'; Remove-Item "$DIR\weights\a\*.bin"
Set-Content "$DIR\curl.cmd" "@echo off`r`nmore > D:\mmuav_work\temp\wtest\sent.txt`r`n:n`r`nif `"%~1`"==`"-o`" (copy /y D:\mmuav_work\temp\wtest\cur.bin %2 >nul & exit /b 0)`r`nshift`r`ngoto n" -Encoding ASCII
$Curl = "$DIR\curl.cmd"; function Get-PublicRelease { return @{ assets = @([pscustomobject]@{ name = 'a__one.bin'; id = 1 }) } }
Copy-Item "$DIR\two.bin" "$DIR\weights\a\two.bin"; Copy-Item "$DIR\one.bin" "$DIR\cur.bin"; Install-Weights; '   sent to curl: ' + ((Get-Content "$DIR\sent.txt" | ? { $_ }) -join ' ; ')
Remove-Item -Recurse -Force $DIR
