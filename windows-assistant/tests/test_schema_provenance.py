"""Procedencia de los esquemas: se empaquetan los bytes originales de Dirección."""
import hashlib
import json
from pathlib import Path

import jsonschema

from ivandra_assistant.package import manifest_bytes_for, schema_dir
from ivandra_assistant.selftest import ORIGINAL_SCHEMA_SHA256

ROOT = Path(__file__).resolve().parents[1]
ORIG = ROOT / "packaging" / "direccion-schemas"
HARK_COPY = ROOT.parent / "photo-contract" / "schemas"
HARK_COPY_SHA = {
    "photo-manifest-v0.2.0.schema.json": "b1199743ba403ccc745e1a4ded6a31dfb4ae23dfeba1d68138086f6651b9a68e",
    "photo-receipt-v0.2.0.schema.json": "869f198af3884e6e54da24955031903bb5266379f6cab54949f538ee1f69e11d",
}


def test_original_bytes_hashes():
    for n, h in ORIGINAL_SCHEMA_SHA256.items():
        assert hashlib.sha256((ORIG / n).read_bytes()).hexdigest() == h


def test_hark_copy_unchanged_and_semantically_identical():
    for n, h in HARK_COPY_SHA.items():
        assert hashlib.sha256((HARK_COPY / n).read_bytes()).hexdigest() == h
        assert json.loads((ORIG / n).read_bytes()) == json.loads((HARK_COPY / n).read_bytes())


def test_same_verdict_with_both_copies():
    good = json.loads(manifest_bytes_for("0f8fad5b-d9cb-469f-a165-70867728950e", b"\xff\xd8x\xff\xd9"))
    bad = dict(good, version="0.1.0")
    for n in ("photo-manifest-v0.2.0.schema.json",):
        for d in (ORIG, HARK_COPY):
            v = jsonschema.Draft7Validator(json.loads((d / n).read_bytes()))
            assert not list(v.iter_errors(good))
            assert list(v.iter_errors(bad))


def test_dev_schema_dir_prefers_originals(monkeypatch):
    monkeypatch.delenv("IVANDRA_SCHEMAS", raising=False)
    assert schema_dir() == ORIG
