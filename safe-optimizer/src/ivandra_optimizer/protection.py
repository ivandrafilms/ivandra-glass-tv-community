"""Paquetes protegidos por la política de solo lectura. En v0.1 solo se ETIQUETAN en el informe.

La lista es inicial y debe validarse con el inventario real del AFTMM antes de cualquier
fase de escritura. Nunca se usa para deshabilitar nada.
"""

from __future__ import annotations

from typing import Tuple

EXACT = {
    "com.amazon.tv.launcher": "Amazon Home: regla del proyecto, no desactivar",
    "com.amazon.tv.settings.v2": "Ajustes del sistema",
    "com.amazon.tv.settings": "Ajustes del sistema",
    "com.amazon.firebat": "Prime Video",
    "com.amazon.avod": "Prime Video",
    "com.amazon.avod.thirdpartyclient": "Prime Video",
    "com.netflix.ninja": "Netflix",
    "com.amazon.firetv.youtube": "YouTube",
    "com.google.android.youtube.tv": "YouTube",
    "com.amazon.bueller.photos": "Amazon Photos",
    "com.amazon.device.software.ota": "Actualizaciones del sistema (OTA)",
    "com.amazon.device.software.ota.override": "Actualizaciones del sistema (OTA)",
    "com.android.bluetooth": "Bluetooth / mando",
    "com.android.providers.settings": "Base de datos de ajustes",
    "com.android.systemui": "Interfaz del sistema",
    "android": "Núcleo del sistema",
}

KEYWORDS = [
    ("bluetooth", "Bluetooth / mando"),
    ("wifi", "Wi-Fi"),
    ("wireless", "Wi-Fi"),
    ("connectivity", "Conectividad"),
    ("cec", "HDMI-CEC"),
    ("hdmi", "HDMI"),
    ("remote", "Mando a distancia"),
    ("inputmethod", "Teclado / entrada"),
    (".ota", "Actualizaciones del sistema (OTA)"),
    ("photos", "Fotos"),
    ("netflix", "Netflix"),
    ("youtube", "YouTube"),
]


def protection_for(package: str) -> Tuple[bool, str]:
    if package in EXACT:
        return True, EXACT[package]
    low = package.lower()
    for kw, why in KEYWORDS:
        if kw in low:
            return True, why
    return False, ""
