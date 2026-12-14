# IVANDRA SAFE OPTIMIZER v0.1.2 (modo solo lectura)

Herramienta Windows (PySide6, en castellano) que diagnostica el **Fire TV Stick 4K de 1.ª generación
(AFTMM / mantis, Fire OS 6.7.1.1)** del proyecto IVANDRA GLASS TV **sin modificar nada**.

## Qué hace
- Detecta dispositivos ADB y los clasifica por `ro.product.model` + `ro.product.device` (+ serie, nunca solo IP).
  Solo `AFTMM` + `mantis` se analiza; la Xiaomi con Fire OS u otro equipo aparece como **no objetivo** y se bloquea.
- Inventario de aplicaciones (sistema / usuario / deshabilitadas) con etiqueta de **protegidas**
  (Amazon Home, Prime Video, Netflix, YouTube, Photos, OTA, Bluetooth/mando, Wi‑Fi, HDMI‑CEC…).
- RAM (`/proc/meminfo`), almacenamiento (`df /data /system /cache`), escalas de animación (`settings get global …`), pantalla.
- Observaciones sin ejecutar nada (p. ej. «animaciones a 1.0: candidato a 0.5 en una fase futura autorizada»).
- Informe exportable en HTML, JSON o TXT, con el número de serie enmascarado.
- Pestaña «Registro ADB» con cada comando enviado.

- Preflight del intercambio de fotos (v0.1.1): nivel de API, selector SAF instalado o no y espacio libre en el almacenamiento compartido (`df /sdcard`), para resolver los bloqueos del contrato de fotos. No escribe nada.

## Garantía de solo lectura
`src/ivandra_optimizer/readonly_guard.py` es una **lista blanca**: solo pasan `version`, `devices -l`,
`connect IP[:puerto]` y `-s <serie> shell` con `getprop`, `cat /proc/meminfo`, `df`, `pm list packages`,
`settings get global <escala de animación>`, `wm size|density`. Cualquier otra cosa (pm disable/uninstall,
settings put, install, push, reboot, appops, am, setprop, metacaracteres `; | & $ \``…) se rechaza **antes**
de llamar a `subprocess`, que además se invoca con lista de argumentos y `shell=False`. No hay interruptor para desactivarla.

## Uso
1. Descarga *SDK Platform-Tools* de Google y deja la carpeta `platform-tools` junto al `.exe` (o define `IVANDRA_ADB`).
2. En el Stick: Ajustes › Mi Fire TV › Opciones para desarrolladores › Depuración ADB.
3. Abre el programa, escribe la IP, «Conectar por Wi‑Fi», acepta en la tele, «Buscar dispositivos», «Analizar», «Exportar informe…».

Consola: `IVANDRA-Safe-Optimizer.exe --cli [--connect IP] [--serial S] --out informe.html`
Demostración sin dispositivo: `--demo` (GUI) o `--cli --demo`.

## Demostración sin dispositivo

Desde la carpeta `safe-optimizer`, con Python 3.12 y una consola PowerShell.

```powershell
python -m pip install -r requirements-dev.txt
$env:PYTHONPATH = "src"
python -m ivandra_optimizer --cli --demo
```

[Pruebas automatizadas](../CONTRIBUTING.md) · [Notas sobre los modelos estudiados](docs/REFERENCIA_DUMBTV.md)
