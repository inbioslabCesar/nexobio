# Builds dist\nexobio-windows.zip. Run on the development computer (needs Node).
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root "dist"
$stage = Join-Path $dist "nexobio-windows"

if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Force $stage | Out-Null

Push-Location (Join-Path $root "frontend")
try {
  & npx tsc -b
  if ($LASTEXITCODE -ne 0) { throw "type check failed" }
  & npx vite build --mode installer --base=/panel/ --outDir (Join-Path $stage "web") --emptyOutDir
  if ($LASTEXITCODE -ne 0) { throw "frontend build failed" }
} finally {
  Pop-Location
}

# Only the application code: no caches, no local settings.
$source = Join-Path $root "src"
Get-ChildItem $source -Recurse -File -Filter *.py | ForEach-Object {
  $target = Join-Path $stage ("src" + $_.FullName.Substring($source.Length))
  New-Item -ItemType Directory -Force (Split-Path -Parent $target) | Out-Null
  Copy-Item $_.FullName $target
}
Copy-Item (Join-Path $PSScriptRoot "windows\*") $stage

$zip = Join-Path $dist "nexobio-windows.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path "$stage\*" -DestinationPath $zip
Write-Host "Paquete listo: $zip"
