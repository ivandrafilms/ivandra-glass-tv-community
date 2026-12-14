"""Fixtures SINTÉTICOS de Photo Exchange v0.2.0 (degradados y ruido; sin personas).

Uso: python -m ivandra_photo_contract.fixtures <carpeta_salida>

- ``exchange/<caso>/``: directorio de intercambio + ``exchange/<caso>.expected.json``
  ({phase, status, code}) con el resultado que debe dar el importador.
- ``receipts/<caso>.json`` + ``.expected.json``: recibos Android frente al manifiesto
  ``exchange/valido-1``, con el estado que Windows puede declarar.
- ``sequences.json``: idempotencia (ALREADY_ACCEPTED, CONFLICT).
Cancelación, permisos y espacio son pruebas de integración en el dispositivo: no se fabrican.
"""

from __future__ import annotations

import hashlib
import io
import json
import random
import tempfile
import sys
from pathlib import Path

from PIL import Image

from .validator import RECEIPT_PROTOCOL, VERSION, receipt_for, validate_dir

TID = {
    "t1": "5dabf743-eec5-4d89-b413-8a13cd1966bc",
    "t2": "0f2c6a1e-3b7d-4c58-9e21-6d4f8a0b1c2d",
    "t3": "8e1d2c3b-4a5f-4e6d-a7b8-c9d0e1f2a3b4",
}
CREATED_BY = "ivandra-windows/0.2.0-fixture"


def synthetic_jpeg(seed: int, size=(1920, 1080), quality=88, **save_kw) -> bytes:
    rnd = random.Random(seed)
    c1 = tuple(rnd.randrange(30, 220) for _ in range(3))
    c2 = tuple(rnd.randrange(30, 220) for _ in range(3))
    grad = Image.linear_gradient("L").resize(size)
    im = Image.composite(Image.new("RGB", size, c1), Image.new("RGB", size, c2), grad)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, subsampling=2, optimize=False, progressive=False, **save_kw)
    return buf.getvalue()


def noise_jpeg(seed: int) -> bytes:
    rnd = random.Random(seed)
    im = Image.frombytes("RGB", (1920, 1080), rnd.randbytes(1920 * 1080 * 3))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=100, subsampling=0)
    return buf.getvalue()


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def photo_entry(i: int, photo: bytes, **over) -> dict:
    e = {"id": f"p{i}", "file": f"photo-{i}.jpg", "mime": "image/jpeg", "width": 1920, "height": 1080,
         "bytes": len(photo), "sha256": _sha(photo)}
    e.update(over)
    return e


def manifest(tid: str, photos: list, **over) -> dict:
    m = {"protocol": "ivandra-photo", "version": VERSION, "transferId": tid, "createdBy": CREATED_BY,
         "photos": [photo_entry(i, p) for i, p in enumerate(photos, 1)]}
    m.update(over)
    return m


