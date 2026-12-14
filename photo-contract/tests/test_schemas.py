"""Contraste con los JSON Schema exactos de Dirección (schemas/*.json).

Demuestra que los casos válidos cumplen el esquema y documenta qué rechazos dependen
de comprobaciones imperativas que el esquema no expresa (no son fallos del validador).
"""

import hashlib
import json
from pathlib import Path

import pytest

jsonschema = pytest.importorskip("jsonschema")

from ivandra_photo_contract.fixtures import build  # noqa: E402

SCHEMAS = Path(__file__).resolve().parents[1] / "schemas"
EXPECTED_SHA = {
    "photo-manifest-v0.2.0.schema.json": "b1199743ba403ccc745e1a4ded6a31dfb4ae23dfeba1d68138086f6651b9a68e",
    "photo-receipt-v0.2.0.schema.json": "869f198af3884e6e54da24955031903bb5266379f6cab54949f538ee1f69e11d",
}
# Rechazados por el validador pero ACEPTADOS por el JSON Schema: requieren código imperativo.
MANIFEST_SCHEMA_GAPS = {"entero-con-decimal", "indice-no-corresponde", "dos-fotos-en-alpha"}
RECEIPT_SCHEMA_GAPS = {"ids-repetidos", "foto-no-enviada", "rechazado-foto-no-enviada",
                       "desfasado-otro-transferId", "desfasado-otro-hash", "hash-reserializado"}


def _v(name):
    return jsonschema.Draft7Validator(json.loads((SCHEMAS / name).read_text(encoding="utf-8")))


def test_schema_files_are_direction_originals():
    for name, sha in EXPECTED_SHA.items():
        assert hashlib.sha256((SCHEMAS / name).read_bytes()).hexdigest() == sha, name


@pytest.fixture(scope="module")
def fx(tmp_path_factory):
    root = tmp_path_factory.mktemp("s")
    return root, build(root)


def _json(p):
    try:
        return json.loads(p.read_bytes().decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None


def test_manifests_vs_schema(fx):
    root, idx = fx
    v = _v("photo-manifest-v0.2.0.schema.json")
    for name in idx["exchange"]:
        exp = json.loads((root / "exchange" / f"{name}.expected.json").read_text(encoding="utf-8"))
        mp = root / "exchange" / name / "manifest.json"
        if not mp.exists():
            continue
        data = _json(mp)
        ok_schema = data is not None and v.is_valid(data)
        if exp["status"] == "ACCEPTED":
            assert ok_schema, name
        elif name in MANIFEST_SCHEMA_GAPS:
            assert ok_schema, f"{name}: se esperaba hueco del esquema"


def test_receipts_vs_schema(fx):
    root, idx = fx
    v = _v("photo-receipt-v0.2.0.schema.json")
    for name in idx["receipts"]:
        exp = json.loads((root / "receipts" / f"{name}.expected.json").read_text(encoding="utf-8"))
        data = _json(root / "receipts" / f"{name}.json")
        ok_schema = data is not None and v.is_valid(data)
        if exp["windows_status"].startswith("VERIFIED"):
            assert ok_schema, name
        elif name in RECEIPT_SCHEMA_GAPS:
            assert ok_schema, f"{name}: se esperaba hueco del esquema"
