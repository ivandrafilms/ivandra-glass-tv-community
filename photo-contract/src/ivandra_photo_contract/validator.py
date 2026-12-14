"""Photo Exchange v0.2.0: manifiesto, directorio de intercambio, recibo y estado en Windows.

Orden de comprobación del manifiesto: tamaño → BOM/UTF-8 → JSON sin claves duplicadas →
protocol/version → esquema estricto → perfil alpha (exactamente una foto) → archivos exactos →
tamaños → SHA-256 → JPEG real (baseline, RGB, sin metadatos) → dimensiones. Nunca escribe.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from PIL import Image

PROTOCOL = "ivandra-photo"
RECEIPT_PROTOCOL = "ivandra-photo-receipt"
VERSION = "0.2.0"

MANIFEST_MAX_BYTES = 16 * 1024
RECEIPT_MAX_BYTES = 4 * 1024
MAX_PHOTO_BYTES = 2 * 1024 * 1024
WIDTH, HEIGHT = 1920, 1080
MAX_PHOTOS = 3          # capacidad de diseño del esquema
ALPHA_PHOTOS = 1        # alcance cerrado de la primera alpha

UUID4_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
CREATED_BY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,63}$")

MANIFEST_KEYS = {"protocol", "version", "transferId", "createdBy", "photos"}
PHOTO_KEYS = {"id", "file", "mime", "width", "height", "bytes", "sha256"}
RECEIPT_KEYS = {"protocol", "version", "transferId", "manifestSha256", "status", "code", "photos"}
RECEIPT_PHOTO_KEYS = {"id", "code"}

CODES = (
    "OK", "BAD_VERSION", "BAD_MANIFEST", "TOO_LARGE", "HASH_MISMATCH", "BAD_IMAGE", "BAD_DIMENSIONS",
    "NO_PERMISSION", "USER_CANCELLED", "STORAGE_ERROR", "CONFLICT", "TOO_MANY_PHOTOS",
)
ACCEPTED, ALREADY_ACCEPTED, REJECTED = "ACCEPTED", "ALREADY_ACCEPTED", "REJECTED"

# Estados que muestra Windows (decisión de Dirección §7)
IMPORT_PENDING_ACK = "IMPORT_PENDING_ACK"
MANUAL_REPORTED_NO_MACHINE_ACK = "MANUAL_REPORTED_NO_MACHINE_ACK"
ACK_INVALID = "ACK_INVALID"
VERIFIED_ACCEPTED = "VERIFIED_ACCEPTED"
VERIFIED_ALREADY_ACCEPTED = "VERIFIED_ALREADY_ACCEPTED"
VERIFIED_REJECTED = "VERIFIED_REJECTED"


class ContractError(Exception):
    def __init__(self, code: str, detail: str = "", photo: Optional[str] = None):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail, self.photo = code, detail, photo


@dataclass
class Result:
    status: str
    code: str
    detail: str = ""
    transfer_id: Optional[str] = None
    manifest_sha256: Optional[str] = None
    photos: List[Dict[str, str]] = field(default_factory=list)

    @property
    def correlation_code(self) -> Optional[str]:
        """Solo correlación visual: Windows lo conoce antes de enviar. NUNCA prueba recepción."""
        if not self.manifest_sha256:
            return None
        h = self.manifest_sha256[:8].upper()
        return f"{h[:4]}-{h[4:]}"


def _no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ContractError("BAD_MANIFEST", f"clave duplicada: {k}")
        d[k] = v
    return d


def _is_int(v) -> bool:
    # Sin coerción: ni bool, ni 1080.0, ni "1080" (JSON Schema draft-07 sí aceptaría 1080.0).
    return isinstance(v, int) and not isinstance(v, bool)


def _load_strict(raw: bytes, limit: int, what: str) -> dict:
    if len(raw) > limit:
        raise ContractError("BAD_MANIFEST", f"{what} de {len(raw)} bytes supera {limit}")
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ContractError("BAD_MANIFEST", "BOM no permitido")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_dupes,
                          parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    except ContractError:
        raise
    except (UnicodeDecodeError, ValueError) as exc:
        raise ContractError("BAD_MANIFEST", f"JSON no válido: {exc}") from None
    if not isinstance(data, dict):
        raise ContractError("BAD_MANIFEST", "la raíz debe ser un objeto")
    return data


# ----------------------------------------------------------------------------- manifiesto


def parse_manifest(raw: bytes, alpha: bool = True) -> dict:
    """Devuelve el manifiesto validado o lanza ContractError con el código del contrato."""
    m = _load_strict(raw, MANIFEST_MAX_BYTES, "manifiesto")
    if m.get("protocol") != PROTOCOL or m.get("version") != VERSION:
        raise ContractError("BAD_VERSION", f"{m.get('protocol')!r} {m.get('version')!r}")
    if set(m) != MANIFEST_KEYS:
        raise ContractError("BAD_MANIFEST", f"claves inesperadas o ausentes: {sorted(set(m) ^ MANIFEST_KEYS)}")
    if not isinstance(m["transferId"], str) or not UUID4_RE.match(m["transferId"]):
        raise ContractError("BAD_MANIFEST", "transferId debe ser UUID v4 en minúscula")
    if not isinstance(m["createdBy"], str) or not CREATED_BY_RE.match(m["createdBy"]):
        raise ContractError("BAD_MANIFEST", "createdBy: ASCII de producto/versión, 1–64 caracteres")
    photos = m["photos"]
    if not isinstance(photos, list) or not photos:
        raise ContractError("BAD_MANIFEST", "photos debe ser una lista no vacía")
    if len(photos) > MAX_PHOTOS:
        raise ContractError("TOO_MANY_PHOTOS", f"{len(photos)} fotos (máximo del esquema {MAX_PHOTOS})")
    if alpha and len(photos) > ALPHA_PHOTOS:
        raise ContractError("TOO_MANY_PHOTOS", f"{len(photos)} fotos; la alpha admite exactamente {ALPHA_PHOTOS}")
    for i, p in enumerate(photos, 1):
        ref = f"p{i}"
        if not isinstance(p, dict):
            raise ContractError("BAD_MANIFEST", "cada foto debe ser un objeto", ref)
        if set(p) != PHOTO_KEYS:
            raise ContractError("BAD_MANIFEST", f"claves en {ref}: {sorted(set(p) ^ PHOTO_KEYS)}", ref)
        # Correspondencia por índice: photos[0] = p1/photo-1.jpg, etc. Impide ids repetidos.
        if p["id"] != ref or p["file"] != f"photo-{i}.jpg":
            raise ContractError("BAD_MANIFEST", f"se esperaba {ref}/photo-{i}.jpg, llegó {p['id']!r}/{p['file']!r}", ref)
        if p["mime"] != "image/jpeg":
            raise ContractError("BAD_MANIFEST", "mime debe ser image/jpeg", ref)
        for k in ("width", "height", "bytes"):
            if not _is_int(p[k]):
                raise ContractError("BAD_MANIFEST", f"{k} debe ser entero JSON", ref)
        if p["width"] != WIDTH or p["height"] != HEIGHT:
            raise ContractError("BAD_DIMENSIONS", f"declara {p['width']}x{p['height']}", ref)
        if p["bytes"] > MAX_PHOTO_BYTES:
            raise ContractError("TOO_LARGE", f"declara {p['bytes']} bytes", ref)
        if p["bytes"] < 1:
            raise ContractError("BAD_MANIFEST", "bytes debe ser ≥ 1", ref)
        if not isinstance(p["sha256"], str) or not SHA_RE.match(p["sha256"]):
            raise ContractError("BAD_MANIFEST", "sha256: 64 hex en minúscula", ref)
    return m


# ----------------------------------------------------------------------------- JPEG

_FORBIDDEN_MARKERS = {0xE1: "EXIF/XMP", 0xE2: "ICC/FlashPix", 0xED: "IPTC", 0xFE: "comentario"}


def jpeg_segments(data: bytes) -> List[int]:
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("no empieza por SOI")
    i, markers = 2, []
    while i < len(data):
        if data[i] != 0xFF:
            raise ValueError("estructura de segmentos rota")
        while i < len(data) and data[i] == 0xFF:
            i += 1
        if i >= len(data):
            raise ValueError("final inesperado")
        marker = data[i]
        i += 1
        markers.append(marker)
        if marker == 0xDA:
            return markers
        if 0xD0 <= marker <= 0xD9 or marker == 0x01:
            continue
        if i + 2 > len(data):
            raise ValueError("segmento truncado")
        seglen = int.from_bytes(data[i:i + 2], "big")
        if seglen < 2:
            raise ValueError("longitud de segmento inválida")
        i += seglen
    raise ValueError("sin SOS")


def check_jpeg(data: bytes, ref: str) -> None:
    try:
        markers = jpeg_segments(data)
    except ValueError as exc:
        raise ContractError("BAD_IMAGE", f"JPEG no válido: {exc}", ref) from None
    if not data.endswith(b"\xff\xd9"):
        raise ContractError("BAD_IMAGE", "JPEG truncado (sin EOI)", ref)
    for mk in markers:
        if mk in _FORBIDDEN_MARKERS:
            raise ContractError("BAD_IMAGE", f"metadatos no permitidos: {_FORBIDDEN_MARKERS[mk]}", ref)
    if 0xC0 not in markers:
        raise ContractError("BAD_IMAGE", "solo JPEG baseline (SOF0)", ref)
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.size != (WIDTH, HEIGHT):
                raise ContractError("BAD_DIMENSIONS", f"{im.size[0]}x{im.size[1]}", ref)
            if im.mode != "RGB":
                raise ContractError("BAD_IMAGE", f"modo de color {im.mode}", ref)
            im.load()
    except ContractError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ContractError("BAD_IMAGE", f"no se puede decodificar: {exc}", ref) from None


# ----------------------------------------------------------------------------- directorio


def validate_dir(path: Path, alpha: bool = True) -> Result:
    """Valida un directorio de intercambio. ``receipt.json`` se ignora (no forma parte del lote)."""
    path = Path(path)
    mpath = path / "manifest.json"
    if not mpath.is_file() or mpath.is_symlink():
        return Result(REJECTED, "BAD_MANIFEST", "falta manifest.json")
    raw = mpath.read_bytes()
    msha = hashlib.sha256(raw).hexdigest()
    tid = None
    try:
        m = parse_manifest(raw, alpha=alpha)
        tid = m["transferId"]
        expected = {"manifest.json"} | {p["file"] for p in m["photos"]}
        present = {p.name for p in path.iterdir()} - {"receipt.json"}
        if present != expected:
            raise ContractError("BAD_MANIFEST", f"archivos inesperados o ausentes: {sorted(present ^ expected)}")
        out = []
        for p in m["photos"]:
            fp = path / p["file"]
            if fp.is_symlink() or not fp.is_file():
                raise ContractError("BAD_MANIFEST", "enlace o archivo no regular", p["id"])
            if fp.stat().st_size > MAX_PHOTO_BYTES:
                raise ContractError("TOO_LARGE", f"{fp.stat().st_size} bytes", p["id"])
            data = fp.read_bytes()
            if len(data) != p["bytes"] or hashlib.sha256(data).hexdigest() != p["sha256"]:
                raise ContractError("HASH_MISMATCH", "tamaño o SHA-256 distintos", p["id"])
            check_jpeg(data, p["id"])
            out.append({"id": p["id"], "code": "OK"})
    except ContractError as exc:
        if tid is None:
            try:
                tid = json.loads(raw).get("transferId") if UUID4_RE.match(str(json.loads(raw).get("transferId"))) else None
            except Exception:  # noqa: BLE001
                tid = None
        return Result(REJECTED, exc.code, exc.detail, tid, msha,
                      [{"id": exc.photo, "code": exc.code}] if exc.photo else [])
    return Result(ACCEPTED, "OK", "", tid, msha, out)


class AcceptedLedger:
    """Modelo de referencia de idempotencia (transferId → SHA-256 de los bytes del manifiesto)."""

    def __init__(self) -> None:
        self._seen: Dict[str, str] = {}

    def import_dir(self, path: Path) -> Result:
        r = validate_dir(path)
        if r.status != ACCEPTED:
            return r
        prev = self._seen.get(r.transfer_id)
        if prev is None:
            self._seen[r.transfer_id] = r.manifest_sha256
            return r
        if prev == r.manifest_sha256:
            return Result(ALREADY_ACCEPTED, "OK", "", r.transfer_id, r.manifest_sha256, r.photos)
        return Result(REJECTED, "CONFLICT", "mismo transferId con otro manifiesto", r.transfer_id, r.manifest_sha256)


def receipt_for(result: Result) -> dict:
    """Recibo que emitiría Android para un resultado correlacionable (solo para fixtures)."""
    return {
        "protocol": RECEIPT_PROTOCOL,
        "version": VERSION,
        "transferId": result.transfer_id,
        "manifestSha256": result.manifest_sha256,
        "status": result.status,
        "code": result.code,
        "photos": result.photos,
    }


# ----------------------------------------------------------------------------- recibo


def parse_receipt(raw: bytes) -> dict:
    """Valida el recibo por sí solo. Lanza ContractError (code BAD_MANIFEST = recibo malformado)."""
    r = _load_strict(raw, RECEIPT_MAX_BYTES, "recibo")
    if r.get("protocol") != RECEIPT_PROTOCOL or r.get("version") != VERSION:
        raise ContractError("BAD_VERSION", f"recibo {r.get('protocol')!r} {r.get('version')!r}")
    if set(r) != RECEIPT_KEYS:
        raise ContractError("BAD_MANIFEST", f"claves del recibo: {sorted(set(r) ^ RECEIPT_KEYS)}")
    if not isinstance(r["transferId"], str) or not UUID4_RE.match(r["transferId"]):
        raise ContractError("BAD_MANIFEST", "transferId del recibo no válido")
    if not isinstance(r["manifestSha256"], str) or not SHA_RE.match(r["manifestSha256"]):
        raise ContractError("BAD_MANIFEST", "manifestSha256 no válido")
    if r["status"] not in (ACCEPTED, ALREADY_ACCEPTED, REJECTED):
        raise ContractError("BAD_MANIFEST", f"status {r['status']!r}")
    if r["code"] not in CODES:
        raise ContractError("BAD_MANIFEST", f"code {r['code']!r}")
    ph = r["photos"]
    if not isinstance(ph, list) or len(ph) > MAX_PHOTOS:
        raise ContractError("BAD_MANIFEST", "photos del recibo")
    ids = []
    for p in ph:
        if not isinstance(p, dict) or set(p) != RECEIPT_PHOTO_KEYS:
            raise ContractError("BAD_MANIFEST", "foto del recibo con claves incorrectas")
        if p["id"] not in ("p1", "p2", "p3") or p["code"] not in CODES:
            raise ContractError("BAD_MANIFEST", f"foto del recibo {p!r}")
        ids.append(p["id"])
    if len(set(ids)) != len(ids):
        raise ContractError("BAD_MANIFEST", "ids repetidos en el recibo")
    if r["status"] in (ACCEPTED, ALREADY_ACCEPTED):
        if r["code"] != "OK" or not ph or any(p["code"] != "OK" for p in ph):
            raise ContractError("BAD_MANIFEST", f"{r['status']} exige code OK en todo")
    elif r["code"] == "OK":
        raise ContractError("BAD_MANIFEST", "REJECTED no puede llevar code OK")
    return r


@dataclass
class AckStatus:
    status: str
    detail: str = ""
    code: Optional[str] = None


def classify_ack(manifest_raw: bytes, receipt_raw: Optional[bytes], manual_report: bool = False) -> AckStatus:
    """Estado que Windows puede declarar para un envío, a partir del recibo REAL leído.

    ``manifest_raw`` son los bytes exactos del manifiesto que Windows envió.
    """
    if receipt_raw is None:
        if manual_report:
            return AckStatus(MANUAL_REPORTED_NO_MACHINE_ACK, "el usuario informa, sin recibo de máquina")
        return AckStatus(IMPORT_PENDING_ACK, "no hay recibo")
    try:
        r = parse_receipt(receipt_raw)
    except ContractError as exc:
        return AckStatus(ACK_INVALID, f"recibo malformado: {exc.detail}")
    try:
        m = json.loads(manifest_raw)
    except ValueError:
        return AckStatus(ACK_INVALID, "manifiesto de origen ilegible")
    if r["transferId"] != m.get("transferId"):
        return AckStatus(ACK_INVALID, "transferId distinto (recibo de otra transferencia)")
    if r["manifestSha256"] != hashlib.sha256(manifest_raw).hexdigest():
        return AckStatus(ACK_INVALID, "manifestSha256 distinto (recibo desfasado o de otro manifiesto)")
    sent = [p["id"] for p in m.get("photos", [])]
    got = [p["id"] for p in r["photos"]]
    if r["status"] in (ACCEPTED, ALREADY_ACCEPTED):
        if got != sent:
            return AckStatus(ACK_INVALID, f"fotos del recibo {got} ≠ enviadas {sent}")
        return AckStatus(VERIFIED_ACCEPTED if r["status"] == ACCEPTED else VERIFIED_ALREADY_ACCEPTED, "", "OK")
    if any(g not in sent for g in got):
        return AckStatus(ACK_INVALID, f"el recibo cita fotos no enviadas: {got}")
    return AckStatus(VERIFIED_REJECTED, "", r["code"])