def dump(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8")


def _expected(path: Path, **kw) -> None:
    path.write_text(json.dumps(kw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(out: Path) -> dict:
    """Generate into an empty folder. Identical re-runs leave all files untouched."""
    out = Path(out)
    if out.is_symlink() or getattr(out, "is_junction", lambda: False)():
        raise FileExistsError("Elige una carpeta de salida sin enlaces.")
    out.mkdir(parents=True, exist_ok=True)
    if not any(out.iterdir()):
        return _generate(out)

    # Never clear a caller-supplied path. Compare with a fresh set in a private
    # temporary directory so unrelated, incomplete or modified data survives.
    with tempfile.TemporaryDirectory(prefix="ivandra-check-") as tmp:
        expected = Path(tmp)
        index = _generate(expected)
        if _same_tree(out, expected):
            return index
    raise FileExistsError("La carpeta contiene otros datos. Elige una carpeta vacía.")


def _same_tree(actual: Path, expected: Path) -> bool:
    if {p.name for p in actual.iterdir()} != {p.name for p in expected.iterdir()}:
        return False
    for reference in expected.iterdir():
        candidate = actual / reference.name
        if candidate.is_symlink() or getattr(candidate, "is_junction", lambda: False)():
            return False
        if reference.is_dir():
            if not candidate.is_dir() or not _same_tree(candidate, reference):
                return False
        elif (not candidate.is_file()
              or candidate.stat().st_size != reference.stat().st_size
              or candidate.read_bytes() != reference.read_bytes()):
            return False
    return True


def _generate(out: Path) -> dict:
    ex, rc = out / "exchange", out / "receipts"
    ex.mkdir(parents=True)
    rc.mkdir()
    ok1, ok2, ok3 = (synthetic_jpeg(s) for s in (1, 2, 3))
    small = synthetic_jpeg(5, size=(1919, 1080))
    exif = synthetic_jpeg(6, exif=b"Exif\x00\x00II*\x00\x08\x00\x00\x00\x00\x00")
    pb = io.BytesIO()
    Image.open(io.BytesIO(ok1)).save(pb, "JPEG", quality=88, progressive=True)
    prog = pb.getvalue()
    gb = io.BytesIO()
    Image.new("L", (1920, 1080), 128).save(gb, "JPEG")
    gray = gb.getvalue()
    big = noise_jpeg(7)
    assert len(big) > 2 * 1024 * 1024
    trunc = ok1[: len(ok1) // 2]
    t = TID["t1"]
    cases = []

    def case(name, files, phase, status, code, note=""):
        d = ex / name
        d.mkdir()
        for fn, content in files.items():
            (d / fn).write_bytes(content)
        _expected(ex / f"{name}.expected.json", case=name, phase=phase, status=status, code=code, note=note)
        cases.append(name)

    def one(name, m, photo, phase, status, code, note=""):
        case(name, {"manifest.json": dump(m) if isinstance(m, dict) else m, "photo-1.jpg": photo},
             phase, status, code, note)

    # válidos
    one("valido-1", manifest(t, [ok1]), ok1, "completo", "ACCEPTED", "OK", "caso base alpha")
    one("valido-1-otra", manifest(TID["t2"], [ok2]), ok2, "completo", "ACCEPTED", "OK", "segunda transferencia: sustituye el fondo")
    case("valido-1-con-recibo-previo", {"manifest.json": dump(manifest(TID["t3"], [ok3])), "photo-1.jpg": ok3,
                                        "receipt.json": b"{}"}, "completo", "ACCEPTED", "OK", "receipt.json no forma parte del lote")
    # manifiesto
    one("json-malformado", b'{"protocol": "ivandra-photo",', ok1, "manifiesto", "REJECTED", "BAD_MANIFEST")
    one("clave-duplicada", dump(manifest(t, [ok1])).replace(b'"createdBy"', b'"createdBy": "x",\n  "createdBy"', 1), ok1,
        "manifiesto", "REJECTED", "BAD_MANIFEST")
    one("bom", b"\xef\xbb\xbf" + dump(manifest(t, [ok1])), ok1, "manifiesto", "REJECTED", "BAD_MANIFEST")
    one("no-utf8", dump(manifest(t, [ok1], createdBy="ivandra")).replace(b'"ivandra"', b'"ivandr\xe1"'), ok1,
        "manifiesto", "REJECTED", "BAD_MANIFEST")
    big_manifest = dump(manifest(t, [ok1])).rstrip(b"}") + b',"x":"' + b"a" * 16400 + b'"}'
    one("manifiesto-mayor-16KiB", big_manifest, ok1, "manifiesto", "REJECTED", "BAD_MANIFEST")
    one("nan", dump(manifest(t, [ok1])).replace(b'"width": 1920', b'"width": NaN'), ok1, "manifiesto", "REJECTED", "BAD_MANIFEST")
    # versión
    one("version-0.1.0", manifest(t, [ok1], version="0.1.0"), ok1, "version", "REJECTED", "BAD_VERSION")
    one("version-rc2", manifest(t, [ok1], version="0.2.0-RC2"), ok1, "version", "REJECTED", "BAD_VERSION")
    one("protocolo-recibo", manifest(t, [ok1], protocol=RECEIPT_PROTOCOL), ok1, "version", "REJECTED", "BAD_VERSION")
    # esquema
    one("clave-desconocida", manifest(t, [ok1], slot=1), ok1, "esquema", "REJECTED", "BAD_MANIFEST", "slot retirado")
    m = manifest(t, [ok1]); m["photos"][0]["fit"] = "cover"
    one("clave-foto-desconocida", m, ok1, "esquema", "REJECTED", "BAD_MANIFEST", "fit ya no existe")
    m = manifest(t, [ok1]); m["protectedZones"] = []
    one("zonas-en-transporte", m, ok1, "esquema", "REJECTED", "BAD_MANIFEST", "config visual va aparte")
    m = manifest(t, [ok1]); del m["createdBy"]
    one("falta-createdBy", m, ok1, "esquema", "REJECTED", "BAD_MANIFEST")
    one("createdBy-personal", manifest(t, [ok1], createdBy="Prueba Á"), ok1, "esquema", "REJECTED", "BAD_MANIFEST", "no ASCII")
    one("createdBy-65", manifest(t, [ok1], createdBy="a" * 65), ok1, "esquema", "REJECTED", "BAD_MANIFEST")
    one("uuid-mayusculas", manifest(t.upper(), [ok1]), ok1, "esquema", "REJECTED", "BAD_MANIFEST")
    one("uuid-v1", manifest("5dabf743-eec5-1d89-b413-8a13cd1966bc", [ok1]), ok1, "esquema", "REJECTED", "BAD_MANIFEST")
    m = manifest(t, [ok1]); m["photos"][0]["width"] = 1920.0
    one("entero-con-decimal", m, ok1, "esquema", "REJECTED", "BAD_MANIFEST", "draft-07 lo aceptaría: comprobación imperativa")
    m = manifest(t, [ok1]); m["photos"][0]["bytes"] = str(len(ok1))
    one("entero-como-texto", m, ok1, "esquema", "REJECTED", "BAD_MANIFEST")
    m = manifest(t, [ok1]); m["photos"][0]["id"] = "p2"; m["photos"][0]["file"] = "photo-2.jpg"
    case("indice-no-corresponde", {"manifest.json": dump(m), "photo-2.jpg": ok1}, "esquema", "REJECTED", "BAD_MANIFEST", "photos[0] debe ser p1")
    m = manifest(t, [ok1]); m["photos"][0]["file"] = "../photo-1.jpg"
    one("ruta-en-nombre", m, ok1, "esquema", "REJECTED", "BAD_MANIFEST")
    m = manifest(t, [ok1]); m["photos"][0]["sha256"] = m["photos"][0]["sha256"].upper()
    one("sha-mayusculas", m, ok1, "esquema", "REJECTED", "BAD_MANIFEST")
    one("photos-vacio", manifest(t, []), ok1, "esquema", "REJECTED", "BAD_MANIFEST")
    case("dos-fotos-en-alpha", {"manifest.json": dump(manifest(t, [ok1, ok2])), "photo-1.jpg": ok1, "photo-2.jpg": ok2},
         "esquema", "REJECTED", "TOO_MANY_PHOTOS", "el esquema lo admite, la alpha no")
    m = manifest(t, [ok1, ok2, ok3]); m["photos"].append(photo_entry(4, ok1, id="p4", file="photo-4.jpg"))
    case("cuatro-fotos", {"manifest.json": dump(m)}, "esquema", "REJECTED", "TOO_MANY_PHOTOS")
    m = manifest(t, [small]); m["photos"][0]["width"] = 1919
    one("dimensiones-declaradas", m, small, "esquema", "REJECTED", "BAD_DIMENSIONS")
    m = manifest(t, [big])
    one("bytes-declarados-excedidos", m, big, "limites", "REJECTED", "TOO_LARGE", "más de 2 MiB")
    # archivos
    case("archivo-extra", {"manifest.json": dump(manifest(t, [ok1])), "photo-1.jpg": ok1, "otra.jpg": ok2},
         "archivos", "REJECTED", "BAD_MANIFEST")
    case("falta-foto", {"manifest.json": dump(manifest(t, [ok1]))}, "archivos", "REJECTED", "BAD_MANIFEST")
    case("parcial-sin-manifiesto", {"photo-1.jpg": ok1}, "archivos", "REJECTED", "BAD_MANIFEST", "staging .partial incompleto")
    # hash
    m = manifest(t, [ok1]); m["photos"][0]["sha256"] = "0" * 64
    one("hash-cambiado", m, ok1, "hash", "REJECTED", "HASH_MISMATCH")
    m = manifest(t, [ok1]); m["photos"][0]["bytes"] = len(ok1) - 1
    one("bytes-no-coinciden", m, ok1, "hash", "REJECTED", "HASH_MISMATCH")
    # imagen
    one("jpeg-truncado", manifest(t, [trunc]), trunc, "imagen", "REJECTED", "BAD_IMAGE")
    one("dimensiones-ocultas", manifest(t, [small]), small, "imagen", "REJECTED", "BAD_DIMENSIONS", "el manifiesto miente")
    one("exif-presente", manifest(t, [exif]), exif, "imagen", "REJECTED", "BAD_IMAGE")
    one("progresivo", manifest(t, [prog]), prog, "imagen", "REJECTED", "BAD_IMAGE")
    one("escala-de-grises", manifest(t, [gray]), gray, "imagen", "REJECTED", "BAD_IMAGE")

    # ---------------------------------------------------------------- recibos
    base_raw = (ex / "valido-1" / "manifest.json").read_bytes()
    ok_r = receipt_for(validate_dir(ex / "valido-1"))
    rcases = []

    def rec(name, body, windows_status, note=""):
        (rc / f"{name}.json").write_bytes(body if isinstance(body, bytes) else dump(body))
        _expected(rc / f"{name}.expected.json", case=name, against="exchange/valido-1/manifest.json",
                  windows_status=windows_status, note=note)
        rcases.append(name)

    def r_(**over):
        d = json.loads(json.dumps(ok_r))
        d.update(over)
        return d

    rec("aceptado", ok_r, "VERIFIED_ACCEPTED")
    rec("ya-aceptado", r_(status="ALREADY_ACCEPTED"), "VERIFIED_ALREADY_ACCEPTED")
    rec("rechazado-correlacionable", r_(status="REJECTED", code="USER_CANCELLED", photos=[]), "VERIFIED_REJECTED")
    rec("rechazado-conflicto", r_(status="REJECTED", code="CONFLICT", photos=[]), "VERIFIED_REJECTED")
    rec("rechazado-con-foto", r_(status="REJECTED", code="BAD_IMAGE", photos=[{"id": "p1", "code": "BAD_IMAGE"}]), "VERIFIED_REJECTED")
    rec("desfasado-otro-transferId", r_(transferId=TID["t2"]), "ACK_INVALID", "recibo de otra transferencia")
    rec("desfasado-otro-hash", r_(manifestSha256=_sha(b"otro")), "ACK_INVALID", "mismo id, otro manifiesto")
    rec("hash-reserializado", r_(manifestSha256=_sha(json.dumps(json.loads(base_raw), separators=(",", ":")).encode())),
        "ACK_INVALID", "hash sobre JSON reserializado, no bytes originales")
    rec("aceptado-foto-no-ok", r_(photos=[{"id": "p1", "code": "BAD_IMAGE"}]), "ACK_INVALID")
    rec("aceptado-sin-fotos", r_(photos=[]), "ACK_INVALID")
    rec("aceptado-code-no-ok", r_(code="STORAGE_ERROR"), "ACK_INVALID")
    rec("rechazado-code-ok", r_(status="REJECTED"), "ACK_INVALID")
    rec("foto-no-enviada", r_(photos=[{"id": "p2", "code": "OK"}]), "ACK_INVALID")
    rec("rechazado-foto-no-enviada", r_(status="REJECTED", code="BAD_IMAGE", photos=[{"id": "p3", "code": "BAD_IMAGE"}]), "ACK_INVALID")
    rec("ids-repetidos", r_(photos=[{"id": "p1", "code": "OK"}, {"id": "p1", "code": "OK"}]), "ACK_INVALID")
    rec("clave-extra", r_(importedAt="2026-10-23T22:00:00Z"), "ACK_INVALID")
    rec("clave-duplicada", dump(ok_r).replace(b'"status"', b'"status": "REJECTED",\n  "status"', 1), "ACK_INVALID")
    rec("protocolo-manifiesto", r_(protocol="ivandra-photo"), "ACK_INVALID")
    rec("version-distinta", r_(version="0.2.1"), "ACK_INVALID")
    rec("status-desconocido", r_(status="DONE"), "ACK_INVALID")
    rec("code-desconocido", r_(status="REJECTED", code="TIMEOUT"), "ACK_INVALID")
    rec("mayor-4KiB", dump(ok_r)[:-2] + b', "x": "' + b"a" * 4200 + b'"}', "ACK_INVALID")
    rec("bom", b"\xef\xbb\xbf" + dump(ok_r), "ACK_INVALID")
    rec("json-malformado", b'{"protocol": "ivandra-photo-receipt"', "ACK_INVALID")

    seq = [
        {"name": "reintento-identico", "steps": [["valido-1", "ACCEPTED", "OK"], ["valido-1", "ALREADY_ACCEPTED", "OK"]]},
        {"name": "conflicto-mismo-id", "steps": [["valido-1", "ACCEPTED", "OK"], ["mismo-id-otro-manifiesto", "REJECTED", "CONFLICT"]]},
        {"name": "sustitucion", "steps": [["valido-1", "ACCEPTED", "OK"], ["valido-1-otra", "ACCEPTED", "OK"]],
         "note": "alpha: la segunda sustituye el fondo activo tras su commit"},
    ]
    m = manifest(t, [ok2])
    one("mismo-id-otro-manifiesto", m, ok2, "completo", "ACCEPTED", "OK", "válido solo; CONFLICT tras valido-1")
    (out / "sequences.json").write_text(json.dumps(seq, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "LEEME.md").write_text(
        "# Fixtures SINTÉTICOS · IVANDRA Photo Exchange v0.2.0\n\n"
        "Formato único `ivandra-photo` 0.2.0 (`photos[]`, exactamente una foto en la alpha). Imágenes = degradados "
        "o ruido generados por código, sin personas. `exchange/` = directorios de intercambio con su resultado "
        "esperado del importador; `receipts/` = recibos Android frente a `exchange/valido-1/manifest.json` con el "
        "estado que Windows puede declarar; `sequences.json` = idempotencia y sustitución. Cancelación, permisos y "
        "espacio se prueban en integración. Regenerar: `python -m ivandra_photo_contract.fixtures`. Los bytes JPEG "
        "pueden variar con la versión de Pillow; manifiestos y resultados se recalculan.\n",
        encoding="utf-8",
    )
    return {"exchange": cases, "receipts": rcases, "sequences": [s["name"] for s in seq]}


if __name__ == "__main__":  # pragma: no cover
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "fixtures")
    try:
        r = build(target)
    except FileExistsError as exc:
        sys.exit(str(exc))
    print(f"{len(r['exchange'])} intercambios, {len(r['receipts'])} recibos, {len(r['sequences'])} secuencias en {target}")
