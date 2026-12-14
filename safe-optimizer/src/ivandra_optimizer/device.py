"""Detección e identificación segura de dispositivos.

Regla del proyecto: el objetivo es exclusivamente el Fire TV Stick 4K de 1.ª generación
(modelo AFTMM, nombre de dispositivo «mantis»). Se identifica por número de serie +
propiedades del sistema, nunca solo por IP. Cualquier otro equipo (p. ej. la televisión
Xiaomi con Fire OS) se muestra pero se marca como NO OBJETIVO y no se analiza.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Dict, List

from .adb import Runner

TARGET_MODEL = "AFTMM"
TARGET_DEVICE = "mantis"

PROPS = [
    "ro.product.model",
    "ro.product.device",
    "ro.product.manufacturer",
    "ro.product.name",
    "ro.build.version.release",
    "ro.build.version.sdk",
    "ro.build.version.name",
    "ro.build.display.id",
    "ro.build.version.incremental",
    "ro.product.cpu.abi",
    "ro.serialno",
]


class Verdict(str, Enum):
    TARGET = "objetivo"            # AFTMM + mantis: se puede analizar
    SUSPICIOUS = "dudoso"          # coincide solo una de las dos propiedades
    OTHER = "no_objetivo"          # otro equipo: nunca se analiza
    UNAVAILABLE = "no_disponible"  # unauthorized / offline


@dataclass
class AdbDevice:
    serial: str
    state: str
    attrs: Dict[str, str] = field(default_factory=dict)


@dataclass
class DeviceInfo:
    serial: str
    state: str
    props: Dict[str, str] = field(default_factory=dict)
    verdict: Verdict = Verdict.UNAVAILABLE
    reason: str = ""

    @property
    def model(self) -> str:
        return self.props.get("ro.product.model", "")

    @property
    def label(self) -> str:
        manu = self.props.get("ro.product.manufacturer", "")
        name = f"{manu} {self.model}".strip() or "desconocido"
        return f"{name} · {mask_serial(self.serial)} · {self.verdict.value}"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["verdict"] = self.verdict.value
        return d


def mask_serial(serial: str) -> str:
    """Oculta el número de serie salvo los 4 últimos caracteres (para informes compartibles)."""
    if re.match(r"^(\d{1,3}\.){3}\d{1,3}:\d+$", serial):
        return serial  # una IP:puerto no es secreta y ayuda a identificar la conexión
    if len(serial) <= 4:
        return "*" * len(serial)
    return "*" * (len(serial) - 4) + serial[-4:]


def parse_devices(output: str) -> List[AdbDevice]:
    devices: List[AdbDevice] = []
    for line in output.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices") or line.startswith("*"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        attrs = {}
        for p in parts[2:]:
            if ":" in p:
                k, v = p.split(":", 1)
                attrs[k] = v
        devices.append(AdbDevice(serial, state, attrs))
    return devices


_GETPROP_LINE = re.compile(r"^\[(?P<k>[^\]]+)\]: \[(?P<v>.*)\]$")


def parse_getprop(output: str) -> Dict[str, str]:
    props: Dict[str, str] = {}
    for line in output.splitlines():
        m = _GETPROP_LINE.match(line.strip())
        if m:
            props[m.group("k")] = m.group("v")
    return props


def classify(props: Dict[str, str]) -> tuple[Verdict, str]:
    model = props.get("ro.product.model", "").strip()
    dev = props.get("ro.product.device", "").strip()
    if model == TARGET_MODEL and dev == TARGET_DEVICE:
        if not props.get("ro.serialno", "").strip():
            return Verdict.SUSPICIOUS, (
                "AFTMM/mantis sin número de serie físico (ro.serialno vacío): "
                "no se puede fijar su identidad, así que no se analiza."
            )
        return Verdict.TARGET, "Fire TV Stick 4K (1.ª gen) identificado por modelo y dispositivo."
    if model == TARGET_MODEL or dev == TARGET_DEVICE:
        return Verdict.SUSPICIOUS, (
            f"Coincidencia parcial (modelo={model or '?'}, dispositivo={dev or '?'}). "
            "No se analiza hasta confirmar la identidad."
        )
    return Verdict.OTHER, (
        f"Equipo distinto del objetivo (modelo={model or '?'}). "
        "Por seguridad no se analiza en este proyecto."
    )


def detect(runner: Runner) -> List[DeviceInfo]:
    """Lista los dispositivos ADB y clasifica cada uno. Solo lectura."""
    result: List[DeviceInfo] = []
    for d in parse_devices(runner.run(["devices", "-l"])):
        info = DeviceInfo(d.serial, d.state)
        if d.state != "device":
            info.verdict = Verdict.UNAVAILABLE
            info.reason = {
                "unauthorized": "Pendiente de autorizar: acepta la depuración en la pantalla de la tele.",
                "offline": "Dispositivo fuera de línea.",
            }.get(d.state, f"Estado ADB: {d.state}")
            result.append(info)
            continue
        # Una sola llamada a getprop (sin argumentos) y filtrado local: menos tráfico.
        allprops = parse_getprop(runner.run(["-s", d.serial, "shell", "getprop"]))
        info.props = {k: allprops.get(k, "") for k in PROPS}
        info.verdict, info.reason = classify(info.props)
        result.append(info)
    return result


def targets(devices: List[DeviceInfo]) -> List[DeviceInfo]:
    return [d for d in devices if d.verdict == Verdict.TARGET]
