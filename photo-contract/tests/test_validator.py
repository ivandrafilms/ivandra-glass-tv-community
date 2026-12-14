import hashlib
import io
import json

import pytest
from PIL import Image

from ivandra_photo_contract.fixtures import TID, dump, manifest, synthetic_jpeg
from ivandra_photo_contract.validator import (
    ACK_INVALID,
    IMPORT_PENDING_ACK,
    MANUAL_REPORTED_NO_MACHINE_ACK,
    VERIFIED_ACCEPTED,
    ContractError,
    check_jpeg,
    classify_ack,
    jpeg_segments,
    parse_manifest,
    parse_receipt,
    receipt_for,
    validate_dir,
)

OK = synthetic_jpeg(1)


def _write(d, m, files):
    d.mkdir()
    (d / "manifest.json").write_bytes(m if isinstance(m, bytes) else dump(m))
    for k, v in files.items():
        (d / k).write_bytes(v)
    return d


def test_valid(tmp_path):
    r = validate_dir(_write(tmp_path / "x", manifest(TID["t1"], [OK]), {"photo-1.jpg": OK}))
    assert (r.status, r.code, r.transfer_id) == ("ACCEPTED", "OK", TID["t1"])
    assert r.photos == [{"id": "p1", "code": "OK"}]


def test_schema_capacity_three_allowed_outside_alpha():
    raw = dump(manifest(TID["t1"], [OK, OK, OK]))
    assert len(parse_manifest(raw, alpha=False)["photos"]) == 3
    with pytest.raises(ContractError) as e:
        parse_manifest(raw)
    assert e.value.code == "TOO_MANY_PHOTOS"


def test_rejected_result_keeps_transfer_id_for_correlation(tmp_path):
    m = manifest(TID["t1"], [OK])
    m["photos"][0]["sha256"] = "0" * 64
    r = validate_dir(_write(tmp_path / "x", m, {"photo-1.jpg": OK}))
    assert r.code == "HASH_MISMATCH" and r.transfer_id == TID["t1"]


def test_missing_manifest(tmp_path):
    (tmp_path / "x").mkdir()
    r = validate_dir(tmp_path / "x")
    assert r.code == "BAD_MANIFEST" and r.transfer_id is None


@pytest.mark.parametrize("raw,code", [
    (b"[]", "BAD_MANIFEST"),
    (b"\xff\xfe", "BAD_MANIFEST"),
    (b'{"protocol":"ivandra-photo","version":"0.2"}', "BAD_VERSION"),
    (b'{"protocol":"ivandra-photo","version":"0.2.0","x":Infinity}', "BAD_MANIFEST"),
])
def test_parse_manifest_errors(raw, code):
    with pytest.raises(ContractError) as e:
        parse_manifest(raw)
    assert e.value.code == code


def test_bool_is_not_int():
    m = manifest(TID["t1"], [OK])
    m["photos"][0]["bytes"] = True
    with pytest.raises(ContractError):
        parse_manifest(dump(m))


def test_symlink_photo_rejected(tmp_path):
    outside = tmp_path / "fuera.jpg"
    outside.write_bytes(OK)
    d = _write(tmp_path / "x", manifest(TID["t1"], [OK]), {})
    try:
        (d / "photo-1.jpg").symlink_to(outside)
    except OSError:
        pytest.skip("sin permiso para enlaces simbólicos (Windows)")
    assert validate_dir(d).code == "BAD_MANIFEST"


def test_jpeg_garbage_and_png():
    for bad in (b"", b"GIF89a", b"\xff\xd8\x00\x00"):
        with pytest.raises(ValueError):
            jpeg_segments(bad)
    buf = io.BytesIO()
    Image.new("RGB", (1920, 1080)).save(buf, "PNG")
    with pytest.raises(ContractError) as e:
        check_jpeg(buf.getvalue(), "p1")
    assert e.value.code == "BAD_IMAGE"


def test_validator_never_writes(tmp_path):
    d = _write(tmp_path / "x", manifest(TID["t1"], [OK]), {"photo-1.jpg": OK})
    before = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in d.iterdir()}
    validate_dir(d)
    assert {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in d.iterdir()} == before
    assert not (d / "receipt.json").exists()


# --- recibo y estado en Windows ---------------------------------------------------------------

def _pair(tmp_path):
    d = _write(tmp_path / "x", manifest(TID["t1"], [OK]), {"photo-1.jpg": OK})
    return (d / "manifest.json").read_bytes(), receipt_for(validate_dir(d))


def test_no_receipt_is_pending_never_success(tmp_path):
    mraw, _ = _pair(tmp_path)
    assert classify_ack(mraw, None).status == IMPORT_PENDING_ACK
    assert classify_ack(mraw, None, manual_report=True).status == MANUAL_REPORTED_NO_MACHINE_ACK


def test_correlation_code_is_not_a_receipt(tmp_path):
    mraw, rec = _pair(tmp_path)
    code = validate_dir(tmp_path / "x").correlation_code
    assert code and classify_ack(mraw, code.encode()).status == ACK_INVALID


def test_real_receipt_verifies(tmp_path):
    mraw, rec = _pair(tmp_path)
    assert classify_ack(mraw, dump(rec)).status == VERIFIED_ACCEPTED
    assert parse_receipt(dump(rec))["manifestSha256"] == hashlib.sha256(mraw).hexdigest()


def test_receipt_compact_serialisation_also_valid(tmp_path):
    mraw, rec = _pair(tmp_path)
    assert classify_ack(mraw, json.dumps(rec, separators=(",", ":")).encode()).status == VERIFIED_ACCEPTED


def test_receipt_against_modified_manifest_bytes_is_invalid(tmp_path):
    mraw, rec = _pair(tmp_path)
    assert classify_ack(mraw + b"\n", dump(rec)).status == ACK_INVALID
