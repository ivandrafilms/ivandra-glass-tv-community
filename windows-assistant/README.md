# IVANDRA GLASS TV · Asistente Windows v0.3.0-alpha3 (offline)

Prepara una foto para el fondo de la tele y deja un paquete **Photo Exchange 0.2.0** verificado en el PC. **No contacta con la TV ni con el Stick**: no usa ADB ni red y no hace transferencias. El contrato 0.2.0 se usa tal cual, mediante `../photo-contract`, sin modificarlo.

## Cuatro pantallas
1. **Elegir**: JPEG o PNG, con selector o arrastrando el archivo. La original se lee en memoria y nunca se modifica, copia ni mueve.
2. **Encuadrar**: recorte 16:9 tipo *cover*. Se mueve con el ratón o las flechas (Mayús = más rápido), se acerca con la rueda o + / −, y C centra. Al lado hay una previsualización «Así se verá en la TV». Una foto vertical muestra un aviso rojo («pueden quedar personas fuera») y exige marcar «He revisado el encuadre» antes de confirmar. Siempre se puede volver Atrás o Cancelar.
3. **Comprobar**: orientación EXIF, conversión a sRGB, Lanczos a 1920×1080, JPEG baseline sin metadatos y ≤ 2 MiB (la calidad baja por escalones si hace falta). El paquete se escribe en `.partial-<id>`, se valida con el validador oficial 0.2.0 y con el JSON Schema, y después se publica.
4. **Estado**: muestra «Preparada · sin confirmación de la TV» (`IMPORT_PENDING_ACK`, **nunca** «importada»), el código de correlación, «Cargar recibo de la TV…» (→ `VERIFIED_*` o `ACK_INVALID`) y «La he visto en la TV» (→ `MANUAL_REPORTED_NO_MACHINE_ACK`).

Datos en `Documentos\IVANDRA\`: `paquetes\<transferId>\` y `envios.json`. El registro no guarda la ruta ni el nombre de la foto original.

## Código
`prepare.py` (M1, imagen) · `package.py` (M1, paquete) · `ledger.py` (M2, registro y recibos) · `gui/` (M3) · `cli.py` (soporte) · `packaging/` (M4).

## Pruebas (solo imágenes sintéticas)
```
pip install -r packaging/requirements-build.txt
QT_QPA_PLATFORM=offscreen python -m pytest -v tests
```
## Ejecutable portable (M4)
La [compilación automatizada](CI-WINDOWS.md) genera el ejecutable. La alternativa local es `packaging\build_windows.ps1`, con los mismos pasos. El ejecutable lleva Python 3.12, Qt/PySide6, Pillow, jsonschema, el validador y los esquemas dentro: el PC final no necesita Python. Autocomprobación: `IVANDRA-Asistente.exe --cli selftest --out informe.json`.

## Esquemas empaquetados
El .exe lleva los bytes originales de Dirección: `packaging/direccion-schemas/` (SHA-256 manifest `23783e94…`, receipt `4981e3f2…`). Consulta la [procedencia de los esquemas](packaging/direccion-schemas/PROCEDENCIA.md). La copia de `photo-contract/schemas` está re-serializada, es equivalente y no se empaqueta.
