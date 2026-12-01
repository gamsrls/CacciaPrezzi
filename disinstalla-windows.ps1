$Dest = Join-Path $env:LOCALAPPDATA 'CacciaPrezzi\programma'
Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -like '*CacciaPrezzi\programma\prezzi.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path ([Environment]::GetFolderPath('Startup')) 'CacciaPrezzi nucleo.lnk'), (Join-Path ([Environment]::GetFolderPath('Desktop')) 'CacciaPrezzi.lnk'), (Join-Path ([Environment]::GetFolderPath('Programs')) 'CacciaPrezzi.lnk'), (Join-Path ([Environment]::GetFolderPath('Programs')) 'Disinstalla CacciaPrezzi.lnk')
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $Dest
Write-Host 'CacciaPrezzi rimosso. Le tue ricerche restano in %LOCALAPPDATA%\CacciaPrezzi.'
