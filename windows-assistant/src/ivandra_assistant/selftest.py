"""Autocomprobación del empaquetado (CI / soporte). Solo datos sintéticos, carpeta temporal.

Verifica que el ejecutable lleva dentro todo lo necesario —Pillow con littlecms, jsonschema con
los esquemas de Dirección, el validador Photo Exchange 0.2.0 y PySide6— y que el flujo completo
funciona sin Python instalado. Escribe un informe JSON y devuelve 0 solo si todo pasa.
"""

from __future__ import annotations

import io
import json
import os
import platform
import sys
import tempfile
import traceback
from pathlib import Path


# SHA-256 de los bytes originales de Dirección (packaging/direccion-schemas/PROCEDENCIA.md).
ORIGINAL_SCHEMA_SHA256 = {
    "photo-manifest-v0.2.0.schema.json": "23783e944f5d480b6f2d53b4c3282d070806af0a1daef51348e177c59b5b7ad2",
    "photo-receipt-v0.2.0.schema.json": "4981e3f2615724a9944624c4173aebb0424eaafc2c4df66f6c9e0a4ab30a7010",
}


def run(out: Path, gui: bool = True) -> int:
    results = []

    def check(name, fn):
        try:
            detail = fn()
            results.append({"check": name, "ok": True, "detail": detail})
        except Exception as exc:  # noqa: BLE001
            results.append({"check": name, "ok": False, "detail": f"{type(exc).__name__}: {exc}",
                            "trace": traceback.format_exc(limit=3)})

    tmp = Path(tempfile.mkdtemp(prefix="ivandra-selftest-"))

    def pillow():
        from PIL import Image, features
        assert features.check("jpg") and features.check("zlib"), "Pillow sin JPEG/PNG"
        assert features.check("littlecms2"), "Pillow sin littlecms2 (conversión sRGB)"
        import PIL
        return f"Pillow {PIL.__version__}"

    def schemas():
        import hashlib
        import jsonschema  # noqa: F401
        from .package import schema_dir
        sd = schema_dir()
        assert sd is not None, "esquemas de Dirección no incluidos"
        shas = {}
        for n in ORIGINAL_SCHEMA_SHA256:
            raw = (sd / n).read_bytes()
            json.loads(raw.decode("utf-8"))
            shas[n] = hashlib.sha256(raw).hexdigest()
        original = all(shas[n] == h for n, h in ORIGINAL_SCHEMA_SHA256.items())
        if getattr(sys, "frozen", False):
            assert original, f"el ejecutable no lleva los bytes originales de Dirección: {shas}"
        from importlib.metadata import version
        origen = "bytes originales de Dirección" if original else "copia re-serializada (equivalente)"
        return f"jsonschema {version('jsonschema')} · {origen} · " + ", ".join(f"{k[:14]} {v[:12]}" for k, v in shas.items())

    def validator():
        from ivandra_photo_contract import validator as v
        assert hasattr(v, "validate_dir") and hasattr(v, "classify_ack")
        return "ivandra_photo_contract.validator 0.2.0"

    def synthetic_png() -> Path:
        from PIL import Image, ImageDraw
        im = Image.linear_gradient("L").resize((2400, 3200)).convert("RGB")
        ImageDraw.Draw(im).ellipse([1000, 200, 1400, 600], fill=(255, 255, 255))
        p = tmp / "sintetica.png"
        im.save(p)
        return p

    def core():
        from .ledger import Ledger
        from .package import build_package
        from .prepare import Framing, load_source, prepare
        sp = load_source(synthetic_png())
        assert any(w.code == "VERTICAL" for w in sp.warnings)
        jpeg, q = prepare(sp, Framing(0.5, 0.2))
        res = build_package(jpeg, tmp / "home" / "paquetes")
        assert "JSON Schema de Dirección: cumple" in res.checks, res.checks
        led = Ledger(tmp / "home" / "envios.json")
        e = led.add_package(res)
        assert e["status"] == "IMPORT_PENDING_ACK" and not Ledger.is_confirmed(e)
        assert "importada" not in Ledger.label(e).lower()
        return f"paquete ACEPTADO, calidad {q}, {len(jpeg)} bytes"

    def qt():
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6 import __version__ as pv
        from PySide6.QtWidgets import QApplication
        from .gui.app import AssistantWindow
        from .gui.style import QSS
        app = QApplication.instance() or QApplication([])
        app.setStyleSheet(QSS)
        w = AssistantWindow(home=tmp / "home-gui")
        w.show()
        assert w.load_photo(synthetic_png())
        assert w.portrait_ok.isVisible() and not w.confirm_btn.isEnabled()
        w.portrait_ok.setChecked(True)
        w.confirm_framing()
        w.create_package()
        w.create_package()
        assert w.stack.currentIndex() == 3
        assert w.current_entry()["status"] == "IMPORT_PENDING_ACK"
        w.close()
        return f"PySide6 {pv} · plataforma {app.platformName()} · 4 pantallas recorridas"

    check("Pillow (JPEG, PNG, littlecms2)", pillow)
    check("jsonschema + esquemas de Dirección", schemas)
    check("Validador Photo Exchange 0.2.0", validator)
    check("Preparación + paquete + registro", core)
    if gui:
        check("Interfaz PySide6", qt)

    from . import __version__
    report = {
        "asistente": __version__,
        "frozen": bool(getattr(sys, "frozen", False)),
        "python_embebido": sys.version.split()[0],
        "ejecutable": sys.executable,
        "plataforma": platform.platform(),
        "ok": all(r["ok"] for r in results),
        "resultados": results,
    }
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["ok"] else 1
