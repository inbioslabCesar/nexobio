# Configura el envio de resultados al sistema de laboratorio. Ejecutar como administrador.
param(
  [string]$Url,
  [string]$Key,
  [string]$InstallDir = "$env:ProgramFiles\NexoBio",
  [string]$DataDir = "$env:ProgramData\NexoBio"
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$envFile = Join-Path $DataDir "nexobio.env"
if (-not (Test-Path $envFile)) {
  throw "NexoBio no esta instalado en esta computadora ($env:COMPUTERNAME). Ejecutalo en la que esta conectada al analizador."
}

if (-not $Url) { $Url = (Read-Host "Direccion (https://tu-dominio/src/lis/api/resultados.php)").Trim() }
if ($Url -notmatch '^(https://|http://(localhost|127\.0\.0\.1)[:/])') { throw "La direccion debe usar https." }
if (-not $Key) {
  $secure = Read-Host "Clave (pegala con clic derecho)" -AsSecureString
  $Key = [System.Net.NetworkCredential]::new("", $secure).Password.Trim()
}

# Un envio vacio no guarda nada: la respuesta dice si la direccion y la clave son correctas.
$status = 0
try {
  $status = (Invoke-WebRequest $Url -Method Post -Body "{}" -Headers @{ "X-Lis-Key" = $Key } `
      -UseBasicParsing -MaximumRedirection 0).StatusCode
} catch {
  if ($_.Exception.Response) { $status = [int]$_.Exception.Response.StatusCode }
}
if ($status -eq 401) { throw "La clave no es valida. No se cambio nada." }
if ($status -ne 422) { throw "La direccion respondio $status en lugar del sistema de laboratorio. No se cambio nada." }
Write-Host "Direccion y clave correctas." -ForegroundColor Green

$kept = Get-Content $envFile -Encoding UTF8 | Where-Object { $_ -notmatch '^OUTBOX_' }
[System.IO.File]::WriteAllLines($envFile, [string[]](@($kept) + @(
      "OUTBOX_TRANSPORT=api",
      "OUTBOX_API_URL=$Url",
      "OUTBOX_API_KEY=$Key",
      "OUTBOX_DISPATCH_INTERVAL_SECONDS=5",
      "OUTBOX_HOLD_SECONDS=60")))

Stop-ScheduledTask "NexoBio"
Start-Sleep -Seconds 3

# Lo recibido sin destino quedo en un formato que el sistema de laboratorio no acepta.
@'
import sys, psycopg
url = [l.split("=", 1)[1].strip() for l in open(sys.argv[1], encoding="utf-8-sig") if l.startswith("DATABASE_URL=")][0]
with psycopg.connect(url) as c:
    print("Retirados de la cola:", c.execute("DELETE FROM outbox_events WHERE status <> 'sent' AND left(payload, 3) = 'MSH'").rowcount)
'@ | & "$InstallDir\.venv\Scripts\python.exe" - $envFile

Start-ScheduledTask "NexoBio"
$port = 8000
foreach ($attempt in 1..30) {
  Start-Sleep -Seconds 2
  try { $health = Invoke-RestMethod "http://127.0.0.1:$port/integrations/lis/health"; break } catch {}
}
if (-not $health.delivery_enabled) { throw "NexoBio no quedo con el envio activado. Reinicia la computadora y revisa la pantalla." }
Write-Host "Envio activado." -ForegroundColor Green
