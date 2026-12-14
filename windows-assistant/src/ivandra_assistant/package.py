"""M1 · Paquete canónico Photo Exchange 0.2.0 en una carpeta LOCAL del PC.

Escribe en ``.partial-<transferId>``, valida con el validador oficial 0.2.0 (y con el JSON Schema
de Dirección si ``jsonschema`` está disponible) y solo entonces publica ``<transferId>/`` con un
renombrado local. Si algo falla, borra únicamente su propia carpeta parcial.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from ivandra_photo_contract.validator import parse_manifest, validate_dir

from . import CREATED_BY
from .prepare import TARGET_H, TARGET_W

try:  # opcional: segunda comprobación con el esquema exacto de Dirección
    import jsonschema
except ImportError:  # pragma: no cover
    jsonschema = None


class PackageError(Exception):
    pass


@dataclass
class PackageResult:
    transfer_id: str
    path: Path
    manifest_bytes: bytes
    manifest_sha256: str
    photo_sha256: str
    photo_bytes: int
    correlation_code: str
    checks: List[str]


def schema_dir() -> Optional[Path]:
    env = os.environ.get("IVANDRA_SCHEMAS")
    cands = [Path(env)] if env else []
    here = Path(__file__).resolve()
    # Preferencia: bytes originales de Dirección (packaging/direccion-schemas, ver PROCEDENCIA.md);
    # la copia re-serializada de photo-contract solo como respaldo semánticamente idéntico.
    cands += [here.parent / "schemas", here.parents[2] / "packaging" / "direccion-schemas",
              here.parents[3] / "photo-contract" / "schemas"]
    import sys
    if getattr(sys, "_MEIPASS", None):
        cands.insert(0, Path(sys._MEIPASS) / "schemas")
    for c in cands:
        if (c / "photo-manifest-v0.2.0.schema.json").is_file():
            return c
    return None


def manifest_bytes_for(transfer_id: str, jpeg: bytes) -> bytes:
    m = {
        "protocol": "ivandra-photo",
        "version": "0.2.0",
        "transferId": transfer_id,
        "createdBy": CREATED_BY,
        "photos": [{
            "id": "p1", "file": "photo-1.jpg", "mime": "image/jpeg",
            "width": TARGET_W, "height": TARGET_H,
            "bytes": len(jpeg), "sha256": hashlib.sha256(jpeg).hexdigest(),
        }],
    }
    return (json.dumps(m, ensure_ascii=True, indent=2) + "\n").encode("ascii")


def _write(path: Path, data: bytes) -> None:
    with open(path, "xb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())


# --- Publicación robusta en Windows (incidencia M5, 24-oct-2026) ---------------------------------
# En Windows, renombrar una carpeta falla con WinError 5 (acceso denegado) o 32 (en uso) si OTRO
# proceso mantiene abierto un fichero dentro de ella: el antivirus (Defender) analiza el JPEG recién
# escrito, el indexador de Windows Search, o OneDrive, cuando «Documentos» está sincronizado (valor
# por defecto en Windows 11). El asistente cierra todos sus handles antes (with/fsync), así que el
# bloqueo es ajeno y casi siempre dura poco. Se reintenta con espera creciente. Si el bloqueo
# persiste, se publica por copia verificada, con manifest.json siempre el último. Nunca se
# desactiva nada ni se piden permisos de administrador.
_RETRY_DELAYS = (0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.0, 1.0, 1.0)  # unos 6 s en total
_TRANSIENT_WINERRORS = {5, 32, 33}  # acceso denegado · compartición · bloqueo


def _is_transient_lock(exc: OSError) -> bool:
    if getattr(exc, "winerror", None) in _TRANSIENT_WINERRORS:
        return True
    return isinstance(exc, PermissionError)


def _sleep(seconds: float) -> None:  # separado para poder sustituirlo en las pruebas
    time.sleep(seconds)


def _publish(partial: Path, final: Path, mraw: bytes, checks: List[str]) -> None:
    """Pasa ``partial`` a ``final``. Primero intenta un renombrado atómico (con reintentos) y,
    si no es posible, recurre a una copia verificada. Nunca sobrescribe un ``final`` existente."""
    last: Optional[OSError] = None
    for i, delay in enumerate((0.0,) + _RETRY_DELAYS):
        if delay:
            _sleep(delay)
        if final.exists():
            raise PackageError("Ya existe un paquete con ese identificador.")
        try:
            os.replace(partial, final)
            if i:
                checks.append(f"Renombrado completado tras {i} reintento(s): otro programa estaba leyendo la foto")
            return
        except OSError as exc:
            if not _is_transient_lock(exc):
                raise
            last = exc
    # Bloqueo persistente: copia verificada; manifest.json se escribe el último y luego se revalida.
    final.mkdir()
    try:
        for name in ("photo-1.jpg", "manifest.json"):
            _write(final / name, (partial / name).read_bytes())
    except Exception:
        _rmtree_retry(final)
        raise
    if not _rmtree_retry(partial):
        checks.append(f"Aviso: la carpeta temporal {partial.name} no se pudo borrar; se puede eliminar a mano")
    checks.append("Publicado por copia verificada: otro programa mantenía abierta la carpeta temporal "
                  f"({last.__class__.__name__} {getattr(last, 'winerror', None) or last.errno})")


def _rmtree_retry(path: Path) -> bool:
    for delay in (0.0,) + _RETRY_DELAYS[:6]:
        if delay:
            _sleep(delay)
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return True
    return False


def build_package(jpeg: bytes, out_root: Path, transfer_id: Optional[str] = None) -> PackageResult:
    out_root = Path(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    tid = transfer_id or str(uuid.uuid4())
    final = out_root / tid
    partial = out_root / f".partial-{tid}"
    if final.exists() or partial.exists():
        raise PackageError("Ya existe un paquete con ese identificador.")
    partial.mkdir()
    try:
        mraw = manifest_bytes_for(tid, jpeg)
        parse_manifest(mraw)  # comprobación estricta antes de escribir nada más
        _write(partial / "photo-1.jpg", jpeg)
        _write(partial / "manifest.json", mraw)  # el manifiesto, siempre el último
        checks = _verify(partial, mraw)
        _publish(partial, final, mraw, checks)
        checks += _verify(final, mraw, again=True)
    except PackageError:
        _rmtree_retry(partial)
        raise
    except OSError as exc:
        _rmtree_retry(partial)
        raise PackageError(
            f"No se ha podido guardar el paquete en {out_root}: {exc}. Puede que la carpeta esté "
            "sincronizada (OneDrive) o que la esté analizando el antivirus. Espera unos segundos "
            "y vuelve a pulsar «Crear paquete».") from exc
    except Exception:
        _rmtree_retry(partial)
        raise
    r = validate_dir(final)
    return PackageResult(tid, final, mraw, hashlib.sha256(mraw).hexdigest(),
                         hashlib.sha256(jpeg).hexdigest(), len(jpeg), r.correlation_code, checks)


def _verify(folder: Path, mraw: bytes, again: bool = False) -> List[str]:
    r = validate_dir(folder)
    if r.status != "ACCEPTED":
        raise PackageError(f"El paquete no supera la validación 0.2.0: {r.code} {r.detail}")
    if (folder / "manifest.json").read_bytes() != mraw:
        raise PackageError("El manifiesto escrito no coincide byte a byte.")
    if again:
        return ["Paquete publicado y revalidado tras el renombrado"]
    checks = [
        "Manifiesto 0.2.0 estricto (UTF-8, ≤ 16 KiB, sin claves extra)",
        "JPEG baseline sRGB 1920×1080, sin metadatos",
        "Tamaño ≤ 2 MiB y SHA-256 coincidente",
        "Validador oficial Photo Exchange 0.2.0: ACEPTADO",
    ]
    sd = schema_dir()
    if jsonschema is not None and sd is not None:
        schema = json.loads((sd / "photo-manifest-v0.2.0.schema.json").read_text(encoding="utf-8"))
        errs = list(jsonschema.Draft7Validator(schema).iter_errors(json.loads(mraw)))
        if errs:
            raise PackageError(f"El manifiesto no cumple el JSON Schema: {errs[0].message}")
        checks.append("JSON Schema de Dirección: cumple")
    else:
        checks.append("JSON Schema de Dirección: no disponible en este equipo (validador oficial sí aplicado)")
    return checks
