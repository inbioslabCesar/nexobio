#Requires -RunAsAdministrator
# Quita el programa. Conserva la base de datos y la configuracion.
param([string]$InstallDir = "$env:ProgramFiles\NexoBio")

$ErrorActionPreference = "Stop"
if (Get-ScheduledTask "NexoBio" -ErrorAction SilentlyContinue) {
  Stop-ScheduledTask "NexoBio"
  Unregister-ScheduledTask "NexoBio" -Confirm:$false
  Start-Sleep -Seconds 3
}
Remove-NetFirewallRule -Name "NexoBio-MLLP" -ErrorAction SilentlyContinue
$shortcut = Join-Path ([Environment]::GetFolderPath("CommonDesktopDirectory")) "NexoBio.url"
if (Test-Path $shortcut) { Remove-Item $shortcut }
Set-Location $env:TEMP
# Solo se borra si de verdad es la carpeta del programa.
if (Test-Path (Join-Path $InstallDir "src\app\service.py")) { Remove-Item $InstallDir -Recurse -Force }
Write-Host "NexoBio desinstalado. Los datos siguen en PostgreSQL y en $env:ProgramData\NexoBio."
