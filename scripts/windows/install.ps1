#Requires -RunAsAdministrator
# Instala o actualiza NexoBio en esta computadora. Volver a ejecutarlo actualiza el programa
# y conserva la configuracion y los datos.
param(
  [int]$AnalyzerPort = 6661,
  [int]$ApiPort = 8000,
  [string]$InstallDir = "$env:ProgramFiles\NexoBio",
  [string]$DataDir = "$env:ProgramData\NexoBio"
)

$ErrorActionPreference = "Stop"
$package = Split-Path -Parent $MyInvocation.MyCommand.Path
$taskName = "NexoBio"
$envFile = Join-Path $DataDir "nexobio.env"

function Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }

function Read-Secret($prompt) {
  $secure = Read-Host $prompt -AsSecureString
  [System.Net.NetworkCredential]::new("", $secure).Password
}

function Invoke-Checked($exe, [string[]]$arguments) {
  & $exe @arguments
  if ($LASTEXITCODE -ne 0) { throw "Fallo: $exe $($arguments[0..1] -join ' ')" }
}

# La cuenta de servicio no puede usar un Python instalado solo para un usuario.
function Find-Python {
  foreach ($version in "3.13", "3.12") {
    $key = "HKLM:\SOFTWARE\Python\PythonCore\$version\InstallPath"
    if (Test-Path $key) {
      $exe = Join-Path (Get-ItemProperty $key).'(default)' "python.exe"
      if (Test-Path $exe) { return $exe }
    }
  }
}

function Install-WithWinget($id, [string[]]$extra) {
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    throw "Instala $id a mano y vuelve a ejecutar (esta computadora no tiene winget)."
  }
  Invoke-Checked winget (@("install", "--id", $id, "--exact", "--accept-package-agreements",
      "--accept-source-agreements") + $extra)
}

Step "Espacio en disco"
# Python, PostgreSQL y el programa ocupan cerca de 2 GB; los resultados crecen despues.
$minimumGB = 3
$drive = Get-PSDrive ($env:SystemDrive.TrimEnd(":"))
$freeGB = [math]::Round($drive.Free / 1GB, 1)
Write-Host "Libre en $($env:SystemDrive) $freeGB GB"
if ($freeGB -lt $minimumGB) {
  throw "Hacen falta al menos $minimumGB GB libres en $($env:SystemDrive). Libera espacio y vuelve a ejecutar."
}

Step "Python"
$python = Find-Python
if (-not $python) {
  Install-WithWinget "Python.Python.3.12" @("--scope", "machine")
  $python = Find-Python
  if (-not $python) { throw "No se encontro Python despues de instalarlo." }
}
Write-Host $python

Step "PostgreSQL"
$adminPassword = $null
if (-not (Get-Service "postgresql*" -ErrorAction SilentlyContinue)) {
  Write-Host "No hay PostgreSQL. Se instalara ahora."
  $adminPassword = Read-Secret "Elige una clave de administrador para PostgreSQL y anotala"
  if ($adminPassword.Length -lt 8 -or $adminPassword -match '[\s"]') {
    throw "La clave debe tener 8 caracteres o mas, sin espacios ni comillas."
  }
  Install-WithWinget "PostgreSQL.PostgreSQL.16" @("--override",
    "--mode unattended --unattendedmodeui none --superpassword $adminPassword")
}
Get-Service "postgresql*" | Where-Object Status -ne "Running" | Start-Service

Step "Programa"
if (Get-ScheduledTask $taskName -ErrorAction SilentlyContinue) {
  Stop-ScheduledTask $taskName
  Start-Sleep -Seconds 3
}
New-Item -ItemType Directory -Force $InstallDir, $DataDir, "$DataDir\logs" | Out-Null
foreach ($folder in "src", "web") {
  $target = Join-Path $InstallDir $folder
  if (Test-Path $target) { Remove-Item $target -Recurse -Force }
  Copy-Item (Join-Path $package $folder) $target -Recurse
}
Copy-Item (Join-Path $package "uninstall.ps1") $InstallDir -Force
$venv = Join-Path $InstallDir ".venv"
# Un intento interrumpido puede dejar un entorno a medias: se comprueba y se rehace.
$venvPython = "$venv\Scripts\python.exe"
$usable = $false
# pythonw.exe es el que usa el arranque automatico: sin el, el entorno no sirve.
if ((Test-Path $venvPython) -and (Test-Path "$venv\Scripts\pythonw.exe")) {
  try { & $venvPython -c "import pip"; $usable = $LASTEXITCODE -eq 0 } catch {}
}
if (-not $usable) {
  if (Test-Path $venv) { Remove-Item $venv -Recurse -Force }
  Invoke-Checked $python @("-m", "venv", $venv)
}
Invoke-Checked "$venv\Scripts\python.exe" @("-m", "pip", "install", "--quiet",
  "--disable-pip-version-check", "-r", (Join-Path $package "requirements.txt"))

