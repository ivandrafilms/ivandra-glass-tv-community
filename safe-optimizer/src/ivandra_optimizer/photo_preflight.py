"""Preflight del intercambio de fotos (SOLO LECTURA).

Responde, con datos ya recogidos, a las preguntas abiertas del contrato de fotos
(PHOTO_CONTRACT_DRAFT_v0.1): ¿hay un selector SAF candidato?, ¿cuánto espacio libre hay en el
almacenamiento compartido?, ¿qué nivel de API tiene el dispositivo? No ejecuta ninguna escritura,
no crea carpetas y no comprueba rutas de staging: eso exige autorización expresa y otra fase.
Que un paquete esté instalado NO demuestra que sea utilizable con el mando; hay que probarlo en el dispositivo.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import List, Optional

from .collectors import Mount, Package

# Paquetes que suelen implementar el selector del Storage Access Framework.
SAF_PICKER_PACKAGES = ("com.android.documentsui", "com.google.android.documentsui")
# Capacidad teórica del esquema: 3 fotos. La versión alfa admite una por paquete y se pide margen holgado (staging + copia privada).
PHOTO_MAX_BYTES = 2 * 1024 * 1024
MAX_PHOTOS = 3
REQUIRED_FREE_KB = 64 * 1024  # 64 MiB de margen recomendado
SHARED_MOUNT_HINTS = ("/storage/emulated", "/sdcard", "/mnt/shell/emulated", "/storage/self/primary")


@dataclass
class PhotoPreflight:
    api_level: Optional[int]
    saf_picker: str  # "presente" | "ausente" | "sin_inventario"
    saf_packages_found: List[str] = field(default_factory=list)
    saf_packages_disabled: List[str] = field(default_factory=list)
    shared_mount: Optional[str] = None
    shared_free_kb: Optional[int] = None
    shared_space_ok: Optional[bool] = None
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _api_level(props: dict) -> Optional[int]:
    try:
        return int(str(props.get("ro.build.version.sdk", "")).strip())
    except ValueError:
        return None


def find_shared_mount(storage: List[Mount]) -> Optional[Mount]:
    for m in storage:
        if m.mountpoint.startswith(SHARED_MOUNT_HINTS) or m.filesystem.startswith(SHARED_MOUNT_HINTS):
            return m
    return None


def evaluate(props: dict, packages: List[Package], storage: List[Mount]) -> PhotoPreflight:
    api = _api_level(props)
    if not packages:
        saf, found, disabled = "sin_inventario", [], []
    else:
        by_name = {p.name: p for p in packages}
        found = [n for n in SAF_PICKER_PACKAGES if n in by_name]
        disabled = [n for n in found if by_name[n].disabled]
        saf = "presente" if [n for n in found if n not in disabled] else "ausente"
    pf = PhotoPreflight(api_level=api, saf_picker=saf, saf_packages_found=found, saf_packages_disabled=disabled)
    shared = find_shared_mount(storage)
    if shared is not None:
        pf.shared_mount = shared.mountpoint
        pf.shared_free_kb = shared.avail_kb
        pf.shared_space_ok = shared.avail_kb >= REQUIRED_FREE_KB
    if api is not None and api < 21:
        pf.notes.append("API inferior a 21: el selector de carpetas SAF no existe en esta versión.")
    if saf == "presente":
        pf.notes.append("Hay un selector SAF instalado; comprueba si funciona con el mando.")
    elif saf == "ausente":
        pf.notes.append("No hay selector SAF habilitado: hace falta una alternativa para seleccionar carpetas.")
    if disabled:
        pf.notes.append("Selector SAF instalado pero deshabilitado: no se rehabilita desde aquí.")
    if shared is None:
        pf.notes.append("No se ha podido medir el almacenamiento compartido.")
    elif not pf.shared_space_ok:
        pf.notes.append("Espacio compartido insuficiente para el staging con margen (se recomiendan 64 MiB).")
    return pf
