# ivandra-photo-contract · Photo Exchange v0.2.0 (formato único)

Validador **offline** y fixtures **sintéticos** del contrato `ivandra-photo` 0.2.0: `photos[]`, con exactamente una foto por transferencia en la alpha. **Sin ADB, sin transporte y sin acceso a dispositivos.** Nunca escribe en el directorio validado.

- `validator.py`
  - `parse_manifest` / `validate_dir`: importador de referencia, todo o nada.
  - `parse_receipt`: recibo Android.
  - `classify_ack`: estado que Windows puede declarar (`IMPORT_PENDING_ACK`, `MANUAL_REPORTED_NO_MACHINE_ACK`, `ACK_INVALID`, `VERIFIED_*`). El código corto es solo `correlation_code`, nunca un acuse.
- `fixtures.py`: genera `exchange/` (41 casos), `receipts/` (24) y `sequences.json` (3).
- `schemas/`: copia exacta de los JSON Schema de Dirección (SHA comprobado en las pruebas). `tests/test_schemas.py` deja constancia de qué rechazos dependen de comprobaciones imperativas que el esquema no puede expresar.

```
pip install -r requirements-dev.txt
python -m pytest -v
PYTHONPATH=src python -m ivandra_photo_contract.fixtures salida/
```

Usa una carpeta vacía para generar casos. Si la carpeta ya contiene exactamente los mismos ejemplos, la operación conserva los archivos. Si contiene otros datos, el generador se detiene.
