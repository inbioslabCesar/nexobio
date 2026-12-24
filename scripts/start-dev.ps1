# Starts the backend with the settings from .env (the application does not read that file itself).
param([int]$ApiPort = 8000)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root ".env"

if (Test-Path $envFile) {
  Get-Content $envFile |
    Where-Object { $_ -match '^\s*[A-Za-z_][A-Za-z0-9_]*=' } |
    ForEach-Object {
      $name, $value = $_ -split '=', 2
      Set-Item -Path "Env:$($name.Trim())" -Value $value
    }
}

& (Join-Path $root ".venv\Scripts\python.exe") -m uvicorn app.main:app --host 127.0.0.1 --port $ApiPort --app-dir (Join-Path $root "src")
