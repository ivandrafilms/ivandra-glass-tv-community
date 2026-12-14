"""Huella de identidad y comprobación de estabilidad (solo lectura).

Idea tomada del legado de Work (Ivandra.Core.psm1: Read-IvandraIdentity / Assert-IvandraTarget),
reimplementada sin ninguna operación de escritura: solo vuelve a leer ``getprop``.

- La identidad es el número de serie físico + modelo + compilación; nunca una IP.
- Al terminar el análisis se vuelve a leer y se compara: si el equipo cambió a mitad del
  informe (otro dispositivo en el mismo serial/IP, reinicio a otra build), el informe se marca
  como no fiable.
- El perfil de firmware registrado por Work (Android 7.1.2, API 25, NS6711/5908) es una
  referencia histórica NO verificada: se informa de la coincidencia, no bloquea la lectura.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

from .adb import Runner
from .device import parse_getprop

FINGERPRINT_PROPS = (
    "ro.serialno",
    "ro.product.model",
    "ro.product.device",
    "ro.build.display.id",
    "ro.build.version.incremental",
    "ro.build.version.sdk",
)

# Registrado por Work en su legado; pendiente de confirmar con el primer informe real.
WORK_RECORDED_PROFILE = {"release": "7.1.2", "sdk": "25", "build_token": "NS6711", "incremental": "5908"}


def fingerprint(props: Dict[str, str]) -> Dict[str, str]:
    return {k: (props.get(k) or "").strip() for k in FINGERPRINT_PROPS}


@dataclass
class IdentityCheck:
    stable: bool
    changed: List[str] = field(default_factory=list)
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


def verify_stable(runner: Runner, serial: str, initial: Dict[str, str]) -> IdentityCheck:
    """Relee getprop y compara la huella. Un fallo de lectura cuenta como NO estable."""
    try:
        now = fingerprint(parse_getprop(runner.run(["-s", serial, "shell", "getprop"])))
    except Exception as exc:  # noqa: BLE001 - cualquier fallo invalida la garantía
        return IdentityCheck(False, [], f"no se pudo releer la identidad: {exc}")
    before = fingerprint(initial)
    changed = [k for k in FINGERPRINT_PROPS if before[k] != now[k]]
    return IdentityCheck(not changed, changed)


@dataclass
class FirmwareProfile:
    release: str
    sdk: str
    display_id: str
    incremental: str
    matches_work_record: bool
    mismatches: List[str]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["referencia"] = "perfil registrado por Work (NS6711/5908), no verificado en hardware"
        return d


def firmware_profile(props: Dict[str, str]) -> FirmwareProfile:
    rel = (props.get("ro.build.version.release") or "").strip()
    sdk = (props.get("ro.build.version.sdk") or "").strip()
    disp = (props.get("ro.build.display.id") or "").strip()
    inc = (props.get("ro.build.version.incremental") or "").strip()
    ref = WORK_RECORDED_PROFILE
    mism = []
    if rel != ref["release"]:
        mism.append(f"Android {rel or '?'} (Work registró {ref['release']})")
    if sdk != ref["sdk"]:
        mism.append(f"API {sdk or '?'} (Work registró {ref['sdk']})")
    if ref["build_token"] not in disp:
        mism.append(f"compilación {disp or '?'} (Work registró {ref['build_token']})")
    if ref["incremental"] not in disp and inc != ref["incremental"]:
        mism.append(f"incremental {inc or '?'} (Work registró {ref['incremental']})")
    return FirmwareProfile(rel, sdk, disp, inc, not mism, mism)
