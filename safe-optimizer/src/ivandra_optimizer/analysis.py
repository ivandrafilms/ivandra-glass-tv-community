"""Orquestación del análisis y observaciones. Nada de lo que se sugiere se ejecuta."""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from . import __version__
from .adb import AdbError, Runner
from .collectors import (
    MemoryInfo,
    Mount,
    Package,
    collect_animations,
    collect_display,
    collect_inventory,
    collect_memory,
    collect_shared_storage,
    collect_storage,
)
from .photo_preflight import PhotoPreflight, evaluate as evaluate_photo_preflight
from .device import DeviceInfo, Verdict
from .identity import FirmwareProfile, IdentityCheck, firmware_profile, verify_stable


class NotTargetError(PermissionError):
    pass


@dataclass
class Finding:
    level: str  # "info" | "aviso" | "importante"
    area: str
    text: str


@dataclass
class AnalysisResult:
    device: DeviceInfo
    generated_at: str
    packages: List[Package] = field(default_factory=list)
    memory: Optional[MemoryInfo] = None
    storage: List[Mount] = field(default_factory=list)
    animations: Dict[str, Optional[float]] = field(default_factory=dict)
    display: Dict[str, str] = field(default_factory=dict)
    shared_storage: List[Mount] = field(default_factory=list)
    photo_preflight: Optional[PhotoPreflight] = None
    identity_check: Optional[IdentityCheck] = None
    firmware: Optional[FirmwareProfile] = None
    findings: List[Finding] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    commands_run: int = 0
    commands_blocked: int = 0
    version: str = __version__


def build_findings(r: AnalysisResult) -> List[Finding]:
    f: List[Finding] = []
    ic = r.identity_check
    if ic is not None and not ic.stable:
        why = ic.error or ("cambió: " + ", ".join(ic.changed))
        f.append(Finding("importante", "Identidad", f"La identidad del equipo no se mantuvo durante el análisis ({why}). Informe NO fiable: repítelo."))
    fw = r.firmware
    if fw is not None:
        if fw.matches_work_record:
            f.append(Finding("info", "Firmware", "Coincide con el perfil que registró Work (Android 7.1.2, API 25, NS6711/5908)."))
        else:
            f.append(Finding("aviso", "Firmware", "Difiere del perfil que registró Work: " + "; ".join(fw.mismatches) + ". Hay que confirmarlo antes de cualquier fase futura."))
    if r.memory and r.memory.total_kb:
        avail_mb = round(r.memory.available_kb / 1024)
        if avail_mb < 250:
            f.append(Finding("importante", "RAM", f"Memoria disponible muy baja: {avail_mb} MB."))
        elif avail_mb < 450:
            f.append(Finding("aviso", "RAM", f"Memoria disponible justa: {avail_mb} MB."))
        else:
            f.append(Finding("info", "RAM", f"Memoria disponible: {avail_mb} MB."))
    for m in r.storage:
        if m.mountpoint == "/data":
            if m.used_pct >= 90:
                f.append(Finding("importante", "Almacenamiento", f"/data al {m.used_pct}%: poco espacio libre."))
            elif m.used_pct >= 75:
                f.append(Finding("aviso", "Almacenamiento", f"/data al {m.used_pct}%."))
            else:
                f.append(Finding("info", "Almacenamiento", f"/data al {m.used_pct}%."))
    if r.animations:
        effective = {k: (1.0 if v is None else v) for k, v in r.animations.items()}
        if all(v >= 1.0 for v in effective.values()):
            f.append(
                Finding(
                    "info",
                    "Animaciones",
                    "Escalas en 1.0 (valor de fábrica). Candidato para una fase futura "
                    "autorizada: 0.5. No se ha cambiado nada.",
                )
            )
        else:
            f.append(Finding("info", "Animaciones", "Escalas ya reducidas respecto al valor de fábrica."))
    if r.packages:
        third = [p for p in r.packages if not p.system]
        disabled = [p for p in r.packages if p.disabled]
        prot = [p for p in r.packages if p.protected]
        f.append(
            Finding(
                "info",
                "Aplicaciones",
                f"{len(r.packages)} paquetes: {len(third)} instalados por el usuario, "
                f"{len(disabled)} deshabilitados, {len(prot)} marcados como protegidos.",
            )
        )
        launcher = next((p for p in r.packages if p.name == "com.amazon.tv.launcher"), None)
        if launcher is None:
            f.append(Finding("aviso", "Aplicaciones", "No aparece com.amazon.tv.launcher (Amazon Home)."))
        elif launcher.disabled:
            f.append(Finding("importante", "Aplicaciones", "Amazon Home está deshabilitado: revisar."))
    pf = r.photo_preflight
    if pf is not None:
        saf_txt = {"presente": "selector SAF presente", "ausente": "sin selector SAF", "sin_inventario": "SAF sin datos"}[
            pf.saf_picker
        ]
        if pf.shared_free_kb is not None:
            space_txt = f"{round(pf.shared_free_kb / 1024)} MB libres en compartido"
        else:
            space_txt = "espacio compartido sin medir"
        level = "info" if pf.saf_picker == "presente" and pf.shared_space_ok else "aviso"
        f.append(Finding(level, "Intercambio de fotos", f"Preflight: {saf_txt}; {space_txt}. Nada se ha escrito."))
    return f


def analyze(runner: Runner, device: DeviceInfo, progress=None) -> AnalysisResult:
    """Analiza SOLO un dispositivo identificado como objetivo (AFTMM/mantis)."""
    if device.verdict != Verdict.TARGET:
        raise NotTargetError(
            f"El dispositivo {device.label} no es el objetivo AFTMM; análisis cancelado por seguridad."
        )
    start_log = len(runner.log)
    r = AnalysisResult(device=device, generated_at=_dt.datetime.now().astimezone().isoformat(timespec="seconds"))
    steps = [
        ("Inventario de aplicaciones", lambda: setattr(r, "packages", collect_inventory(runner, device.serial))),
        ("Memoria RAM", lambda: setattr(r, "memory", collect_memory(runner, device.serial))),
        ("Almacenamiento", lambda: setattr(r, "storage", collect_storage(runner, device.serial))),
        ("Escalas de animación", lambda: setattr(r, "animations", collect_animations(runner, device.serial))),
        ("Pantalla", lambda: setattr(r, "display", collect_display(runner, device.serial))),
        ("Almacenamiento compartido", lambda: setattr(r, "shared_storage", collect_shared_storage(runner, device.serial))),
    ]
    for i, (name, fn) in enumerate(steps, 1):
        if progress:
            progress(i, len(steps), name)
        try:
            fn()
        except AdbError as exc:
            r.errors.append(f"{name}: {exc}")
    r.photo_preflight = evaluate_photo_preflight(device.props, r.packages, r.shared_storage)
    r.firmware = firmware_profile(device.props)
    r.identity_check = verify_stable(runner, device.serial, device.props)
    r.findings = build_findings(r)
    new = runner.log[start_log:]
    r.commands_run = len([c for c in new if not c.blocked])
    r.commands_blocked = len([c for c in new if c.blocked])
    return r
