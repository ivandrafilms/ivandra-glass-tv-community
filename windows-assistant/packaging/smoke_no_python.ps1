# Ejecuta la autocomprobación del .exe en un entorno SIN Python: PATH reducido a Windows y sin
# variables PYTHON*. Datos sintéticos en una carpeta temporal. Devuelve error si algo falla.
param(
  [string]$Exe = "dist\IVANDRA-Asistente\IVANDRA-Asistente.exe",
  [string]$Report = "selftest-windows.json",
  [string]$Platform = "offscreen"
)
$ErrorActionPreference = "Stop"
$Exe = (Resolve-Path $Exe).Path
$Report = [System.IO.Path]::GetFullPath($Report)
$saved = @{}
foreach ($v in "PATH", "PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "QT_QPA_PLATFORM", "QT_PLUGIN_PATH") {
  $saved[$v] = [Environment]::GetEnvironmentVariable($v, "Process")
}
try {
  $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\WindowsPowerShell\v1.0"
  Remove-Item Env:PYTHONHOME, Env:PYTHONPATH, Env:VIRTUAL_ENV, Env:QT_PLUGIN_PATH -ErrorAction SilentlyContinue
  if ($Platform) { $env:QT_QPA_PLATFORM = $Platform } else { Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue }
  if (Get-Command python -ErrorAction SilentlyContinue) { Write-Host "Aviso: hay un python en el PATH reducido (alias de la Store); el .exe no lo usa." }
  $p = Start-Process -FilePath $Exe -ArgumentList "--cli selftest --out `"$Report`"" -Wait -PassThru
  $code = $p.ExitCode
} finally {
  foreach ($k in $saved.Keys) { [Environment]::SetEnvironmentVariable($k, $saved[$k], "Process") }
}
if (-not (Test-Path $Report)) { throw "La autocomprobación no generó informe (código $code)." }
$r = Get-Content $Report -Raw -Encoding UTF8 | ConvertFrom-Json
$r.resultados | ForEach-Object { Write-Host ("[{0}] {1}: {2}" -f ($(if ($_.ok) {"OK"} else {"FALLO"})), $_.check, $_.detail) }
if ($code -ne 0 -or -not $r.ok -or -not $r.frozen) { throw "Autocomprobación fallida (código $code, frozen=$($r.frozen))." }
Write-Host "Autocomprobación correcta sin Python instalado ($Platform). Python embebido $($r.python_embebido)."