Step "Configuracion"
if (Test-Path $envFile) {
  Write-Host "Se conserva la configuracion existente: $envFile"
} else {
  if (-not $adminPassword) { $adminPassword = Read-Secret "Clave del usuario 'postgres' de PostgreSQL" }
  $bytes = New-Object byte[] 24
  [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  $dbPassword = -join ($bytes | ForEach-Object { $_.ToString("x2") })
  try {
    $env:NEXOBIO_PG_ADMIN_PASSWORD = $adminPassword
    $env:NEXOBIO_DB_PASSWORD = $dbPassword
    Invoke-Checked "$venv\Scripts\python.exe" @((Join-Path $package "setup_database.py"))
  } finally {
    Remove-Item Env:NEXOBIO_PG_ADMIN_PASSWORD, Env:NEXOBIO_DB_PASSWORD -ErrorAction SilentlyContinue
  }

  $settings = @(
    "DATABASE_URL=postgresql://nexobio:$dbPassword@127.0.0.1:5432/nexobio",
    "MLLP_ENABLED=true",
    "MLLP_PORT=$AnalyzerPort",
    "MLLP_MAX_PAYLOAD_BYTES=8388608",
    "NEXOBIO_API_PORT=$ApiPort",
    "NEXOBIO_WEB_DIR=$InstallDir\web",
    "NEXOBIO_LOG_DIR=$DataDir\logs"
  )
  Write-Host "`nEnvio al sistema de laboratorio (deja la direccion vacia para configurarlo despues)."
  $url = (Read-Host "Direccion (https://tu-dominio/src/lis/api/resultados.php)").Trim()
  if ($url) {
    if ($url -notmatch '^(https://|http://(localhost|127\.0\.0\.1)[:/])') { throw "La direccion debe usar https." }
    $settings += @(
      "OUTBOX_TRANSPORT=api",
      "OUTBOX_API_URL=$url",
      "OUTBOX_API_KEY=$(Read-Secret 'Clave que entrego el sistema de laboratorio')",
      "OUTBOX_DISPATCH_INTERVAL_SECONDS=5",
      "OUTBOX_HOLD_SECONDS=60"
    )
  }
  [System.IO.File]::WriteAllLines($envFile, [string[]]$settings)
}

# Las rutas del programa no son ajustes del usuario: se reescriben en cada instalacion.
$kept = Get-Content $envFile -Encoding UTF8 | Where-Object { $_ -notmatch '^NEXOBIO_(WEB|LOG)_DIR=' }
[System.IO.File]::WriteAllLines($envFile, [string[]](@($kept) + @(
      "NEXOBIO_WEB_DIR=$InstallDir\web", "NEXOBIO_LOG_DIR=$DataDir\logs")))

# Solo administradores, el sistema y la cuenta del servicio leen las claves.
# Se usan identificadores porque los nombres de cuenta cambian con el idioma de Windows.
Invoke-Checked icacls @($DataDir, "/inheritance:r", "/grant:r", "*S-1-5-32-544:(OI)(CI)F",
  "*S-1-5-18:(OI)(CI)F", "*S-1-5-19:(OI)(CI)RX", "/Q")
Invoke-Checked icacls @("$DataDir\logs", "/grant", "*S-1-5-19:(OI)(CI)M", "/Q")

Step "Arranque automatico"
$action = New-ScheduledTaskAction -Execute "$venv\Scripts\pythonw.exe" `
  -Argument "-m app.service `"$envFile`"" -WorkingDirectory "$InstallDir\src"
$trigger = New-ScheduledTaskTrigger -AtStartup
$principal = New-ScheduledTaskPrincipal -UserId "S-1-5-19" -LogonType ServiceAccount
$options = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
  -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
  -StartWhenAvailable
Register-ScheduledTask $taskName -Action $action -Trigger $trigger -Principal $principal `
  -Settings $options -Force | Out-Null

Step "Red"
Remove-NetFirewallRule -Name "NexoBio-MLLP" -ErrorAction SilentlyContinue
New-NetFirewallRule -Name "NexoBio-MLLP" -DisplayName "NexoBio (analizadores)" -Direction Inbound `
  -Protocol TCP -LocalPort $AnalyzerPort -RemoteAddress LocalSubnet -Action Allow | Out-Null

$shortcut = Join-Path ([Environment]::GetFolderPath("CommonDesktopDirectory")) "NexoBio.url"
[System.IO.File]::WriteAllLines($shortcut, [string[]]@("[InternetShortcut]", "URL=http://127.0.0.1:$ApiPort/panel/"))

Step "Comprobacion"
Start-ScheduledTask $taskName
$health = $null
foreach ($attempt in 1..30) {
  Start-Sleep -Seconds 2
  try { $health = Invoke-RestMethod "http://127.0.0.1:$ApiPort/integrations/lis/health"; break } catch {}
}
if (-not $health) {
  $result = (Get-ScheduledTaskInfo $taskName).LastTaskResult
  $log = "$DataDir\logs\nexobio.log"
  if (Test-Path $log) { Get-Content $log -Tail 15 }
  throw "NexoBio no respondio (resultado de la tarea: $result). Registro: $log"
}
if (-not $health.mllp_running) { throw "NexoBio responde pero no esta escuchando a los equipos." }
try { Invoke-WebRequest "http://127.0.0.1:$ApiPort/panel/" -UseBasicParsing | Out-Null }
catch { throw "NexoBio funciona pero la pantalla no carga. Revisa NEXOBIO_WEB_DIR en $envFile" }

Write-Host "`nNexoBio quedo instalado y arrancara solo al encender la computadora." -ForegroundColor Green
Write-Host "Pantalla: acceso directo NexoBio en el escritorio."
Write-Host "En el analizador: la IP de esta computadora y el puerto $AnalyzerPort."
Write-Host "Recuerda desactivar la suspension de Windows: una computadora dormida no recibe."
