# CacciaPrezzi · Cosmo — installazione su Windows 10/11, solo per l'utente corrente (niente amministratore).
$ErrorActionPreference = 'Stop'
$Sorgente = Split-Path -Parent $MyInvocation.MyCommand.Path
$Dest = Join-Path $env:LOCALAPPDATA 'CacciaPrezzi\programma'
$Versione = (Select-String -Path (Join-Path $Sorgente 'cacciaprezzi\__init__.py') -Pattern '__version__ = "(.*)"').Matches[0].Groups[1].Value
Write-Host "== CacciaPrezzi · Cosmo $Versione  (dalla cartella: $Sorgente)"

Write-Host '1/5 Strumenti (uv e Python 3.13)...'
$env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { powershell -ExecutionPolicy Bypass -NoProfile -Command "irm https://astral.sh/uv/install.ps1 | iex"; $env:Path = "$env:USERPROFILE\.local\bin;$env:Path" }

Write-Host '2/5 Fermo il nucleo vecchio, se c''e...'
Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -like '*CacciaPrezzi\programma\prezzi.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

Write-Host '3/5 Copio il programma...'
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
robocopy $Sorgente $Dest /MIR /XD .venv __pycache__ .pytest_cache /NFL /NDL /NJH /NJS /NP | Out-Null
uv venv --quiet --python 3.13 "$Dest\.venv"
uv pip install --quiet --python "$Dest\.venv\Scripts\python.exe" -r "$Dest\requirements.txt"
$Chrome = @("$env:ProgramFiles\Google\Chrome\Application\chrome.exe", "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Chrome) { & "$Dest\.venv\Scripts\python.exe" -m playwright install chromium }

Write-Host '4/5 Nucleo sempre acceso (parte da solo a ogni accesso)...'
$Shell = New-Object -ComObject WScript.Shell
$Pyw = "$Dest\.venv\Scripts\pythonw.exe"
$Avvio = Join-Path ([Environment]::GetFolderPath('Startup')) 'CacciaPrezzi nucleo.lnk'
$l = $Shell.CreateShortcut($Avvio); $l.TargetPath = $Pyw; $l.Arguments = "`"$Dest\prezzi.py`" nucleo"; $l.WorkingDirectory = $Dest; $l.WindowStyle = 7; $l.Save()
Start-Process -FilePath $Pyw -ArgumentList "`"$Dest\prezzi.py`" nucleo" -WorkingDirectory $Dest -WindowStyle Hidden

Write-Host '5/5 Icona sul Desktop e nel menu Start...'
foreach ($Cartella in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {
  $l = $Shell.CreateShortcut((Join-Path $Cartella 'CacciaPrezzi.lnk')); $l.TargetPath = $Pyw; $l.Arguments = "`"$Dest\prezzi.py`""; $l.WorkingDirectory = $Dest
  $l.IconLocation = "$Dest\cacciaprezzi\web\icona.ico"; $l.Save()
}
$Dis = Join-Path ([Environment]::GetFolderPath('Programs')) 'Disinstalla CacciaPrezzi.lnk'
$l = $Shell.CreateShortcut($Dis); $l.TargetPath = 'powershell.exe'; $l.Arguments = "-ExecutionPolicy Bypass -File `"$Dest\disinstalla-windows.ps1`""; $l.Save()
Start-Sleep -Seconds 4
Start-Process -FilePath $Pyw -ArgumentList "`"$Dest\prezzi.py`"" -WorkingDirectory $Dest
Write-Host "== Fatto. CacciaPrezzi e' sul Desktop. Il nucleo resta acceso anche a finestra chiusa."
