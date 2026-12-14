# Photo Exchange 0.2.0

The two schemas in this folder are the reference serialization. The [Windows assistant](../windows-assistant/packaging/direccion-schemas/PROCEDENCIA.md) packages identical bytes. The validator in [photo-contract](../photo-contract/) uses semantically equivalent JSON with a different key order.

A schema check alone cannot verify actual JPEG dimensions, the contents of a file or its digest. Run `python tools/demo.py` from the repository root for a complete simulated exchange.
