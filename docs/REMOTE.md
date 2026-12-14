# Testing Glass TV with a Fire TV remote

[Castellano](#castellano) · [Build instructions](../CONTRIBUTING.md) · [Back to Glass TV](../README.md)

**Target** · First-generation Fire TV Stick 4K (AFTMM, API 25). These are checks to perform on hardware. Record each result as **passed**, **failed**, **blocked** or **skipped**.

Use a test device with the [Android preview](../android/) installed. For steps 3–5, prepare one synthetic picture with the [Windows assistant](../windows-assistant/) and manually copy the whole package to a local folder the TV can access. The command-line demo deletes its sample. Confirming a new wallpaper replaces the current one in Glass TV.

| Step | Using only the remote | What to check |
| --- | --- | --- |
| 1 | Open Glass TV, go to the catalogue and hold OK on an app. | The selection stays visible and you can return to the dock with your favourite. |
| 2 | Wait for the dock to hide after 45 seconds. Press OK once. | The dock returns and the selected app stays closed. |
| 3 | Start wallpaper import. Navigate to the test folder. | Can you reach and select the folder? If a picker is missing or focus gets stuck, record where and skip to step 6. |
| 4 | Preview the picture, cancel, then repeat and confirm. | Cancelling keeps the old wallpaper. Confirming applies the preview. |
| 5 | Try exporting the receipt. Transfer it back to the computer manually. | Can the assistant verify it against the original transfer? Record any missing export option. |
| 6 | Put the device to sleep, wake it, reopen Glass TV and press Home. | Check whether favourites and wallpaper persist and Home returns to Amazon. |

[Report a problem](https://github.com/ivandrafilms/ivandra-glass-tv-community/issues/new?template=bug.md) with the model, Fire OS version, build and first failed step. Omit personal files, serial numbers, paths, receipts and raw logs.

## Castellano

[Compilación](../CONTRIBUTING.md) · [Volver a Glass TV](../README.es.md)

**Modelo de referencia** · Fire TV Stick 4K de primera generación (AFTMM, API 25). Son pruebas pendientes en un dispositivo real. Anota cada resultado como **correcto**, **fallido**, **bloqueado** o **sin probar**.

Utiliza un dispositivo de prueba con la [versión de Android](../android/) instalada. Para los pasos 3 a 5, prepara una imagen sintética con el [asistente de Windows](../windows-assistant/) y copia el paquete completo a una carpeta local accesible desde el televisor. La demo de consola borra su ejemplo. Al confirmar la foto se sustituye el fondo actual de Glass TV.

| Paso | Solo con el mando | Qué comprobar |
| --- | --- | --- |
| 1 | Abre Glass TV, entra en el catálogo y mantén pulsado OK sobre una aplicación. | La selección se distingue en todo momento y puedes volver a la barra con tu favorito. |
| 2 | Espera 45 segundos hasta que la barra se oculte. Pulsa OK una vez. | La barra reaparece y la aplicación seleccionada sigue cerrada. |
| 3 | Inicia la importación y busca la carpeta de prueba. | ¿Puedes seleccionarla? Si falta el selector o no puedes avanzar, anota dónde te quedaste y pasa al punto 6. |
| 4 | Previsualiza la foto, cancela y repite la operación confirmándola. | Al cancelar se conserva el fondo anterior. Al confirmar se aplica la foto elegida. |
| 5 | Intenta exportar el recibo y pásalo manualmente al ordenador. | ¿Puede verificarlo el asistente con el envío original? Indica si falta la opción de exportar. |
| 6 | Pon el dispositivo en reposo, reactívalo, abre Glass TV y pulsa Inicio. | Comprueba si se conservan los favoritos y el fondo y si Inicio vuelve a la pantalla de Amazon. |

[Comunica el fallo](https://github.com/ivandrafilms/ivandra-glass-tv-community/issues/new?template=bug.md) con el modelo, la versión de Fire OS, la versión de la aplicación y el primer paso que falló. Omite archivos personales, números de serie, rutas, recibos y registros del dispositivo.
