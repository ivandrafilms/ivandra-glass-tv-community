# IVANDRA Glass TV Community

**Versión de desarrollo para Fire TV Stick 4K de primera generación**

[English](README.md) · [Pruebas y compilación](CONTRIBUTING.md) · [Privacidad](docs/PRIVACY.md)

Elige hasta seis aplicaciones favoritas y deja que tu foto ocupe la pantalla. Tras 45 segundos sin actividad, la barra se oculta. La primera pulsación del mando la recupera sin abrir una aplicación. Glass TV se abre como cualquier otra aplicación y conserva la pantalla de inicio de Amazon.

![Prueba de interfaz Android con seis aplicaciones simuladas sobre un paisaje](android/evidence/ui07/main-api28.png)

*Imagen de una prueba de Android con aplicaciones y fondo simulados. Falta comprobar el funcionamiento en el Fire TV físico.*

## Pruébalo sin televisor

En la carpeta principal del proyecto, abre un entorno virtual con Python 3.12 y ejecuta estos comandos.

```bash
python -m pip install "Pillow>=10"
python tools/demo.py
```

La demo genera una imagen de prueba, la encuadra a 1920 × 1080 y crea un paquete temporal. Comprueba que queda pendiente de confirmación, valida el paquete y simula un recibo correcto. Después cambia un byte de la imagen. Si aparece `HASH_MISMATCH` seguido de `OK`, el programa ha detectado el cambio. Al terminar elimina los archivos temporales.

## Cómo funciona

1. En [Android](android/), mantén pulsado OK en el catálogo para elegir las aplicaciones favoritas. Ajusta la posición de la barra y su opacidad.
2. En el [asistente de Windows](windows-assistant/), elige una foto, revisa el recorte 16:9 y prepara el paquete. La foto original se conserva.
3. [Photo Exchange](photo-contract/) comprueba la imagen y el manifiesto. El traslado de la carpeta es manual. En Android se previsualiza la imagen antes de aceptarla.
4. Si el dispositivo permite exportar el recibo, cárgalo en el asistente. El código corto identifica la operación, pero por sí solo no confirma la recepción.

[Safe Optimizer](safe-optimizer/) permite consultar datos del dispositivo en modo de solo lectura y dispone de una demostración con datos simulados.

## Qué queda por probar

El modelo objetivo es el AFTMM de primera generación, API 25. Falta comprobar con el mando físico la selección de carpetas en Fire OS, la navegación, la confirmación de la foto, la exportación del recibo y la vuelta del reposo. El encuadre en el televisor está pendiente de desarrollo. De momento, prepara el recorte en el ordenador.

Para comunicar un fallo, indica el modelo, la versión y los pasos para reproducirlo en la [plantilla de incidencias](.github/ISSUE_TEMPLATE/bug.md). Usa imágenes sintéticas y evita adjuntar datos personales.

El código propio de este repositorio se distribuye bajo la [licencia MIT](LICENSE). Los componentes de terceros conservan sus licencias. Consulta las [notas de terceros](docs/THIRD_PARTY.md) antes de redistribuir compilaciones.
