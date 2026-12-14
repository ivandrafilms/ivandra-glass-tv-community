# Comprueba que dist\IVANDRA-Asistente contiene todo lo necesario para funcionar SIN Python instalado.
param([string]$Dist = "dist\IVANDRA-Asistente")
$ErrorActionPreference = "Stop"
$required = @(
  "IVANDRA-Asistente.exe",
  "_internal\python312.dll",
  "_internal\schemas\photo-manifest-v0.2.0.schema.json",
  "_internal\schemas\photo-receipt-v0.2.0.schema.json"
)
$patterns = @(
  "Qt6Core.dll", "Qt6Gui.dll", "Qt6Widgets.dll", "qwindows.dll", "qoffscreen.dll",
  "shiboken6*.dll", "QtWidgets*.pyd", "_imaging*.pyd", "_imagingcms*.pyd", "rpds*.pyd",
  "vcruntime140.dll"
)
$fail = @()
foreach ($r in $required) { if (-not (Test-Path (Join-Path $Dist $r))) { $fail += $r } }
foreach ($p in $patterns) {
  if (-not (Get-ChildItem -Path $Dist -Recurse -Filter $p -ErrorAction SilentlyContinue | Select-Object -First 1)) { $fail += $p }
}
# Hash de los esquemas: deben ser los BYTES ORIGINALES de Dirección (00 — DIRECCIÓN Y CONTRATOS),
# no la copia re-serializada de photo-contract/schemas. Ver packaging/direccion-schemas/PROCEDENCIA.md.
$exp = @{
  "photo-manifest-v0.2.0.schema.json" = "23783e944f5d480b6f2d53b4c3282d070806af0a1daef51348e177c59b5b7ad2";
  "photo-receipt-v0.2.0.schema.json"  = "4981e3f2615724a9944624c4173aebb0424eaafc2c4df66f6c9e0a4ab30a7010"
}
foreach ($k in $exp.Keys) {
  $f = Join-Path $Dist "_internal\schemas\$k"
  if ((Test-Path $f) -and ((Get-FileHash $f -Algorithm SHA256).Hash.ToLower() -ne $exp[$k])) { $fail += "hash $k (no son los bytes originales de Dirección)" }
}
if ($fail.Count) { throw ("Faltan componentes en el ejecutable: " + ($fail -join ", ")) }
$size = (Get-ChildItem $Dist -Recurse | Measure-Object Length -Sum).Sum / 1MB
Write-Host ("dist verificado: Python embebido, Qt/PySide6, Pillow (+lcms), jsonschema y esquemas originales de Dirección. {0:N1} MB" -f $size)
