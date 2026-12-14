"""Exportación del informe a JSON, HTML y TXT. El número de serie se enmascara."""

from __future__ import annotations

import html
import json
from dataclasses import asdict
from pathlib import Path

from . import APP_NAME
from .analysis import AnalysisResult
from .device import mask_serial

SAFE_PROPS_IN_REPORT = [
    "ro.product.manufacturer",
    "ro.product.model",
    "ro.product.device",
    "ro.build.version.name",
    "ro.build.display.id",
    "ro.build.version.release",
    "ro.build.version.sdk",
    "ro.product.cpu.abi",
]


def to_dict(r: AnalysisResult) -> dict:
    return {
        "aplicacion": APP_NAME,
        "version": r.version,
        "modo": "solo_lectura",
        "generado": r.generated_at,
        "dispositivo": {
            "serie": mask_serial(r.device.serial),
            "veredicto": r.device.verdict.value,
            "motivo": r.device.reason,
            "propiedades": {k: r.device.props.get(k, "") for k in SAFE_PROPS_IN_REPORT},
        },
        "memoria": r.memory.to_dict() if r.memory else None,
        "almacenamiento": [m.to_dict() for m in r.storage],
        "animaciones": r.animations,
        "pantalla": r.display,
        "almacenamiento_compartido": [m.to_dict() for m in r.shared_storage],
        "preflight_fotos": r.photo_preflight.to_dict() if r.photo_preflight else None,
        "identidad_estable": r.identity_check.to_dict() if r.identity_check else None,
        "firmware": r.firmware.to_dict() if r.firmware else None,
        "aplicaciones": [asdict(p) for p in r.packages],
        "observaciones": [asdict(f) for f in r.findings],
        "errores": r.errors,
        "comandos_adb": {"ejecutados": r.commands_run, "bloqueados": r.commands_blocked},
    }


def to_json(r: AnalysisResult) -> str:
    return json.dumps(to_dict(r), ensure_ascii=False, indent=2)


def _mb(kb: int) -> str:
    return f"{kb / 1024:.0f} MB"


def to_text(r: AnalysisResult) -> str:
    d = to_dict(r)
    lines = [
        f"{APP_NAME} v{r.version} — INFORME (MODO SOLO LECTURA)",
        f"Generado: {r.generated_at}",
        "",
        "DISPOSITIVO",
        f"  Serie: {d['dispositivo']['serie']}  Veredicto: {r.device.verdict.value}",
    ]
    for k, v in d["dispositivo"]["propiedades"].items():
        lines.append(f"  {k}: {v}")
    if r.memory:
        lines += [
            "",
            "MEMORIA",
            f"  Total {_mb(r.memory.total_kb)} · Disponible {_mb(r.memory.available_kb)} · Uso {r.memory.used_pct}%",
        ]
    if r.storage:
        lines += ["", "ALMACENAMIENTO"]
        for m in r.storage:
            lines.append(f"  {m.mountpoint}: {_mb(m.used_kb)} de {_mb(m.size_kb)} ({m.used_pct}%)")
    if r.animations:
        lines += ["", "ANIMACIONES"]
        for k, v in r.animations.items():
            lines.append(f"  {k}: {'1.0 (por defecto)' if v is None else v}")
    lines += ["", "OBSERVACIONES (no se ha aplicado ningún cambio)"]
    for f in r.findings:
        lines.append(f"  [{f.level}] {f.area}: {f.text}")
    if r.errors:
        lines += ["", "ERRORES"] + [f"  {e}" for e in r.errors]
    lines += ["", f"APLICACIONES ({len(r.packages)})"]
    for p in r.packages:
        tags = []
        if p.system:
            tags.append("sistema")
        if p.disabled:
            tags.append("deshabilitada")
        if p.protected:
            tags.append(f"PROTEGIDA: {p.protection_reason}")
        lines.append(f"  {p.name}" + (f"  [{', '.join(tags)}]" if tags else ""))
    lines += ["", f"Comandos ADB ejecutados: {r.commands_run} · bloqueados por la lista blanca: {r.commands_blocked}"]
    return "\n".join(lines) + "\n"


def to_html(r: AnalysisResult) -> str:
    e = html.escape
    d = to_dict(r)
    rows = "".join(
        f"<tr><td>{e(p.name)}</td><td>{'sí' if p.system else 'no'}</td>"
        f"<td>{'sí' if p.disabled else 'no'}</td><td>{e(p.protection_reason) if p.protected else ''}</td></tr>"
        for p in r.packages
    )
    finds = "".join(f"<li><b>{e(f.area)}</b> [{e(f.level)}]: {e(f.text)}</li>" for f in r.findings)
    props = "".join(f"<tr><td>{e(k)}</td><td>{e(v)}</td></tr>" for k, v in d["dispositivo"]["propiedades"].items())
    mem = ""
    if r.memory:
        mem = (
            f"<p>Total {_mb(r.memory.total_kb)} · Disponible {_mb(r.memory.available_kb)} · "
            f"Uso {r.memory.used_pct}%</p>"
        )
    sto = "".join(
        f"<li>{e(m.mountpoint)}: {_mb(m.used_kb)} de {_mb(m.size_kb)} ({m.used_pct}%)</li>" for m in r.storage
    )
    ani = "".join(
        f"<li>{e(k)}: {'1.0 (por defecto)' if v is None else v}</li>" for k, v in r.animations.items()
    )
    errs = "".join(f"<li>{e(x)}</li>" for x in r.errors)
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<title>{e(APP_NAME)} — informe</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:2rem;color:#111}}
.badge{{background:#0a7d3b;color:#fff;padding:.2rem .6rem;border-radius:4px}}
table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:.25rem .5rem;font-size:.9rem}}</style>
</head><body>
<h1>{e(APP_NAME)} v{e(r.version)}</h1>
<p><span class="badge">MODO SOLO LECTURA</span> Generado: {e(r.generated_at)}</p>
<h2>Dispositivo</h2><p>Serie {e(d['dispositivo']['serie'])} · {e(r.device.verdict.value)}</p>
<table>{props}</table>
<h2>Observaciones</h2><p>No se ha aplicado ningún cambio.</p><ul>{finds}</ul>
<h2>Memoria</h2>{mem}
<h2>Almacenamiento</h2><ul>{sto}</ul>
<h2>Animaciones</h2><ul>{ani}</ul>
{f'<h2>Errores</h2><ul>{errs}</ul>' if errs else ''}
<h2>Aplicaciones ({len(r.packages)})</h2>
<table><tr><th>Paquete</th><th>Sistema</th><th>Deshabilitada</th><th>Protegida</th></tr>{rows}</table>
<p>Comandos ADB ejecutados: {r.commands_run} · bloqueados: {r.commands_blocked}</p>
</body></html>
"""


def export(r: AnalysisResult, path: str | Path) -> Path:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".json":
        content = to_json(r)
    elif suffix in (".html", ".htm"):
        content = to_html(r)
    elif suffix == ".txt":
        content = to_text(r)
    else:
        raise ValueError("Formato no admitido: usa .json, .html o .txt")
    path.write_text(content, encoding="utf-8")
    return path
