# IVANDRA · Asistente v0.3 · construir el ejecutable PORTABLE de Windows.
# Lo usa la CI de Dirección (opción B) y sirve como ALTERNATIVA LOCAL si la CI no funcionase.
#
#   powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1 [-Python python] [-Wheelhouse C:\ruta\wheelhouse-win64]
# -Wheelhouse: instala las dependencias desde la copia local de 03 (sin PyPI), con los mismos hashes.
#
# Pasos: entorno virtual local → dependencias fijadas con hash (requirements-win64.lock)
# → pruebas del asistente y del contrato (imágenes sintéticas, Qt offscreen) → PyInstaller
# → verificación del contenido → autocomprobación del .exe SIN Python en el PATH → ZIP + SHA-256.
# No conecta con la TV ni con el Stick. No usa ADB. No necesita administrador.
param([string]$Python = "", [string]$Wheelhouse = "")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
$version = "0.3.0"
$name = "IVANDRA-Asistente-v$version-portable-win64"

if (-not $Python) { if (Get-Command py -ErrorAction SilentlyContinue) { $Python = "py -3.12" } else { $Python = "python" } }
Write-Host "== Entorno virtual (.venv-build) con $Python =="
if (Test-Path .venv-build) { Remove-Item -Recurse -Force .venv-build }
Invoke-Expression "$Python -m venv .venv-build"
$vpy = (Resolve-Path ".\.venv-build\Scripts\python.exe").Path
& $vpy -c "import sys; assert sys.version_info[:2] == (3, 12), sys.version; print(sys.version)"
if ($LASTEXITCODE -ne 0) { throw "Se necesita Python 3.12 x64 para construir." }
if ($Wheelhouse) {
  & $vpy -m pip install --require-hashes --no-deps --no-index --find-links $Wheelhouse -r packaging\requirements-win64.lock
} else {
  & $vpy -m pip install --require-hashes --no-deps -r packaging\requirements-win64.lock
}
if ($LASTEXITCODE -ne 0) { throw "No se pudieron instalar las dependencias fijadas." }
& $vpy -m pip check

Write-Host "== Pruebas (imágenes sintéticas, Qt sin pantalla) =="
$env:QT_QPA_PLATFORM = "offscreen"
& $vpy -m pytest -q tests --junitxml=pytest-asistente-windows.xml
if ($LASTEXITCODE -ne 0) { throw "Fallan las pruebas del asistente: no se construye." }
Push-Location ..\photo-contract
& $vpy -m pytest -q -p no:pytest-qt --junitxml=..\windows-assistant\pytest-contrato-windows.xml
$rc = $LASTEXITCODE
Pop-Location
if ($rc -ne 0) { throw "Fallan las pruebas del contrato 0.2.0: no se construye." }
Remove-Item Env:QT_QPA_PLATFORM

Write-Host "== PyInstaller =="
if (Test-Path dist) { Remove-Item -Recurse -Force dist }
& $vpy -m PyInstaller --noconfirm --clean packaging\ivandra-asistente.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller ha fallado." }

Write-Host "== Verificación del contenido =="
& .\packaging\verify_dist.ps1 -Dist dist\IVANDRA-Asistente

Write-Host "== Autocomprobación del .exe sin Python =="
& .\packaging\smoke_no_python.ps1 -Exe dist\IVANDRA-Asistente\IVANDRA-Asistente.exe -Report selftest-windows.json

Write-Host "== ZIP + SHA-256 =="
$info = [ordered]@{
  asistente = $version; construido = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
  commit = $env:GITHUB_SHA; ci_run = $env:GITHUB_RUN_ID
  python = (& $vpy -c "import sys;print(sys.version.split()[0])")
  dependencias = (& $vpy -m pip freeze)
}
$info | ConvertTo-Json | Out-File -Encoding utf8 dist\IVANDRA-Asistente\BUILD-INFO.json
Copy-Item GUIA-PRUEBA-LOCAL-M5.md dist\IVANDRA-Asistente\
if (Test-Path "$name.zip") { Remove-Item "$name.zip" }
Compress-Archive -Path dist\IVANDRA-Asistente -DestinationPath "$name.zip"
$h = (Get-FileHash "$name.zip" -Algorithm SHA256).Hash.ToLower()
"$h  $name.zip" | Out-File -Encoding ascii "$name.zip.sha256"
Write-Host "Listo: $name.zip"
Write-Host "SHA-256: $h"
