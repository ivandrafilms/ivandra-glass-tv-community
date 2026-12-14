# Esquemas incluidos en el asistente de Windows

Estos dos ficheros deben coincidir byte a byte con los de [contracts](../../../contracts). Se comprueban al construir el ejecutable y en su autodiagnóstico.

| Esquema | SHA-256 |
| --- | --- |
| Manifiesto | `23783e944f5d480b6f2d53b4c3282d070806af0a1daef51348e177c59b5b7ad2` |
| Recibo | `4981e3f2615724a9944624c4173aebb0424eaafc2c4df66f6c9e0a4ab30a7010` |

Los esquemas en [photo-contract](../../../photo-contract/schemas) expresan las mismas reglas con otra serialización. Sus huellas son distintas. La prueba [test_schema_provenance.py](../../tests/test_schema_provenance.py) contrasta las dos versiones.
