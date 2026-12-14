# Compilación del asistente de Windows v0.3

Workflow: `.github/workflows/build-windows.yml`, jobs `assistant` y `assistant-clean`. Se lanza con cambios en `windows-assistant/**` o `photo-contract/**`, o a mano con *Run workflow*. Solo necesita un repositorio con este árbol (`windows-assistant/` y `photo-contract/` como carpetas hermanas). No requiere secretos ni permisos de escritura (`contents: read`).

## Qué hace
1. **assistant** (windows-latest, Python 3.12 x64) ejecuta `packaging/build_windows.ps1 -Python python`:
   - crea un entorno virtual e instala `packaging/requirements-win64.lock` con `--require-hashes` (versiones y SHA-256 exactos);
   - pasa las pruebas del asistente y las del contrato 0.2.0 (imágenes sintéticas, Qt offscreen); si alguna falla, no construye;
   - genera con PyInstaller `dist/IVANDRA-Asistente/` (onedir, sin consola y sin instalador);
   - `verify_dist.ps1` comprueba que dentro están `python312.dll`, Qt6Core/Gui/Widgets, los plugins `qwindows` y `qoffscreen`, shiboken6, Pillow con `_imagingcms` (sRGB), `rpds` (jsonschema), `vcruntime140` y los dos esquemas con los SHA-256 de los bytes originales de Dirección (ver `packaging/direccion-schemas/PROCEDENCIA.md`);
   - `smoke_no_python.ps1` ejecuta `IVANDRA-Asistente.exe --cli selftest` con el PATH reducido a Windows y sin variables PYTHON*. La autocomprobación recorre Pillow, los esquemas, el validador, la preparación, el paquete y el registro, y las 4 pantallas de la interfaz con una imagen sintética. Exige `frozen=true` y todo OK;
   - genera el ZIP `IVANDRA-Asistente-v0.3.0-portable-win64.zip`, su `.sha256` y `BUILD-INFO.json` (commit, run y `pip freeze`).
   - Paso informativo: repite la autocomprobación con la plataforma gráfica real de Windows.
2. **assistant-clean** descarga solo el ZIP en otra máquina Windows **sin setup-python**, verifica el SHA-256, lo descomprime y repite la autocomprobación sin Python.

Artefactos: `ivandra-asistente-v0.3.0-win64` (ZIP, SHA-256, JUnit XML e informes de autocomprobación) e `ivandra-asistente-v0.3.0-prueba-limpia`.

## Verificación

Revisa los resultados de ambos trabajos y los informes de autocomprobación. El resultado en una máquina virtual no acredita el funcionamiento en Fire OS.
