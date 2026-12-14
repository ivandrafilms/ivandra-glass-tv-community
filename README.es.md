# ![IVANDRA Glass TV Community](docs/glass-tv.svg)

<p align="center">
  <a href="README.md"><strong>English</strong></a> ·
  <a href="#pruébalo-sin-televisor">Probar la demo</a> ·
  <a href="CONTRIBUTING.md">Compilación y pruebas</a> ·
  <a href="docs/PRIVACY.md">Privacidad</a> ·
  <a href="LICENSE">MIT</a>
</p>

**Un menú para Fire TV Stick 4K que deja sitio a tus fotos.** Elige hasta seis aplicaciones favoritas. Tras 45 segundos sin tocar el mando, la barra se oculta. La primera pulsación la recupera sin abrir ninguna aplicación.

![Prueba en Android con reloj y seis aplicaciones de ejemplo sobre un paisaje al anochecer](android/evidence/ui07/main-api28.png)

*Versión en desarrollo · Imagen de una prueba en Android API 28 con aplicaciones y paisaje simulados. Falta probarla en un Fire TV Stick de primera generación.*

## Del ordenador al televisor

1. **Encuadra la foto en Windows.** El [asistente](windows-assistant/) permite revisar el recorte 16∶9 y crea un JPEG de 1920 × 1080 sin los metadatos de origen. Conservas el archivo original intacto.
2. **Elige el fondo en el televisor.** Pasa la carpeta manualmente, abre [Glass TV](android/) como cualquier otra aplicación y selecciona la carpeta. Revisa la foto antes de confirmarla. La aplicación Android carece de permiso de Internet. El botón de inicio sigue abriendo la pantalla de Amazon.
3. **Comprueba la entrega.** Si el televisor permite exportar el recibo, cárgalo en el asistente. El código corto identifica la operación, pero por sí solo no confirma la entrega.

## Pruébalo sin televisor

¿Qué ocurre si cambia un solo byte de la foto? Abre un entorno virtual con Python 3.12 en la carpeta principal del proyecto y ejecuta estos comandos.

```bash
python -m pip install "Pillow>=10"
python tools/demo.py
```

| Paso | Resultado esperado |
| --- | --- |
| El asistente prepara una imagen de prueba y espera confirmación | `IMPORT_PENDING_ACK` |
| El validador comprueba el paquete | `ACCEPTED` |
| El recibo simulado corresponde a ese envío | `VERIFIED_ACCEPTED` |
| El validador detecta el cambio de un byte | `HASH_MISMATCH` |

**La última discrepancia es intencionada.** Si todo ha ido bien, verás `OK` al final. La demo borra los archivos temporales y funciona sin conectarse a ningún dispositivo.

## Qué queda por probar

¿Puedes elegir una carpeta local usando solo el mando? El modelo de referencia es el **Fire TV Stick 4K de primera generación (AFTMM, API 25)**. La [guía de pruebas con el mando](docs/REMOTE.md#castellano) cubre la navegación, la importación, la exportación del recibo y la vuelta del reposo. De momento, el encuadre se ajusta en el ordenador.

Puedes [comunicar un fallo](https://github.com/ivandrafilms/ivandra-glass-tv-community/issues/new?template=bug.md) en castellano o en inglés. Utiliza una imagen de prueba y evita publicar fotos personales, rutas de archivos o registros del dispositivo.

## Para desarrolladores

| Componente | Por dónde empezar |
| --- | --- |
| [Aplicación Android](android/) | Mantén pulsado OK en el catálogo para elegir favoritos. Ajusta la posición y la opacidad de la barra. |
| [Asistente de Windows](windows-assistant/) | Prepara una imagen por paquete y comprueba su recibo en el ordenador. |
| [Photo Exchange 0.2.0](photo-contract/) | Compara los lectores de Python y Android con [68 casos compartidos](android/launcher/src/test/resources/shared/photo-exchange-fixtures-v0.2.0/). |
| [Safe Optimizer](safe-optimizer/) | Explora el diagnóstico opcional de solo lectura con un dispositivo simulado. |

**Pruebas automáticas** · [Compilación y pruebas de Android](https://github.com/ivandrafilms/ivandra-glass-tv-community/actions/workflows/build-android.yml) · [Pruebas de Windows y Linux y empaquetado](https://github.com/ivandrafilms/ivandra-glass-tv-community/actions/workflows/build-windows.yml)

Mantenimiento a cargo de [@ivandrafilms](https://github.com/ivandrafilms). El código propio se distribuye bajo [licencia MIT](LICENSE). Consulta las [licencias de terceros](docs/THIRD_PARTY.md) antes de redistribuir compilaciones.
